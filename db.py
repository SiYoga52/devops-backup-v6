"""One local SQLite database. All clients use the same advisory lock."""
import argparse
import fcntl
import hashlib
import json
import os
import re
import sqlite3
import sys
import tempfile
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("V6_ROOT", Path(__file__).resolve().parent)).resolve()
DATA = ROOT / "data"
DB = DATA / "app.sqlite"
COPIES = ROOT / "backups"
PATTERN = r"backup_\d{8}T\d{6}_\d{6}Z"
SCHEMA = "CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY, name TEXT NOT NULL)"


@contextmanager
def connect(path, mode="ro"):
    with closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True)) as db:
        with db:
            yield db


def fingerprint(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Нарушена целостность SQLite")
    records = db.execute("SELECT id,name FROM clients ORDER BY id").fetchall()
    raw = json.dumps(records, ensure_ascii=False).encode()
    return {"rows": len(records), "data_sha256": hashlib.sha256(raw).hexdigest()}


def describe(path):
    with connect(path) as db:
        info = fingerprint(db)
    info["file_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return info


def check(folder):
    expected = json.loads((folder / "manifest.json").read_text())
    actual = describe(folder / "app.sqlite")
    if actual != expected:
        raise ValueError("Не совпадают SHA-256 или число записей")
    return actual


def versions():
    return sorted(p for p in COPIES.iterdir() if re.fullmatch(PATTERN, p.name)
                  and p.is_dir() and not p.is_symlink())


def backup():
    keep = int(os.getenv("KEEP", "5"))
    if keep < 1:
        raise ValueError("KEEP должно быть не меньше 1")
    stamp = datetime.now(timezone.utc).strftime("backup_%Y%m%dT%H%M%S_%fZ")
    target = COPIES / stamp
    with tempfile.TemporaryDirectory(dir=COPIES) as tmp:
        folder = Path(tmp)
        snapshot = folder / "app.sqlite"
        with connect(DB) as src, connect(snapshot, "rwc") as dst:
            before = fingerprint(src)
            src.backup(dst)
        info = describe(snapshot)
        if any(info[k] != v for k, v in before.items()):
            raise ValueError("Снимок отличается от исходных данных")
        (folder / "manifest.json").write_text(json.dumps(info, indent=2))
        check(folder)
        folder.rename(target)
    # Only rotate complete project snapshots, after publishing the new one.
    older = [p for p in versions() if p != target]
    for old in older[:max(0, len(older) + 1 - keep)]:
        if {f.name for f in old.iterdir()} == {"manifest.json", "app.sqlite"}:
            (old / "manifest.json").unlink()
            (old / "app.sqlite").unlink()
            old.rmdir()
            print("Удалена старая копия", old.name, file=sys.stderr)
    print(stamp)


def selected(name):
    if not re.fullmatch(PATTERN, name) or COPIES / name not in versions():
        raise ValueError("Нет такой версии. Выполните list")
    return COPIES / name


def restore(folder):
    expected = check(folder)
    source = folder / "app.sqlite"
    # Online Backup API commits the replacement in one SQLite transaction.
    with connect(source) as src, connect(DB, "rwc") as dst:
        src.backup(dst)
    with connect(DB) as db:
        result = fingerprint(db)
    if any(expected[k] != v for k, v in result.items()):
        raise ValueError("Ошибка проверки после восстановления")
    print("Восстановлено", folder.name, "| integrity_check = ok |", result)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("init", "show", "backup", "list"):
        commands.add_parser(name)
    commands.add_parser("add").add_argument("name")
    for name in ("restore", "verify"):
        commands.add_parser(name).add_argument("version")
    commands.add_parser("clear").add_argument("--confirm", action="store_true", required=True)
    args = parser.parse_args()
    action = args.action
    os.umask(0o077)
    for directory in (DATA, COPIES):
        directory.mkdir(parents=True, exist_ok=True)
    with (DATA / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if action == "backup":
            backup()
        elif action == "list":
            for folder in versions():
                print(folder.name)
        elif action == "verify":
            print("Копия исправна", check(selected(args.version)))
        elif action == "restore":
            restore(selected(args.version))
        else:
            with connect(DB, "rwc" if action == "init" else "rw") as db:
                if action == "init":
                    db.execute(SCHEMA)
                elif action == "add":
                    db.execute("INSERT INTO clients(name) VALUES (?)", (args.name,))
                elif action == "clear":
                    db.execute("DELETE FROM clients")
                else:
                    for row in db.execute("SELECT id,name FROM clients ORDER BY id"):
                        print(*row)
                    print("Строк:", fingerprint(db)["rows"])


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, ValueError) as error:
        sys.exit(f"Ошибка: {error}")
