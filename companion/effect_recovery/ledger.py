"""Nine-state effect ledger. Transitions are enforced in code."""

from __future__ import annotations

import sqlite3

STATES = (
    "reserved",
    "attempting",
    "committed",
    "failed",
    "unknown",
    "escalated",
    "abandoned",
    "compensating",
    "compensated",
)

_ALLOWED = {
    ("reserved", "attempting"),
    ("attempting", "committed"),
    ("attempting", "failed"),
    ("attempting", "unknown"),
    ("unknown", "committed"),
    ("unknown", "attempting"),  # only with a retained key or terminal non-commit
    ("unknown", "escalated"),
    ("unknown", "abandoned"),
    ("committed", "compensating"),
    ("committed", "escalated"),
    ("compensating", "compensated"),
    ("compensating", "escalated"),
}


class LedgerError(Exception):
    pass


class Ledger:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=FULL")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS entries (
                intent_id TEXT PRIMARY KEY,
                effect_key TEXT NOT NULL,
                payload TEXT NOT NULL,
                tool TEXT NOT NULL,
                state TEXT NOT NULL,
                lease_holder TEXT,
                fencing_token INTEGER NOT NULL DEFAULT 0,
                supplier_receipt TEXT,
                owner TEXT,
                resolution TEXT
            )"""
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def get(self, intent_id: str):
        return self.conn.execute(
            "SELECT * FROM entries WHERE intent_id = ?", (intent_id,)
        ).fetchone()

    def reserve(self, intent_id: str, effect_key: str, payload: str, tool: str):
        existing = self.conn.execute(
            "SELECT * FROM entries WHERE effect_key = ?", (effect_key,)
        ).fetchone()
        if existing is not None:
            if existing["payload"] != payload:
                raise LedgerError("payload_mismatch")
            if existing["state"] == "committed":
                return existing
            return existing
        self.conn.execute(
            """INSERT INTO entries (intent_id, effect_key, payload, tool, state)
               VALUES (?, ?, ?, ?, 'reserved')""",
            (intent_id, effect_key, payload, tool),
        )
        self.conn.commit()
        return self.get(intent_id)

    def transition(self, intent_id: str, new_state: str, *, holder: str | None = None, token: int | None = None, allow_retry: bool = False):
        row = self.get(intent_id)
        if row is None:
            raise LedgerError("missing")
        pair = (row["state"], new_state)
        if pair not in _ALLOWED:
            raise LedgerError(f"illegal:{row['state']}->{new_state}")
        if pair == ("unknown", "attempting") and not allow_retry:
            raise LedgerError("retry_requires_retained_key_or_terminal_non_commit")
        if pair == ("unknown", "failed"):
            raise LedgerError("silence_is_not_failed")
        self.conn.execute(
            """UPDATE entries SET state = ?, lease_holder = COALESCE(?, lease_holder),
               fencing_token = COALESCE(?, fencing_token) WHERE intent_id = ?""",
            (new_state, holder, token, intent_id),
        )
        self.conn.commit()
        return self.get(intent_id)

    def take_lease(self, intent_id: str, holder: str) -> int:
        row = self.get(intent_id)
        if row is None:
            raise LedgerError("missing")
        if row["state"] not in ("reserved", "unknown", "attempting"):
            raise LedgerError("not_leasable")
        token = int(row["fencing_token"]) + 1
        state = "attempting" if row["state"] != "unknown" else row["state"]
        self.conn.execute(
            """UPDATE entries SET fencing_token = ?, lease_holder = ?, state = ?
               WHERE intent_id = ?""",
            (token, holder, state, intent_id),
        )
        self.conn.commit()
        return token

    def fenced_write(self, intent_id: str, holder: str, token: int, new_state: str, receipt: str | None = None) -> None:
        row = self.get(intent_id)
        if row is None:
            raise LedgerError("missing")
        if token != row["fencing_token"] or holder != row["lease_holder"]:
            raise LedgerError("StaleLease")
        if (row["state"], new_state) not in _ALLOWED and row["state"] != new_state:
            raise LedgerError(f"illegal:{row['state']}->{new_state}")
        self.conn.execute(
            """UPDATE entries SET state = ?, supplier_receipt = COALESCE(?, supplier_receipt)
               WHERE intent_id = ?""",
            (new_state, receipt, intent_id),
        )
        self.conn.commit()

    def classify(self, supplier_keys_applied: dict[str, int]) -> dict[str, list[str]]:
        """Read-only comparison. Never repairs."""
        rows = self.conn.execute("SELECT * FROM entries").fetchall()
        ledger_keys = {r["effect_key"]: r for r in rows}
        duplicates, unbacked, orphans = [], [], []
        for key, count in supplier_keys_applied.items():
            if count > 1:
                duplicates.append(key)
            if key not in ledger_keys:
                orphans.append(key)
        for key, row in ledger_keys.items():
            if row["state"] == "committed" and supplier_keys_applied.get(key, 0) == 0:
                unbacked.append(key)
        return {"duplicates": duplicates, "unbacked": unbacked, "orphans": orphans}
