"""Simulated supplier. Independent of the control ledger.

Contracts
---------
native
    The supplier retains the result of a key until ``retention_s`` and returns
    that result on replay. A different payload under the same key is rejected.
lookup
    Effects become visible only after ``visible_at``. A negative lookup is not
    terminal unless ``terminal_non_commit`` was declared for that key.
none
    Every attempt applies a new effect. Keys are not honored.
terminal_non_commit
    An explicit simulator promise: after the declared bound the original
    attempt can no longer commit. This is not inferred for a real supplier.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass
class SupplierReply:
    status: str
    effect_id: str | None
    duplicate: bool
    reason: str


class Supplier:
    def __init__(self, path: str, *, retention_s: float = 24 * 3600):
        self.path = path
        self.retention_s = retention_s
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=FULL")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS effects (
                effect_id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT,
                payload TEXT NOT NULL,
                contract TEXT NOT NULL,
                accepted_at REAL NOT NULL,
                applied_at REAL,
                visible_at REAL,
                terminal_at REAL,
                terminal_non_commit INTEGER NOT NULL DEFAULT 0
            )"""
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def submit(
        self,
        key: str | None,
        payload: str,
        contract: str,
        now: float,
        *,
        apply_delay: float = 0.0,
        visible_delay: float | None = None,
        terminal_non_commit: bool = False,
        terminal_at: float | None = None,
    ) -> SupplierReply:
        if contract == "none" or not key:
            cur = self.conn.execute(
                """INSERT INTO effects (key, payload, contract, accepted_at, applied_at, visible_at)
                   VALUES (?, ?, 'none', ?, ?, ?)""",
                (key, payload, now, now + apply_delay, now + apply_delay),
            )
            self.conn.commit()
            applied = apply_delay == 0
            return SupplierReply(
                "applied" if applied else "accepted",
                str(cur.lastrowid),
                False,
                "unkeyed_apply",
            )
        row = self.conn.execute(
            "SELECT * FROM effects WHERE key = ? ORDER BY effect_id", (key,)
        ).fetchone()
        if row is not None:
            if row["payload"] != payload:
                return SupplierReply("rejected", None, False, "payload_mismatch")
            if (
                row["terminal_non_commit"]
                and row["terminal_at"] is not None
                and now >= row["terminal_at"]
                and (row["applied_at"] is None or now < row["applied_at"])
            ):
                self.conn.execute(
                    """UPDATE effects SET applied_at = ?, visible_at = ?, contract = ?
                       WHERE effect_id = ?""",
                    (now, now, contract, row["effect_id"]),
                )
                self.conn.commit()
                return SupplierReply("applied", str(row["effect_id"]), False, "terminal_retry")
            age = now - row["accepted_at"]
            if contract == "native" and age > self.retention_s:
                # Retention ended. A second apply is a new effect.
                cur = self.conn.execute(
                    """INSERT INTO effects (key, payload, contract, accepted_at, applied_at, visible_at)
                       VALUES (?, ?, 'native', ?, ?, ?)""",
                    (key, payload, now, now, now),
                )
                self.conn.commit()
                return SupplierReply("applied", str(cur.lastrowid), False, "retention_elapsed")
            if row["applied_at"] is not None and now >= row["applied_at"]:
                return SupplierReply("applied", str(row["effect_id"]), True, "replay")
            return SupplierReply("accepted", str(row["effect_id"]), True, "replay_pending")
        applied_at = now + apply_delay
        visible_at = applied_at if visible_delay is None else now + visible_delay
        cur = self.conn.execute(
            """INSERT INTO effects
               (key, payload, contract, accepted_at, applied_at, visible_at, terminal_at, terminal_non_commit)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                key,
                payload,
                contract,
                now,
                None if apply_delay > 0 else applied_at,
                visible_at,
                terminal_at,
                1 if terminal_non_commit else 0,
            ),
        )
        if apply_delay > 0:
            self.conn.execute(
                "UPDATE effects SET applied_at = ? WHERE effect_id = ?",
                (applied_at, cur.lastrowid),
            )
        self.conn.commit()
        status = "applied" if apply_delay == 0 else "accepted"
        return SupplierReply(status, str(cur.lastrowid), False, "first_accept")

    def lookup(self, key: str, now: float) -> str:
        """Return applied, accepted, or not_found.

        ``applied`` is returned only once the effect is both committed and visible.
        A row that exists but is not yet visible, or that can still commit later,
        is not reported as a terminal absence.
        """
        rows = self.conn.execute(
            "SELECT * FROM effects WHERE key = ? ORDER BY effect_id", (key,)
        ).fetchall()
        for row in rows:
            if row["applied_at"] is not None and now >= row["applied_at"] and now >= row["visible_at"]:
                return "applied"
            if row["applied_at"] is not None and now < row["visible_at"]:
                return "not_found"
            if row["applied_at"] is not None and now < row["applied_at"]:
                return "not_found"
        if not rows:
            return "not_found"
        return "not_found"

    def terminal_absence(self, key: str, now: float) -> bool:
        """True only under the explicit terminal-non-commit promise."""
        rows = self.conn.execute(
            "SELECT * FROM effects WHERE key = ?", (key,)
        ).fetchall()
        if not rows:
            return False
        for row in rows:
            if not row["terminal_non_commit"]:
                return False
            if row["terminal_at"] is None or now < row["terminal_at"]:
                return False
            if row["applied_at"] is not None and now >= row["applied_at"]:
                return False
        return self.lookup(key, now) == "not_found"

    def effect_count(self, key: str | None = None, now: float | None = None) -> int:
        sql = "SELECT COUNT(*) AS n FROM effects WHERE applied_at IS NOT NULL"
        args: list = []
        if now is not None:
            sql += " AND applied_at <= ?"
            args.append(now)
        if key is not None:
            sql += " AND key = ?"
            args.append(key)
        return int(self.conn.execute(sql, args).fetchone()["n"])

    def applied_keys(self, now: float) -> dict[str, int]:
        rows = self.conn.execute(
            """SELECT key, COUNT(*) AS n FROM effects
               WHERE applied_at IS NOT NULL AND applied_at <= ? AND key IS NOT NULL
               GROUP BY key""",
            (now,),
        ).fetchall()
        return {r["key"]: int(r["n"]) for r in rows}

    def advance_clock_apply(self, now: float) -> None:
        """Apply effects whose apply time has arrived. Used by scheduled late commits."""
        self.conn.execute(
            """UPDATE effects SET applied_at = ?
               WHERE applied_at IS NOT NULL AND applied_at <= ?""",
            (now, now),
        )
        self.conn.commit()
