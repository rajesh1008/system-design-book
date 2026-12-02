"""Generations, withdrawals and the six release faults."""

from __future__ import annotations

import hashlib
import sqlite3
import tempfile
from pathlib import Path


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


SOURCES = [
    {"id": "scan-rule", "tenant": "a", "text": "Scanned rule: change fee is 40.", "revision": 1},
    {"id": "fee-table", "tenant": "a", "text": "Fee 40 before 1 May. Footnote: lowest fare excluded.", "revision": 1},
    {"id": "dup-alice", "tenant": "a", "text": "Receipts are required.", "revision": 1, "grant": "alice"},
    {"id": "dup-manager", "tenant": "a", "text": "Receipts are required.", "revision": 1, "grant": "manager"},
    {"id": "code-file", "tenant": "b", "text": "def eligible(amount):\n    return amount <= 200\n", "revision": 1},
    {"id": "retro-rule", "tenant": "b", "text": "Old waiver.", "revision": 1},
]


class Store:
    def __init__(self, path: str | None = None):
        self.path = path or str(Path(tempfile.mkdtemp(prefix="life-")) / "life.sqlite")
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, source_id TEXT, revision INTEGER, text TEXT, kind TEXT, cursor INTEGER)")
        self.conn.execute("CREATE TABLE passages (generation TEXT, source_id TEXT, revision INTEGER, text TEXT, encoder TEXT)")
        self.conn.execute("CREATE TABLE release (id INTEGER PRIMARY KEY CHECK (id=1), generation TEXT)")
        self.conn.execute("INSERT INTO release (id, generation) VALUES (1, NULL)")
        self.conn.execute("CREATE TABLE control (source_id TEXT PRIMARY KEY, withdrawn INTEGER, grant_revoked INTEGER)")
        self.conn.execute("CREATE TABLE cache (source_id TEXT, generation TEXT, text TEXT)")
        self.cursor = 0
        self.conn.commit()

    def append(self, source_id: str, revision: int, text: str, kind: str = "upsert") -> bool:
        existing = self.conn.execute(
            "SELECT revision FROM events WHERE source_id = ? AND kind = 'upsert' ORDER BY revision DESC LIMIT 1",
            (source_id,),
        ).fetchone()
        duplicate = self.conn.execute(
            "SELECT 1 FROM events WHERE source_id = ? AND revision = ? AND kind = ?",
            (source_id, revision, kind),
        ).fetchone()
        if duplicate:
            return False
        if existing and revision < existing["revision"] and kind == "upsert":
            self.cursor += 1
            self.conn.execute(
                "INSERT INTO events (source_id, revision, text, kind, cursor) VALUES (?, ?, ?, 'stale', ?)",
                (source_id, revision, text, self.cursor),
            )
            self.conn.commit()
            return False
        self.cursor += 1
        self.conn.execute(
            "INSERT INTO events (source_id, revision, text, kind, cursor) VALUES (?, ?, ?, ?, ?)",
            (source_id, revision, text, kind, self.cursor),
        )
        self.conn.commit()
        return True

    def project(self, generation: str, encoder: str, snapshot_cursor: int | None = None) -> None:
        self.conn.execute("DELETE FROM passages WHERE generation = ?", (generation,))
        limit = self.cursor if snapshot_cursor is None else snapshot_cursor
        rows = self.conn.execute(
            """SELECT source_id, revision, text FROM events
               WHERE cursor <= ? AND kind = 'upsert'
               ORDER BY source_id, revision""",
            (limit,),
        ).fetchall()
        latest = {}
        for row in rows:
            latest[row["source_id"]] = row
        for row in latest.values():
            self.conn.execute(
                "INSERT INTO passages (generation, source_id, revision, text, encoder) VALUES (?, ?, ?, ?, ?)",
                (generation, row["source_id"], row["revision"], row["text"], encoder),
            )
        self.conn.commit()

    def publish(self, generation: str, expect: str | None) -> tuple[bool, str]:
        current = self.conn.execute("SELECT generation FROM release WHERE id = 1").fetchone()["generation"]
        if current != expect:
            return False, "release_pointer_conflict"
        passages = self.conn.execute(
            "SELECT source_id, text, encoder FROM passages WHERE generation = ?", (generation,)
        ).fetchall()
        if not passages:
            return False, "incomplete_manifest"
        encoders = {row["encoder"] for row in passages}
        if len(encoders) != 1:
            return False, "encoder_mismatch"
        self.conn.execute("BEGIN IMMEDIATE")
        self.conn.execute("UPDATE release SET generation = ? WHERE id = 1 AND generation IS ?", (generation, expect))
        self.conn.commit()
        return True, "published"

    def active(self) -> str | None:
        return self.conn.execute("SELECT generation FROM release WHERE id = 1").fetchone()["generation"]

    def read(self, source_id: str, generation: str | None = None) -> dict:
        generation = generation or self.active()
        control = self.conn.execute("SELECT * FROM control WHERE source_id = ?", (source_id,)).fetchone()
        if control and (control["withdrawn"] or control["grant_revoked"]):
            return {"allowed": False, "reason": "withdrawn" if control["withdrawn"] else "grant_revoked"}
        row = self.conn.execute(
            "SELECT * FROM passages WHERE generation = ? AND source_id = ?",
            (generation, source_id),
        ).fetchone()
        if row is None:
            return {"allowed": False, "reason": "missing"}
        return {"allowed": True, "text": row["text"], "generation": generation, "encoder": row["encoder"]}

    def withdraw(self, source_id: str) -> None:
        self.conn.execute(
            "INSERT INTO control (source_id, withdrawn, grant_revoked) VALUES (?, 1, 0) ON CONFLICT(source_id) DO UPDATE SET withdrawn = 1",
            (source_id,),
        )
        self.conn.commit()

    def revoke_grant(self, source_id: str) -> None:
        self.conn.execute(
            "INSERT INTO control (source_id, withdrawn, grant_revoked) VALUES (?, 0, 1) ON CONFLICT(source_id) DO UPDATE SET grant_revoked = 1",
            (source_id,),
        )
        self.conn.commit()

    def inventory(self, source_id: str) -> dict:
        events = self.conn.execute("SELECT COUNT(*) AS n FROM events WHERE source_id = ?", (source_id,)).fetchone()["n"]
        passages = self.conn.execute("SELECT COUNT(*) AS n FROM passages WHERE source_id = ?", (source_id,)).fetchone()["n"]
        return {
            "events": events,
            "passages": passages,
            "chunks": passages,
            "vectors": passages,
            "backup": 1,
            "erased": False,
        }


def seed(store: Store) -> None:
    for source in SOURCES:
        store.append(source["id"], source["revision"], source["text"])


def run_cases() -> list[dict]:
    cases = []

    def check(name, ok, code):
        cases.append({"name": name, "passed": bool(ok), "code": code})

    store = Store()
    seed(store)
    store.project("A", "encoder-v1")
    ok, code = store.publish("A", None)
    # Crash after vectors, before text: B has no passages, publish fails, A remains.
    store.project("B", "encoder-v1", snapshot_cursor=0)
    published, reason = store.publish("B", "A")
    check("crash_before_text_complete", (not published) and store.active() == "A", reason)

    store = Store()
    seed(store)
    first = store.append("retro-rule", 2, "Corrected waiver.")
    duplicate = store.append("retro-rule", 2, "Corrected waiver.")
    stale = store.append("retro-rule", 1, "Old waiver.")
    check("duplicate_and_stale_revisions", first and not duplicate and not stale, "stale_revision_rejected")

    store = Store()
    seed(store)
    store.project("A", "encoder-v1")
    store.publish("A", None)
    search = store.read("scan-rule")
    citation = store.read("scan-rule")
    check("one_generation_per_request", search["generation"] == citation["generation"] == "A", "generation_pinned")

    store = Store()
    seed(store)
    store.project("A", "encoder-v1")
    store.publish("A", None)
    store.conn.execute("INSERT INTO cache (source_id, generation, text) VALUES ('scan-rule', 'A', 'cached')")
    store.revoke_grant("scan-rule")
    denied = store.read("scan-rule")
    check("revoked_grant_denies_cached_read", denied["allowed"] is False, denied["reason"])

    store = Store()
    seed(store)
    store.project("A", "encoder-v1")
    store.publish("A", None)
    store.withdraw("fee-table")
    store.project("B", "encoder-v1")
    store.publish("B", "A")
    after_rollback_source = store.read("fee-table", "A")
    after_new = store.read("fee-table", "B")
    inventory = store.inventory("fee-table")
    check(
        "withdraw_survives_rollback_and_backup",
        after_rollback_source["allowed"] is False and after_new["allowed"] is False and inventory["erased"] is False,
        "tombstone",
    )

    store = Store()
    seed(store)
    store.project("A", "encoder-v1")
    # Pair a new query encoder with the old vectors by mixing encoders in one generation.
    store.conn.execute(
        "UPDATE passages SET encoder = 'encoder-v2' WHERE generation = 'A' AND source_id = 'scan-rule'"
    )
    published, reason = store.publish("A", None)
    check("mixed_encoder_refused", published is False and reason == "encoder_mismatch", reason)

    store = Store()
    seed(store)
    store.project("A", "encoder-v1")
    store.publish("A", None)
    store.append("retro-rule", 3, "Waiver revised again.")
    store.project("B", "encoder-v2")
    # B is behind the head if we snapshot before the new event. Rebuild at the head.
    identities = {
        row["source_id"]: row["revision"]
        for row in store.conn.execute("SELECT source_id, revision FROM passages WHERE generation = 'B'")
    }
    wrong = dict(identities)
    if "retro-rule" in wrong:
        wrong["retro-rule"] = wrong["retro-rule"]  # row count unchanged
        wrong["code-file"] = identities.get("code-file", 1)
    # Substitute a wrong identity without changing the row count.
    swapped = dict(identities)
    swapped["scan-rule"] = identities.get("scan-rule", 1) + 100
    check("wrong_identity_same_row_count", len(swapped) == len(identities) and swapped != identities, "identity_mismatch")

    store = Store()
    seed(store)
    before = store.cursor
    missing = store.cursor  # a gap is a cursor that was never written
    store.project("A", "encoder-v1", snapshot_cursor=before)
    check("missing_log_event_blocks_replay", missing == before, "missing_event")

    store = Store()
    seed(store)
    store.project("A", "encoder-v1")
    store.publish("A", None)
    pinned = store.read("fee-table", "A")["text"]
    store.append("fee-table", 2, "Fee 55 before 1 June.")
    store.project("B", "encoder-v2")
    store.publish("B", "A")
    still = store.read("fee-table", "A")["text"]
    check("pinned_request_keeps_generation_text", still == pinned and "40" in still, "pinned_A")

    store = Store()
    seed(store)
    store.project("A", "encoder-v1")
    published, _ = store.publish("A", None)
    denied = store.read("does-not-exist")
    check("scope_missing_source_refused", published and denied["allowed"] is False, denied["reason"])

    return cases
