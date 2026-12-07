from app.db.schema_admin import apply_schema, pending_operations, schema_statements


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class SchemaDB:
    def __init__(self):
        self.tables = set()
        self.ddl = []

    def execute(self, query, params=()):
        if "AS name" in query and "information_schema.TABLES" in query:
            return Result([{"name": name} for name in self.tables])
        if "information_schema.TABLES" in query:
            return Result([{"1": 1}] if params[0] in self.tables else [])
        if (
            "information_schema.COLUMNS" in query
            or "information_schema.STATISTICS" in query
        ):
            return Result([{"1": 1}] if params[0] in self.tables else [])
        if query.startswith("CREATE TABLE"):
            self.ddl.append(query)
            self.tables.add(query.split()[5])
            return Result([])
        if "GET_LOCK" in query:
            return Result([{"acquired": 1}])
        if "RELEASE_LOCK" in query:
            return Result([{"released": 1}])
        raise AssertionError(query)


def test_empty_schema_plan_is_read_only_and_apply_is_repeatable():
    db = SchemaDB()
    assert len(pending_operations(db)) == len(schema_statements())
    assert db.ddl == []
    apply_schema(db)
    assert not pending_operations(db)
    count = len(db.ddl)
    apply_schema(db)
    assert len(db.ddl) == count
