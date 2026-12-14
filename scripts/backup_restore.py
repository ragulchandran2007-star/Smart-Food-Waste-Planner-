"""Database backup and restore utility for SQLite and PostgreSQL."""
import argparse
import shutil
import sqlite3
import subprocess
from pathlib import Path


def backup_sqlite(db_path: Path, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(db_path))
    dst = sqlite3.connect(str(out_path))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def restore_sqlite(backup_path: Path, db_path: Path) -> None:
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_restore = db_path.with_suffix(".restoring")
    src = sqlite3.connect(str(backup_path))
    dst = sqlite3.connect(str(tmp_restore))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    shutil.move(str(tmp_restore), str(db_path))


def backup_postgres(database_url: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pg_url = database_url.replace("postgresql+psycopg://", "postgresql://")
    subprocess.run(["pg_dump", "--format=custom", "--file", str(out_path), pg_url], check=True)


def restore_postgres(backup_path: Path, database_url: str) -> None:
    pg_url = database_url.replace("postgresql+psycopg://", "postgresql://")
    subprocess.run(["pg_restore", "--clean", "--if-exists", "--dbname", pg_url, str(backup_path)], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup or restore Smart Canteen database.")
    parser.add_argument("action", choices=["backup", "restore"])
    parser.add_argument("--db-url", required=True, help="SQLite file path or postgresql:// URL")
    parser.add_argument("--file", required=True, help="Backup file path")
    args = parser.parse_args()

    if args.db_url.startswith("postgres"):
        if args.action == "backup":
            backup_postgres(args.db_url, Path(args.file))
        else:
            restore_postgres(Path(args.file), args.db_url)
    else:
        db_file = Path(args.db_url.replace("sqlite:///", ""))
        if args.action == "backup":
            backup_sqlite(db_file, Path(args.file))
        else:
            restore_sqlite(Path(args.file), db_file)


if __name__ == "__main__":
    main()
