"""Aggregate operational metrics without returning OCR text or profile information."""
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session


def activity(db: Session, start: datetime, now: datetime, days: int) -> dict:
    window = {"start": start, "now": now, "previous": start - timedelta(days=days)}
    # Compare equal durations, including the same fraction of the current UTC day.
    window["previous_end"] = now - timedelta(days=days)
    registrations = db.execute(text("""
        SELECT (u.created_at AT TIME ZONE 'UTC')::date AS day, count(*) AS total
        FROM app.users u
        WHERE (u.created_at BETWEEN :start AND :now OR u.created_at BETWEEN :previous AND :previous_end)
          AND EXISTS (SELECT FROM app.user_roles ur JOIN app.roles r USING(role_id)
                      WHERE ur.user_id=u.user_id AND r.code='USER')
          AND NOT EXISTS (SELECT FROM app.user_roles ur JOIN app.roles r USING(role_id)
                          WHERE ur.user_id=u.user_id AND r.code='ADMIN')
        GROUP BY 1
    """), window)
    counts = dict(registrations.all())
    series = []
    for i in range(days):
        day = start.date() + timedelta(days=i)
        series.append({"day": day, "total": counts.get(day, 0)})
    previous = db.scalar(text("""
        SELECT count(*) FROM app.scans
        WHERE status='completed' AND scanned_at BETWEEN :previous AND :previous_end
    """), window)
    recent = db.execute(text("""
        SELECT scanned_at, safety_result, processing_ms, is_low_confidence
        FROM app.scans WHERE status='completed' AND scanned_at BETWEEN :start AND :now
        ORDER BY scanned_at DESC, scan_id DESC LIMIT 10
    """), window).mappings()
    ingredients = db.execute(text("""
        SELECT i.canonical_name, i.slug, count(DISTINCT s.scan_id) AS scans
        FROM app.scans s JOIN app.scan_ingredients si USING(scan_id)
        JOIN app.scan_matches sm USING(scan_ingredient_id)
        JOIN kb.ingredients i USING(ingredient_id)
        WHERE s.status='completed' AND s.scanned_at BETWEEN :start AND :now
        GROUP BY i.ingredient_id, i.canonical_name, i.slug
        ORDER BY scans DESC, i.slug LIMIT 8
    """), window).mappings()
    return {
        "registrations": series,
        "previous": {"scans": previous, "registrations": sum(
            n for day, n in counts.items() if day < start.date()
        )},
        "recent": [dict(row) for row in recent],
        "ingredients": [dict(row) for row in ingredients],
    }
