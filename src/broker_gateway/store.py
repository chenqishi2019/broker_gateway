"""Durable command idempotency and at-least-once event outbox."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .config import utc_now
from .errors import GatewayError


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if path.is_symlink():
            raise GatewayError("refusing symlink ledger")
        self.path = path
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS commands (
                    command_id TEXT PRIMARY KEY, payload_hash TEXT NOT NULL,
                    command_json TEXT NOT NULL, state TEXT NOT NULL,
                    result_json TEXT, account_ref TEXT NOT NULL, run_id TEXT NOT NULL,
                    created_at TEXT NOT NULL, notional TEXT NOT NULL DEFAULT '0',
                    reserved INTEGER NOT NULL DEFAULT 0, trade_day TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL, acknowledged INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
            """)
        os.chmod(path, 0o600)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def recover(self) -> None:
        with self.connect() as db:
            rows = db.execute("SELECT command_id,command_json FROM commands WHERE state='submitting'").fetchall()
            for row in rows:
                mutation = json.loads(row["command_json"])["operation"] in ("place_order", "cancel_order")
                result = {"command_id": row["command_id"], "status": "unknown" if mutation else "rejected", "error": "process interrupted; local reconciliation required"}
                db.execute("UPDATE commands SET state=?,result_json=? WHERE command_id=?", (result["status"], json.dumps(result), row["command_id"]))
                db.execute("INSERT INTO events(event_type,payload_json) VALUES('command_result',?)", (json.dumps(result),))

    def begin_command(self, command: dict, notional: str = "0", trade_day: str = "") -> dict | None:
        serialized = json.dumps(command, sort_keys=True, separators=(",", ":"), allow_nan=False)
        digest = hashlib.sha256(serialized.encode()).hexdigest()
        with self.connect() as db:
            existing = db.execute("SELECT * FROM commands WHERE command_id=?", (command["command_id"],)).fetchone()
            if existing:
                if existing["payload_hash"] != digest:
                    raise GatewayError("command identifier reused with different content")
                return json.loads(existing["result_json"]) if existing["result_json"] else {"command_id": command["command_id"], "status": "unknown"}
            db.execute("INSERT INTO commands(command_id,payload_hash,command_json,state,account_ref,run_id,created_at,notional,reserved,trade_day) VALUES(?,?,?,'submitting',?,?,?,?,?,?)", (command["command_id"], digest, serialized, command["account_ref"], command["run_id"], utc_now(), notional, int(command["operation"] == "place_order"), trade_day))
        return None

    def finish_command(self, command_id: str, result: dict) -> None:
        serialized = json.dumps(result, sort_keys=True, allow_nan=False)
        with self.connect() as db:
            row = db.execute("SELECT result_json,command_json FROM commands WHERE command_id=?", (command_id,)).fetchone()
            if row is None:
                raise GatewayError("missing command ledger entry")
            if row["result_json"] == serialized:
                return
            state = result["status"]
            if state == "accepted" and json.loads(row["command_json"])["operation"] not in ("place_order", "cancel_order"):
                state = "completed"
            db.execute("UPDATE commands SET state=?,result_json=?,reserved=CASE WHEN ? IN ('rejected','expired') THEN 0 ELSE reserved END WHERE command_id=?", (state, serialized, result["status"], command_id))
            db.execute("INSERT INTO events(event_type,payload_json) VALUES('command_result',?)", (serialized,))

    def get_command(self, command_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT * FROM commands WHERE command_id=?", (command_id,)).fetchone()
        return dict(row) if row else None

    def commands(self, account_ref: str, unresolved_only: bool = False) -> list[dict]:
        sql = "SELECT * FROM commands WHERE account_ref=?"
        if unresolved_only:
            sql += " AND state IN ('submitting','unknown','accepted')"
        with self.connect() as db:
            rows = [dict(row) for row in db.execute(sql, (account_ref,)).fetchall()]
        return [row for row in rows if not unresolved_only or json.loads(row["command_json"])["operation"] in ("place_order", "cancel_order")]

    def daily_reserved(self, account_ref: str, day: str) -> list[str]:
        with self.connect() as db:
            rows = db.execute("SELECT notional FROM commands WHERE account_ref=? AND trade_day=? AND reserved=1", (account_ref, day)).fetchall()
        return [row["notional"] for row in rows]

    def unsettled_quantities(self, account_ref: str, trade_day: str, observations: dict[str, int | None]) -> dict[str, int]:
        """Keep one trading day's clean observations per account, across restarts."""
        key = "cn_unsettled:" + account_ref
        with self.connect() as db:
            row = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
            saved = json.loads(row["value"]) if row else {}
            previous = saved["quantities"] if saved.get("trade_day") == trade_day else {}
            quantities = {
                symbol: previous.get(symbol, 0) if value is None else value
                for symbol, value in observations.items()
            }
            current = {"trade_day": trade_day, "quantities": quantities}
            if saved != current:
                db.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                           (key, json.dumps(current)))
        return quantities

    def emit(self, event_type: str, payload: dict) -> int:
        with self.connect() as db:
            cursor = db.execute("INSERT INTO events(event_type,payload_json) VALUES(?,?)", (event_type, json.dumps(payload, allow_nan=False)))
            return int(cursor.lastrowid)

    def pending_events(self, after: int = 0, limit: int = 50) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("SELECT * FROM events WHERE seq>? ORDER BY seq LIMIT ?", (after, limit)).fetchall()
        return [{"type": "event", "seq": row["seq"], "event_type": row["event_type"], "payload": json.loads(row["payload_json"])} for row in rows]

    def ack(self, seq: int) -> None:
        with self.connect() as db:
            db.execute("UPDATE events SET acknowledged=1 WHERE seq<=?", (seq,))

    def last_seq(self) -> int:
        with self.connect() as db:
            return int(db.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0])
