"""Summarize stored scan outcomes without running inference or changing labels."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings


def prediction_report(db: Session, days: int, version: str | None, kind: str, page: int) -> dict:
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    params = {
        "start": start, "end": now, "version": version, "kind": kind,
        "threshold": settings.CONFIDENCE_THRESHOLD, "skip": (page - 1) * 20,
    }
    # Count each mention once even if several KB candidates were persisted.
    # Empty version represents a scan with no ML version recorded.
    row = db.execute(text("""
        WITH period AS (
            SELECT scan_id, scanned_at, is_low_confidence, coalesce(ml_model_version,'') AS version
            FROM app.scans WHERE status='completed' AND scanned_at BETWEEN :start AND :end
        ), selected AS (
            SELECT * FROM period WHERE CAST(:version AS text) IS NULL OR version=:version
        ), mentions AS (
            SELECT s.scanned_at, s.version, si.scan_ingredient_id AS id,
                   si.is_precautionary, best.ingredient_id, best.match_method, best.match_score,
                   CASE WHEN best.ingredient_id IS NULL THEN 'unmatched'
                        WHEN best.match_score < CAST(:threshold AS real) THEN 'low' END AS flag
            FROM selected s JOIN app.scan_ingredients si USING(scan_id)
            LEFT JOIN LATERAL (
                SELECT ingredient_id, match_method, match_score FROM app.scan_matches
                WHERE scan_ingredient_id=si.scan_ingredient_id
                ORDER BY match_score DESC, ingredient_id LIMIT 1
            ) best ON true
        ), page_rows AS (
            SELECT * FROM mentions WHERE flag IS NOT NULL AND (:kind='all' OR flag=:kind)
            ORDER BY scanned_at DESC, id LIMIT 20 OFFSET :skip
        )
        SELECT (SELECT json_agg(DISTINCT version ORDER BY version) FROM period) AS versions,
               (SELECT count(*) FROM selected) AS scans,
               (SELECT count(*) FROM selected WHERE is_low_confidence) AS flagged_scans,
               count(*) AS mentions,
               count(*) FILTER (WHERE flag='unmatched') AS unmatched,
               count(*) FILTER (WHERE flag='low') AS low,
               count(*) FILTER (WHERE match_method='model') AS model_matches,
               (SELECT json_agg(json_build_object(
                    'time', p.scanned_at, 'version', p.version, 'flag', p.flag,
                    'precautionary', p.is_precautionary, 'method', p.match_method,
                    'score', p.match_score, 'slug', i.slug,
                    'phrase', CASE WHEN length(si.detected_text)>80 OR
                        si.detected_text ~ '[@[:cntrl:]]|[0-9]{6,}' THEN '[withheld]'
                        ELSE si.detected_text END
                ) ORDER BY p.scanned_at DESC, p.id)
                FROM page_rows p JOIN app.scan_ingredients si ON si.scan_ingredient_id=p.id
                LEFT JOIN kb.ingredients i ON i.ingredient_id=p.ingredient_id) AS items
        FROM mentions
    """), params).mappings().one()
    return {**row, "versions": row.versions or [], "items": row["items"] or [],
            "threshold": params["threshold"], "as_of": now}
