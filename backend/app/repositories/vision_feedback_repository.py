def record(db, meal_id, session_id, model_version, class_id):
    return db.execute(
        """INSERT INTO VISION_LABEL_FEEDBACK
           (meal_id, session_id, model_version, class_id)
           VALUES (%s, %s, %s, %s)""",
        (meal_id, session_id, model_version, class_id),
    ).lastrowid


def attach(db, meal_id, session_id, recognition_id, item_id):
    return db.execute(
        """UPDATE VISION_LABEL_FEEDBACK f JOIN SESSION s ON s.session_id = f.session_id
           SET f.meal_item_id = %s, f.session_fingerprint = SHA2(s.token_hash, 256),
               f.selected_at = UTC_TIMESTAMP(), f.review_after = UTC_TIMESTAMP()
           WHERE f.recognition_id = %s AND f.meal_id = %s AND f.session_id = %s
             AND f.meal_item_id IS NULL""",
        (item_id, recognition_id, meal_id, session_id),
    ).rowcount == 1


def corrected(db, meal_id, item_id):
    db.execute(
        """UPDATE VISION_LABEL_FEEDBACK f JOIN SESSION s ON s.session_id = f.session_id
           SET f.session_fingerprint = SHA2(s.token_hash, 256),
               f.selected_at = UTC_TIMESTAMP(), f.review_after = UTC_TIMESTAMP(),
               f.decision = NULL, f.reviewed_food_id = NULL
           WHERE f.meal_id = %s AND f.meal_item_id = %s""",
        (meal_id, item_id),
    )


def next_closed_label(db):
    return db.execute(
        """SELECT f.recognition_id, f.class_id, f.model_version, f.session_fingerprint,
                  i.food_id, d.vietfood_food_id
           FROM VISION_LABEL_FEEDBACK f
           JOIN SESSION s ON s.session_id = f.session_id
           JOIN MEAL_ITEM i ON i.meal_item_id = f.meal_item_id AND i.meal_id = f.meal_id
           JOIN FOOD_ITEM d ON d.food_id = i.food_id
           WHERE i.confirmed_weight_g IS NOT NULL AND f.review_after <= UTC_TIMESTAMP()
             AND (f.decision IS NULL OR f.reviewed_food_id <> i.food_id)
             AND (f.session_fingerprint <> SHA2(s.token_hash, 256)
                  OR s.expires_at <= UTC_TIMESTAMP()
                  OR (s.expires_at IS NULL
                      AND f.selected_at <= UTC_TIMESTAMP() - INTERVAL 30 MINUTE))
           ORDER BY f.review_after, f.recognition_id LIMIT 1"""
    ).fetchone()


def finish(db, row, decision):
    db.execute(
        """UPDATE VISION_LABEL_FEEDBACK f
           JOIN MEAL_ITEM i ON i.meal_item_id = f.meal_item_id AND i.meal_id = f.meal_id
           SET f.decision = %s, f.reviewed_food_id = %s,
               f.review_after = UTC_TIMESTAMP() + INTERVAL 1 MINUTE
           WHERE f.recognition_id = %s AND f.session_fingerprint = %s
             AND i.food_id = %s AND i.confirmed_weight_g IS NOT NULL""",
        (
            decision, row["food_id"] if decision else None,
            row["recognition_id"], row["session_fingerprint"], row["food_id"],
        ),
    )


def rankings(db, model_version):
    return db.execute(
        """SELECT f.class_id, i.food_id, COUNT(DISTINCT f.session_id) AS votes
           FROM VISION_LABEL_FEEDBACK f
           JOIN MEAL_ITEM i ON i.meal_item_id = f.meal_item_id AND i.meal_id = f.meal_id
           WHERE f.model_version = %s AND f.decision = 'accepted'
             AND i.food_id = f.reviewed_food_id AND i.confirmed_weight_g IS NOT NULL
           GROUP BY f.class_id, i.food_id""",
        (model_version,),
    ).fetchall()
