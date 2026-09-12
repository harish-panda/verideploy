import argparse
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from verideploy.config import get_settings


def sqlite_path(database_url: str | None = None) -> Path:
    url = database_url or get_settings().database_url
    prefix = "sqlite:///"
    if not url.startswith(prefix) or ":memory:" in url:
        raise ValueError("Local backup commands require a file-backed SQLite database")
    return Path(url.removeprefix(prefix)).resolve()


def backup_database(destination: Path | None = None) -> Path:
    source = sqlite_path()
    if not source.exists():
        raise FileNotFoundError(f"Database does not exist: {source}")
    target = destination or Path(".local/backups") / (
        f"verideploy-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.db"
    )
    target = target.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(source) as source_db, sqlite3.connect(target) as target_db:
        source_db.backup(target_db)
    return target


def restore_database(source: Path) -> Path:
    source = source.resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Backup does not exist: {source}")
    target = sqlite_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(source) as source_db, sqlite3.connect(target) as target_db:
        source_db.backup(target_db)
    return target


def database_info() -> str:
    path = sqlite_path()
    size = path.stat().st_size if path.exists() else 0
    return f"path={path} exists={path.exists()} size_bytes={size}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage the local VeriDeploy SQLite database")
    subparsers = parser.add_subparsers(dest="command", required=True)
    backup_parser = subparsers.add_parser("backup")
    backup_parser.add_argument("--output", type=Path)
    restore_parser = subparsers.add_parser("restore")
    restore_parser.add_argument("backup", type=Path)
    subparsers.add_parser("info")
    args = parser.parse_args()

    if args.command == "backup":
        print(backup_database(args.output))
    elif args.command == "restore":
        print(restore_database(args.backup))
    else:
        print(database_info())


if __name__ == "__main__":
    main()
