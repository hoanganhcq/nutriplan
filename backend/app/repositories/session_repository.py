def create(db, token_hash: str) -> int:
    cursor = db.execute("INSERT INTO SESSION (token_hash) VALUES (%s)", (token_hash,))
    return cursor.lastrowid


def find_by_token_hash(db, token_hash: str):
    return db.execute(
        "SELECT * FROM SESSION WHERE token_hash = %s", (token_hash,)
    ).fetchone()


def rotate(db, session_id, token_hash, expires_at):
    db.execute(
        "UPDATE SESSION SET token_hash = %s, expires_at = %s WHERE session_id = %s",
        (token_hash, expires_at, session_id),
    )


def expire(db, session_id, token_hash):
    db.execute(
        "UPDATE SESSION SET expires_at = UTC_TIMESTAMP() "
        "WHERE session_id = %s AND token_hash = %s",
        (session_id, token_hash),
    )
