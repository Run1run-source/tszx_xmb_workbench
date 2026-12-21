"""Local SQLite storage for one-time QQ group activation codes."""

import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from time import time
from uuid import uuid4


DB_PATH = Path(__file__).resolve().with_name("qq_groups.sqlite3")
CODE_TTL = 10 * 60


@contextmanager
def database(*, write=False):
    db = sqlite3.connect(DB_PATH, timeout=5)
    db.row_factory = sqlite3.Row
    try:
        db.execute("""
            CREATE TABLE IF NOT EXISTS pending_codes (
                code TEXT PRIMARY KEY, owner TEXT UNIQUE NOT NULL,
                label TEXT NOT NULL, expires REAL NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS enabled_groups (
                group_id TEXT PRIMARY KEY, owner TEXT NOT NULL,
                label TEXT NOT NULL, generation TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS bot_service (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                online INTEGER NOT NULL, status TEXT NOT NULL,
                send_error TEXT NOT NULL, valid_until REAL
            )
        """)
        if write:
            db.execute("BEGIN IMMEDIATE")
        with db:
            yield db
    finally:
        db.close()


def issue_code(owner, label):
    with database(write=True) as db:
        now = time()
        db.execute("DELETE FROM pending_codes WHERE owner = ? OR expires <= ?", (owner, now))
        while True:
            code = f"{secrets.randbelow(100_000_000):08d}"
            if db.execute(
                "INSERT OR IGNORE INTO pending_codes VALUES (?, ?, ?, ?)",
                (code, owner, label, now + CODE_TTL),
            ).rowcount:
                return code


def pending_code(owner):
    with database() as db:
        return db.execute(
            "SELECT code FROM pending_codes WHERE owner = ? AND expires > ?", (owner, time())
        ).fetchone()


def cancel_code(owner):
    with database(write=True) as db:
        db.execute("DELETE FROM pending_codes WHERE owner = ?", (owner,))


def activate_group(group_id, code):
    with database(write=True) as db:
        pending = db.execute(
            "SELECT owner, label FROM pending_codes WHERE code = ? AND expires > ?", (code, time())
        ).fetchone()
        if pending is None:
            return "invalid"
        if not db.execute(
            "INSERT OR IGNORE INTO enabled_groups VALUES (?, ?, ?, ?)",
            (group_id, pending["owner"], pending["label"], uuid4().hex),
        ).rowcount:
            return "already_enabled"
        db.execute("DELETE FROM pending_codes WHERE code = ?", (code,))
        return "enabled"


def group_generation(group_id):
    with database() as db:
        row = db.execute(
            "SELECT generation FROM enabled_groups WHERE group_id = ?", (group_id,)
        ).fetchone()
        return row["generation"] if row else None


def groups(owner=None):
    with database() as db:
        if owner is None:
            return db.execute("SELECT * FROM enabled_groups ORDER BY label, group_id").fetchall()
        return db.execute(
            "SELECT * FROM enabled_groups WHERE owner = ? ORDER BY label, group_id", (owner,)
        ).fetchall()


def disable_group(group_id, *, owner=None, generation=None):
    sql = "DELETE FROM enabled_groups WHERE group_id = ?"
    values = [group_id]
    if owner is not None:
        sql += " AND owner = ?"
        values.append(owner)
    if generation is not None:
        sql += " AND generation = ?"
        values.append(generation)
    with database(write=True) as db:
        return bool(db.execute(sql, values).rowcount)


def set_bot_status(status, *, online=False, running=True, send_error=""):
    valid_until = time() + 30 if running else None
    with database(write=True) as db:
        db.execute(
            "REPLACE INTO bot_service VALUES (1, ?, ?, ?, ?)",
            (online, status, send_error, valid_until),
        )


def bot_status():
    with database() as db:
        row = db.execute("SELECT * FROM bot_service WHERE id = 1").fetchone()
    if row is None:
        return False, "机器人尚未启动", ""
    if row["valid_until"] is not None and row["valid_until"] <= time():
        return False, "机器人服务没有响应", ""
    return bool(row["online"]), row["status"], row["send_error"]
