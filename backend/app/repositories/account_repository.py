def create(db, household_id, payload, password_hash):
    return db.execute(
        """INSERT INTO ACCOUNT
           (household_id, username, password_hash, display_name,
            email, phone_number, role,
            policy_version_accepted, terms_accepted_at)
           VALUES (%s, %s, %s, %s, %s, %s, 'owner', %s, UTC_TIMESTAMP())""",
        (
            household_id,
            payload.username,
            password_hash,
            payload.display_name,
            payload.email,
            payload.phone_number,
            payload.policy_version,
        ),
    ).lastrowid


def find_for_login(db, identifier, kind="username"):
    if kind not in {"username", "email", "phone_number"}:
        raise ValueError("Unsupported login identifier")
    return db.execute(
        f"""SELECT a.*, h.session_id, h.name AS household_name
           FROM ACCOUNT a JOIN HOUSEHOLD h ON h.household_id = a.household_id
           WHERE a.{kind} = %s FOR UPDATE""",
        (identifier,),
    ).fetchone()


def find_by_session(db, session_id):
    return db.execute(
        """SELECT a.account_id, a.is_active FROM ACCOUNT a
           JOIN HOUSEHOLD h ON h.household_id = a.household_id
           WHERE h.session_id = %s""",
        (session_id,),
    ).fetchone()


def record_failure(db, account_id, count, locked_until):
    db.execute(
        "UPDATE ACCOUNT SET failed_login_count = %s, locked_until = %s "
        "WHERE account_id = %s",
        (count, locked_until, account_id),
    )


def record_success(db, account_id):
    db.execute(
        """UPDATE ACCOUNT SET failed_login_count = 0, locked_until = NULL,
           last_login_at = UTC_TIMESTAMP() WHERE account_id = %s""",
        (account_id,),
    )
