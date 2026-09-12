import sqlite3

import pytest
from verideploy import db_admin


def test_backup_and_restore_round_trip(tmp_path, monkeypatch):
    database = tmp_path / "data" / "verideploy.db"
    database.parent.mkdir()
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE demo (value TEXT NOT NULL)")
        connection.execute("INSERT INTO demo VALUES ('presentation-ready')")

    monkeypatch.setattr(db_admin, "sqlite_path", lambda database_url=None: database)
    backup = db_admin.backup_database(tmp_path / "backups" / "safe.db")

    with sqlite3.connect(database) as connection:
        connection.execute("DELETE FROM demo")
    restored = db_admin.restore_database(backup)

    with sqlite3.connect(restored) as connection:
        assert connection.execute("SELECT value FROM demo").fetchone()[0] == "presentation-ready"


def test_backup_rejects_missing_database(tmp_path, monkeypatch):
    missing = tmp_path / "missing.db"
    monkeypatch.setattr(db_admin, "sqlite_path", lambda database_url=None: missing)
    with pytest.raises(FileNotFoundError):
        db_admin.backup_database()


def test_postgres_url_is_not_treated_as_sqlite():
    with pytest.raises(ValueError):
        db_admin.sqlite_path("postgresql+psycopg://localhost/verideploy")
