"""Catalog reads and transactional changes using the existing KB audit triggers."""
import re
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.schemas.admin_kb import Alias, Edit, Group, Ingredient, Link, Mapping, Unlink


def version(db: Session) -> int:
    return db.scalar(text("SELECT coalesce(max(log_id),0) FROM audit.kb_change_log"))


def catalog(db: Session) -> dict:
    # Read the revision first. A concurrent change forces a reload before saving.
    revision = version(db)
    rows = db.execute(text("""
        SELECT i.ingredient_id, i.slug, i.canonical_name AS name, i.explanation,
               i.ingredient_type AS kind, i.is_active, d.e_number,
               d.additive_category_id AS category, d.concern_level AS concern,
               ARRAY(SELECT alias_text::text FROM kb.ingredient_aliases a
                     WHERE a.ingredient_id=i.ingredient_id AND a.is_active ORDER BY 1) AS aliases,
               coalesce((SELECT json_agg(json_build_object('group',m.allergen_group_id,
                   'source',m.source,'certainty',m.certainty,'note',m.note) ORDER BY m.allergen_group_id)
                   FROM kb.ingredient_allergens m WHERE m.ingredient_id=i.ingredient_id),'[]') AS links
        FROM kb.ingredients i LEFT JOIN kb.additive_details d USING(ingredient_id)
        ORDER BY i.canonical_name
    """)).mappings().all()
    groups = db.execute(text("""
        SELECT allergen_group_id AS group_id, code, name, description,
               icon_code AS icon, is_major AS major, is_active
        FROM kb.allergen_groups ORDER BY display_order, code
    """)).mappings().all()
    categories = db.execute(text("""
        SELECT additive_category_id AS id, name FROM kb.additive_categories ORDER BY name
    """)).mappings().all()
    return {"version": revision, "ingredients": list(map(dict, rows)),
            "groups": list(map(dict, groups)), "categories": list(map(dict, categories))}


def history(db: Session, before: int | None) -> dict:
    events = db.execute(text("""
        SELECT l.log_id, l.table_name, l.changed_at, l.operation, l.old_data, l.new_data,
               l.record_id, CASE WHEN l.changed_by LIKE 'admin:%' THEN l.changed_by END AS actor_id,
               u.display_name AS actor, i.canonical_name AS ingredient, g.name AS allergen
        FROM audit.kb_change_log l
        LEFT JOIN app.users u ON 'admin:' || u.user_id::text=l.changed_by
        LEFT JOIN kb.ingredients i ON i.ingredient_id::text=coalesce(l.new_data,l.old_data)->>'ingredient_id'
        LEFT JOIN kb.allergen_groups g ON g.allergen_group_id::text=coalesce(l.new_data,l.old_data)->>'allergen_group_id'
        WHERE l.log_id < :before ORDER BY l.log_id DESC LIMIT 26
    """), {"before": before or 9223372036854775807}).mappings().all()
    return {"items": list(map(dict, events[:25])), "has_more": len(events) > 25}


def check_name(db: Session, value: str) -> None:
    if re.fullmatch(r"(?:e|ins)[\s._-]*\d{3,4}[a-z]{0,3}", value, re.I):
        raise BadRequestError("Enter codes through the additive form.")
    if db.scalar(text("""
        SELECT EXISTS(SELECT FROM kb.ingredients WHERE normalised_name=kb.normalise_text(:v))
            OR EXISTS(SELECT FROM kb.ingredient_aliases
                      WHERE is_active AND normalised_alias=kb.normalise_text(:v))
    """), {"v": value}):
        raise ConflictError("This name or alias is already in use.")


def save_group(db: Session, item: Group) -> None:
    params = item.model_dump()
    if db.scalar(text("""
        SELECT EXISTS(SELECT FROM kb.allergen_groups
            WHERE kb.normalise_text(name)=kb.normalise_text(:name)
            AND allergen_group_id<>coalesce(:group_id,0))
    """), params):
        raise ConflictError("An allergen with this name already exists.")
    if item.group_id is None:
        db.execute(text("""
            INSERT INTO kb.allergen_groups(code,name,description,icon_code,is_major)
            VALUES(:code,:name,:description,:icon,:major)
        """), params)
    elif not db.execute(text("""
        UPDATE kb.allergen_groups SET name=:name,description=:description,icon_code=:icon,is_major=:major
        WHERE allergen_group_id=:group_id AND code=:code AND is_active
    """), params).rowcount:
        raise BadRequestError("Unknown group or modified allergen code.")


def save_link(db: Session, uid: UUID, mapping: Mapping, edit: bool = False) -> None:
    params = {"id": uid, **mapping.model_dump()}
    if not db.scalar(text("SELECT is_active FROM kb.allergen_groups WHERE allergen_group_id=:group"), params):
        raise BadRequestError("Select an active allergen group.")
    if edit:
        if not db.execute(text("""
            UPDATE kb.ingredient_allergens SET certainty=:certainty, source=:source, note=:note
            WHERE ingredient_id=:id AND allergen_group_id=:group
        """), params).rowcount:
            raise NotFoundError("Mapping no longer exists.")
    else:
        db.execute(text("""
            INSERT INTO kb.ingredient_allergens(ingredient_id,allergen_group_id,certainty,source,note)
            VALUES(:id,:group,:certainty,:source,:note)
        """), params)


def create(db: Session, item: Ingredient) -> None:
    check_name(db, item.name)
    if item.kind == "additive":
        if not item.details or not item.e_number or not item.slug.startswith(item.e_number.lower() + "_"):
            raise BadRequestError("Additives require details and a slug beginning with their E-number and underscore.")
    elif item.details or item.e_number or re.match(r"^e\d{3,4}[a-z]{0,3}(_|$)", item.slug):
        raise BadRequestError("Only additives can have E-numbers or additive details.")
    if item.kind == "allergen_source" and not item.mapping:
        raise BadRequestError("An allergen source requires a mapping.")
    if item.kind == "neutral" and item.mapping:
        raise BadRequestError("Choose allergen source to add a mapping.")
    uid = db.scalar(text("""
        INSERT INTO kb.ingredients(slug,canonical_name,ingredient_type,explanation)
        VALUES (:slug,:name,:kind,:explanation) RETURNING ingredient_id
    """), item.model_dump())
    if item.details:
        db.execute(text("""
            INSERT INTO kb.additive_details(ingredient_id,e_number,additive_category_id,concern_level)
            VALUES (:id,:number,:category,:concern)
        """), {"id": uid, "number": item.e_number, **item.details.model_dump()})
    if item.mapping:
        save_link(db, uid, item.mapping)


def apply_change(db: Session, item: Ingredient | Group | Edit | Alias | Link | Unlink) -> None:
    if isinstance(item, Group):
        return save_group(db, item)
    if isinstance(item, Ingredient):
        return create(db, item)
    uid = item.ingredient_id
    kind = db.scalar(text("""
        SELECT ingredient_type FROM kb.ingredients WHERE ingredient_id=:id AND is_active FOR UPDATE
    """), {"id": uid})
    if not kind:
        raise NotFoundError("Unknown or inactive ingredient.")
    if isinstance(item, Edit):
        if (kind == "additive") != bool(item.details):
            raise BadRequestError("Details must match the ingredient type.")
        db.execute(text("UPDATE kb.ingredients SET explanation=:value WHERE ingredient_id=:id"),
                   {"id": uid, "value": item.explanation})
        if item.details:
            if not db.execute(text("""
                UPDATE kb.additive_details SET additive_category_id=:category,concern_level=:concern
                WHERE ingredient_id=:id
            """), {"id": uid, **item.details.model_dump()}).rowcount:
                raise NotFoundError("Missing additive details.")
    elif isinstance(item, Alias):
        params = {"id": uid, "alias": item.alias}
        if item.action == "add_alias":
            check_name(db, item.alias)
            db.execute(text("""
                INSERT INTO kb.ingredient_aliases(ingredient_id,alias_text) VALUES (:id,:alias)
            """), params)
        elif not db.execute(text("""
            UPDATE kb.ingredient_aliases a SET is_active=false
            WHERE a.ingredient_id=:id AND a.alias_text=:alias AND a.is_active
              AND NOT EXISTS (SELECT FROM kb.additive_details d WHERE d.ingredient_id=:id
                              AND kb.normalise_text(d.e_number)=a.normalised_alias)
        """), params).rowcount:
            raise BadRequestError("Unknown alias or protected E-number.")
    elif isinstance(item, Link):
        if kind == "neutral":
            db.execute(text("UPDATE kb.ingredients SET ingredient_type='allergen_source' WHERE ingredient_id=:id"),
                       {"id": uid})
        save_link(db, uid, item.mapping, item.action == "update_link")
    elif isinstance(item, Unlink):
        if kind == "allergen_source" and db.scalar(text(
            "SELECT count(*) FROM kb.ingredient_allergens WHERE ingredient_id=:id"
        ), {"id": uid}) <= 1:
            raise BadRequestError("An allergen source must retain at least one mapping.")
        if not db.execute(text("""
            DELETE FROM kb.ingredient_allergens WHERE ingredient_id=:id AND allergen_group_id=:group
        """), {"id": uid, "group": item.group}).rowcount:
            raise NotFoundError("Unknown allergen mapping.")
