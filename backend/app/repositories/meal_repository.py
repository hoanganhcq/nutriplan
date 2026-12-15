from datetime import timedelta


def create(
    db,
    household_id,
    meal_type,
    eaten_at,
    image_count,
    is_estimate,
    warnings,
    image_digests=None,
):
    cursor = db.execute(
        """INSERT INTO MEAL (household_id, eaten_at, status, meal_type,
               revision, image_count, is_estimate, warnings, image_digests)
           VALUES (%s, %s, 'draft', %s, 1, %s, %s, %s, %s)""",
        (
            household_id,
            eaten_at,
            meal_type,
            image_count,
            is_estimate,
            warnings,
            image_digests,
        ),
    )
    return cursor.lastrowid


def find_owned(db, meal_id, session_id, lock=False):
    return db.execute(
        """SELECT m.* FROM MEAL m JOIN HOUSEHOLD h ON h.household_id = m.household_id
           WHERE m.meal_id = %s AND h.session_id = %s"""
        + (" FOR UPDATE" if lock else ""),
        (meal_id, session_id),
    ).fetchone()


def add_item(
    db, meal_id, food_id, grams, seasoning=None, confidence=None, image_regions=None
):
    return db.execute(
        """INSERT INTO MEAL_ITEM (meal_id, food_id, estimated_weight_g,
               confirmed_weight_g, seasoning, confidence, image_regions)
           VALUES (%s, %s, %s, NULL, %s, %s, %s)""",
        (meal_id, food_id, grams, seasoning, confidence, image_regions),
    ).lastrowid


def items(db, meal_id):
    return db.execute(
        """SELECT i.*, f.name, f.vietfood_food_id, f.category, f.kcal_per_100g,
                  f.protein_per_100g, f.carb_per_100g, f.fat_per_100g,
                  f.entity_type, f.sugar_per_100g, f.fiber_per_100g,
                  f.sodium_mg_per_100g, f.potassium_mg_per_100g,
                  f.phosphorus_mg_per_100g,
                  f.source_name, f.source_url, f.ingredients,
                  f.allergen_codes, f.allergen_verified, f.texture
           FROM MEAL_ITEM i JOIN FOOD_ITEM f ON f.food_id = i.food_id
           WHERE i.meal_id = %s ORDER BY i.meal_item_id""",
        (meal_id,),
    ).fetchall()


def update_item(
    db, meal_id, item_id, food_id, grams, seasoning, reference_servings=None
):
    db.execute(
        """UPDATE MEAL_ITEM SET food_id = %s, confirmed_weight_g = %s, seasoning = %s,
               reference_servings = %s
           WHERE meal_id = %s AND meal_item_id = %s""",
        (food_id, grams, seasoning, reference_servings, meal_id, item_id),
    )


def set_recognition(db, meal_id, suggestions_json):
    db.execute(
        "UPDATE MEAL SET recognition_json = %s WHERE meal_id = %s",
        (suggestions_json, meal_id),
    )


def delete_item(db, meal_id, item_id):
    db.execute(
        "DELETE FROM MEAL_ITEM WHERE meal_id = %s AND meal_item_id = %s",
        (meal_id, item_id),
    )


def increment_revision(db, meal_id):
    db.execute("UPDATE MEAL SET revision = revision + 1 WHERE meal_id = %s", (meal_id,))


def save_revision(db, meal_id, revision, action, snapshot_json):
    db.execute(
        """INSERT INTO MEAL_REVISION_HISTORY
           (meal_id, revision_no, action, snapshot_json)
           VALUES (%s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE action = VALUES(action),
             snapshot_json = VALUES(snapshot_json),
             created_at = CURRENT_TIMESTAMP""",
        (meal_id, revision, action, snapshot_json),
    )
    db.execute(
        """DELETE FROM MEAL_REVISION_HISTORY
           WHERE meal_id = %s AND revision_no NOT IN (
             SELECT revision_no FROM (
               SELECT revision_no FROM MEAL_REVISION_HISTORY
               WHERE meal_id = %s ORDER BY revision_no DESC LIMIT 20
             ) AS recent_revisions
           )""",
        (meal_id, meal_id),
    )


def get_revision(db, meal_id, revision):
    # Undo has already locked the meal. Read its revision from the current
    # transaction state rather than the snapshot opened by authentication.
    return db.execute(
        """SELECT snapshot_json FROM MEAL_REVISION_HISTORY
           WHERE meal_id = %s AND revision_no = %s FOR UPDATE""",
        (meal_id, revision),
    ).fetchone()


def delete_revisions_from(db, meal_id, revision):
    db.execute(
        "DELETE FROM MEAL_REVISION_HISTORY WHERE meal_id = %s AND revision_no >= %s",
        (meal_id, revision),
    )


def replace_items(db, meal_id, items):
    db.execute("DELETE FROM MEAL_ITEM WHERE meal_id = %s", (meal_id,))
    for item in items:
        db.execute(
            """INSERT INTO MEAL_ITEM
               (meal_item_id, meal_id, food_id, estimated_weight_g,
                confirmed_weight_g, seasoning, confidence, reference_servings,
                image_regions)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                item["meal_item_id"],
                meal_id,
                item["food_id"],
                item["estimated_weight_g"],
                item["confirmed_weight_g"],
                item["seasoning"],
                item["confidence"],
                item.get("reference_servings"),
                item.get("image_regions"),
            ),
        )


def set_member_ids(db, meal_id, member_ids):
    db.execute("DELETE FROM MEAL_MEMBER WHERE meal_id = %s", (meal_id,))
    for member_id in member_ids:
        add_member(db, meal_id, member_id)


def members_for_household(db, household_id):
    return [
        row["member_id"]
        for row in db.execute(
            "SELECT member_id FROM MEMBER WHERE household_id = %s ORDER BY member_id",
            (household_id,),
        ).fetchall()
    ]


def delete_meal(db, meal_id):
    db.execute("DELETE FROM ASSESSMENT WHERE meal_id = %s", (meal_id,))
    db.execute("DELETE FROM MEAL_MEMBER WHERE meal_id = %s", (meal_id,))
    db.execute("DELETE FROM MEAL_ITEM WHERE meal_id = %s", (meal_id,))
    db.execute("DELETE FROM MEAL_REVISION_HISTORY WHERE meal_id = %s", (meal_id,))
    db.execute("DELETE FROM MEAL WHERE meal_id = %s", (meal_id,))


def set_confirmation(db, meal_id, note):
    db.execute(
        """UPDATE MEAL SET status = 'confirmed', confirmed_at = CURRENT_TIMESTAMP,
           note = %s WHERE meal_id = %s""",
        (note, meal_id),
    )
    return db.execute(
        "SELECT confirmed_at FROM MEAL WHERE meal_id = %s", (meal_id,)
    ).fetchone()["confirmed_at"]


def add_member(db, meal_id, member_id):
    db.execute(
        "INSERT IGNORE INTO MEAL_MEMBER (meal_id, member_id) VALUES (%s, %s)",
        (meal_id, member_id),
    )


def member_ids(db, meal_id):
    return [
        row["member_id"]
        for row in db.execute(
            "SELECT member_id FROM MEAL_MEMBER WHERE meal_id = %s", (meal_id,)
        ).fetchall()
    ]


def list_confirmed(
    db, session_id, member_id, from_date, to_date, limit, cursor, status="confirmed"
):
    clauses = ["h.session_id = %s", "m.meal_id > %s"]
    params = [session_id, cursor]
    if status != "all":
        clauses.append("m.status = %s")
        params.append(status)
    if member_id:
        clauses.append(
            "EXISTS (SELECT 1 FROM MEAL_MEMBER mm WHERE mm.meal_id = m.meal_id "
            "AND mm.member_id = %s)"
        )
        params.append(member_id)
    if from_date:
        clauses.append("m.eaten_at >= %s")
        params.append(from_date)
    if to_date:
        clauses.append("m.eaten_at < %s")
        params.append(to_date + timedelta(days=1))
    params.append(limit)
    return db.execute(
        "SELECT m.* FROM MEAL m JOIN HOUSEHOLD h "
        "ON h.household_id = m.household_id WHERE "
        + " AND ".join(clauses)
        + " ORDER BY m.meal_id LIMIT %s",
        tuple(params),
    ).fetchall()
