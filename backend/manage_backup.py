"""Encrypted SQLite backup/restore for local deployments.

Run with STORAGE_ENCRYPTION_KEY configured and stop API/worker before restore.
"""
import argparse
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from sqlalchemy.engine import make_url
from app.core.config import get_settings
from app.core.storage import open_bytes, seal


def database_path() -> Path:
    settings = get_settings()
    url = make_url(settings.database_url)
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        raise RuntimeError("This tool supports file-backed SQLite only; use pg_dump/pg_restore for PostgreSQL")
    return Path(url.database).resolve()


def backup(destination: Path) -> None:
    source = database_path()
    if not get_settings().processing_tmp_dir:
        raise RuntimeError("PROCESSING_TMP_DIR must point to a private temporary filesystem for backup")
    with tempfile.NamedTemporaryFile(dir=get_settings().processing_tmp_dir, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        with closing(sqlite3.connect(source)) as original, closing(sqlite3.connect(temporary)) as snapshot:
            original.backup(snapshot)
        with destination.open("xb") as output:
            output.write(seal(temporary.read_bytes()))
        os.chmod(destination, 0o600)
    finally:
        temporary.unlink(missing_ok=True)


def restore(source: Path) -> None:
    target = database_path()
    content = open_bytes(source.read_bytes())
    if not get_settings().processing_tmp_dir:
        raise RuntimeError("PROCESSING_TMP_DIR must point to a private temporary filesystem for restore")
    with tempfile.NamedTemporaryFile(dir=get_settings().processing_tmp_dir, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content)
    try:
        with closing(sqlite3.connect(temporary)) as snapshot, closing(sqlite3.connect(target)) as destination:
            if snapshot.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Backup failed SQLite integrity check")
            snapshot.backup(destination)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("backup", "restore"))
    parser.add_argument("path", type=Path)
    parser.add_argument("--confirm-replace", action="store_true")
    args = parser.parse_args()
    if not get_settings().storage_encryption_key:
        parser.error("STORAGE_ENCRYPTION_KEY is required for encrypted backups")
    if args.operation == "backup":
        backup(args.path)
    else:
        if not args.confirm_replace:
            parser.error("Restore replaces the configured database; pass --confirm-replace after stopping services")
        restore(args.path)


if __name__ == "__main__":
    main()
