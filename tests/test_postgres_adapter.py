import psycopg

from expense_manager.postgres import POSTGRES_SCHEMA, connect_postgres


class _FakeCursor:
    def fetchone(self):
        return {"id": 47}


class _FakeConnection:
    def __init__(self):
        self.statements = []
        self.committed = False
        self.closed = False

    def execute(self, query, params=()):
        self.statements.append((query, tuple(params)))
        return _FakeCursor()

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


def test_postgres_schema_and_user_scope_setup(monkeypatch):
    fake = _FakeConnection()
    monkeypatch.setattr(psycopg, "connect", lambda *args, **kwargs: fake)

    connection = connect_postgres("postgresql://user:pass@localhost/moneymate")
    assert fake.committed
    assert len(fake.statements) == len(POSTGRES_SCHEMA)
    assert any("FORCE ROW LEVEL SECURITY" in query for query, _ in fake.statements)
    assert any("moneymate_expenses_isolation" in query for query, _ in fake.statements)

    cursor = connection.execute(
        "INSERT INTO expenses (user_id) VALUES (?)",
        (12,),
    )
    assert cursor.lastrowid == 47
    assert fake.statements[-1] == (
        "INSERT INTO expenses (user_id) VALUES (%s) RETURNING id",
        (12,),
    )

    connection.set_user_id(12)
    assert fake.statements[-1] == (
        "SELECT set_config('moneymate.user_id', %s, false)",
        ("12",),
    )
    connection.close()
    assert fake.closed
