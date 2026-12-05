"""Synthetic legacy upgrade and encrypted backup checks."""
import base64
import os
import sqlite3
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from app.core.config import get_settings
from manage_backup import backup, restore


def test_legacy_sqlite_upgrade_preserves_rows(monkeypatch, tmp_path):
    db_path = tmp_path / "legacy.db"
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE patients (id TEXT PRIMARY KEY, name TEXT NOT NULL)")
        db.execute("INSERT INTO patients (id, name) VALUES ('synthetic-id', 'Synthetic Patient')")
    monkeypatch.setattr(get_settings(), "database_url", f"sqlite:///{db_path.as_posix()}")
    config = Config(str((__import__("pathlib").Path(__file__).resolve().parent.parent / "alembic.ini")))
    command.upgrade(config, "head")
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    columns = {column["name"] for column in inspect(engine).get_columns("patients")}
    assert "owner_id" in columns
    assert "patient_reviewers" in inspect(engine).get_table_names()
    with engine.connect() as connection:
        assert connection.execute(text("SELECT name FROM patients WHERE id='synthetic-id'")).scalar_one() == "Synthetic Patient"
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0005"
    engine.dispose()


def test_encrypted_backup_restore(monkeypatch, tmp_path):
    db_path = tmp_path / "source.db"
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE synthetic (value TEXT)")
        db.execute("INSERT INTO synthetic VALUES ('original')")
    monkeypatch.setattr(get_settings(), "database_url", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setattr(get_settings(), "storage_encryption_key", base64.b64encode(os.urandom(32)).decode())
    monkeypatch.setattr(get_settings(), "processing_tmp_dir", str(tmp_path))
    archive = tmp_path / "backup.enc"
    backup(archive)
    assert b"original" not in archive.read_bytes()
    with sqlite3.connect(db_path) as db:
        db.execute("UPDATE synthetic SET value='modified'")
    restore(archive)
    with sqlite3.connect(db_path) as db:
        assert db.execute("SELECT value FROM synthetic").fetchone()[0] == "original"
