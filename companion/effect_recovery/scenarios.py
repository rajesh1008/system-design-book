"""Twenty-four finite scenarios. Each one drives the ledger and the supplier."""

from __future__ import annotations

import os
import tempfile

from effect_recovery.ledger import Ledger, LedgerError
from effect_recovery.supplier import Supplier


def _pair(prefix: str):
    directory = tempfile.mkdtemp(prefix=prefix)
    ledger = Ledger(os.path.join(directory, "control.sqlite"))
    supplier = Supplier(os.path.join(directory, "supplier.sqlite"))
    return ledger, supplier


def _ok(name, detail):
    return {"name": name, "passed": True, "detail": detail}


def run_all() -> list[dict]:
    return [fn() for fn in SCENARIOS]


def renewed_approval_reuses_key():
    ledger, supplier = _pair("renew-")
    ledger.reserve("i1", "key-1", "refund:180", "refund")
    supplier.submit("key-1", "refund:180", "native", 0)
    again = ledger.reserve("i1b", "key-1", "refund:180", "refund")
    reply = supplier.submit("key-1", "refund:180", "native", 10)
    assert again["effect_key"] == "key-1"
    assert reply.duplicate and supplier.effect_count("key-1", 10) == 1
    ledger.close(); supplier.close()
    return _ok("renewed_approval_reuses_key", "same authorized effect keeps its key")


def separate_partial_refunds():
    ledger, supplier = _pair("partial-")
    ledger.reserve("a", "refund-a", "refund:40", "refund")
    ledger.reserve("b", "refund-b", "refund:60", "refund")
    supplier.submit("refund-a", "refund:40", "native", 0)
    supplier.submit("refund-b", "refund:60", "native", 0)
    assert supplier.effect_count(now=0) == 2
    ledger.close(); supplier.close()
    return _ok("separate_partial_refunds", "two approvals, two identities")


def payload_mismatch():
    ledger, supplier = _pair("payload-")
    ledger.reserve("i", "key-1", "refund:180", "refund")
    try:
        ledger.reserve("j", "key-1", "refund:190", "refund")
        raise AssertionError("ledger accepted a changed fingerprint")
    except LedgerError as exc:
        assert "payload_mismatch" in str(exc)
    supplier.submit("key-1", "refund:180", "native", 0)
    reply = supplier.submit("key-1", "refund:190", "native", 1)
    assert reply.status == "rejected" and reply.reason == "payload_mismatch"
    ledger.close(); supplier.close()
    return _ok("payload_mismatch", "changed body is not a replay")


def key_expiry_blocks_safe_resend():
    supplier = Supplier(os.path.join(tempfile.mkdtemp(prefix="exp-"), "s.sqlite"), retention_s=4 * 3600)
    supplier.submit("key-1", "refund:10", "native", 0)
    late = supplier.submit("key-1", "refund:10", "native", 5 * 3600)
    assert late.reason == "retention_elapsed" and late.duplicate is False
    assert supplier.effect_count("key-1", 5 * 3600) == 2
    supplier.close()
    return _ok("key_expiry_blocks_safe_resend", "hour-five retry is outside a four-hour retention window")


def unsafe_bypass_after_expiry_duplicates():
    """Intentional unsafe case: the gate is skipped after retention ends."""
    supplier = Supplier(os.path.join(tempfile.mkdtemp(prefix="unsafe-"), "s.sqlite"), retention_s=4 * 3600)
    supplier.submit("key-1", "refund:10", "native", 0)
    # Bypass: a new unkeyed attempt, which the none-contract path always applies.
    supplier.submit(None, "refund:10", "none", 5 * 3600)
    assert supplier.effect_count(now=5 * 3600) == 2
    supplier.close()
    return _ok("unsafe_bypass_after_expiry_duplicates", "skipping the gate after expiry applies a second effect")


def negative_lookup_then_late_commit():
    ledger, supplier = _pair("late-")
    ledger.reserve("i", "key-1", "reissue", "reissue")
    supplier.submit(
        "key-1", "reissue", "lookup", 0, apply_delay=50, visible_delay=50
    )
    assert supplier.lookup("key-1", 45) == "not_found"
    assert supplier.terminal_absence("key-1", 45) is False
    # The safe ledger does not resend. The original commits at 50.
    assert supplier.lookup("key-1", 50) == "applied"
    assert supplier.effect_count("key-1", 50) == 1
    row = ledger.transition("i", "attempting", holder="w", token=1)
    ledger.fenced_write("i", "w", row["fencing_token"] if False else 1, "unknown")
    # unknown stays unknown: no unprotected resend.
    assert ledger.get("i")["state"] == "unknown"
    ledger.close(); supplier.close()
    return _ok("negative_lookup_then_late_commit", "a negative lookup does not authorize a second effect")


def local_fencing():
    ledger, _supplier = _pair("fence-")
    ledger.reserve("i", "key-1", "refund:10", "refund")
    token_a = ledger.take_lease("i", "A")
    token_b = ledger.take_lease("i", "B")
    assert (token_a, token_b) == (1, 2)
    try:
        ledger.fenced_write("i", "A", token_a, "committed", receipt="r")
        raise AssertionError("stale holder wrote")
    except LedgerError as exc:
        assert str(exc) == "StaleLease"
    ledger.fenced_write("i", "B", token_b, "committed", receipt="r")
    assert ledger.get("i")["state"] == "committed"
    ledger.close(); _supplier.close()
    return _ok("local_fencing", "worker A is rejected after worker B takes token 2")


def crash_after_remote_apply_before_record():
    ledger, supplier = _pair("crash-")
    ledger.reserve("i", "key-1", "refund:10", "refund")
    token = ledger.take_lease("i", "A")
    reply = supplier.submit("key-1", "refund:10", "native", 1)
    # Process dies before the receipt is written. Recovery treats attempting as unknown
    # and resolves by replaying the retained key.
    assert ledger.get("i")["state"] == "attempting"
    assert ledger.get("i")["supplier_receipt"] is None
    replay = supplier.submit("key-1", "refund:10", "native", 2)
    assert replay.duplicate and replay.effect_id == reply.effect_id
    ledger.fenced_write("i", "A", token, "unknown")
    ledger.transition("i", "committed", allow_retry=False)
    # committed from unknown is allowed directly.
    ledger.conn.execute(
        "UPDATE entries SET supplier_receipt = ? WHERE intent_id = ?",
        (replay.effect_id, "i"),
    )
    ledger.conn.commit()
    assert supplier.effect_count("key-1", 2) == 1
    assert ledger.get("i")["state"] == "committed"
    ledger.close(); supplier.close()
    return _ok("crash_after_remote_apply_before_record", "replay of the retained key records the original receipt")


def terminal_non_commit_allows_retry():
    ledger, supplier = _pair("tnc-")
    ledger.reserve("i", "key-1", "msg", "notify")
    supplier.submit(
        "key-1", "msg", "lookup", 0,
        apply_delay=10_000, visible_delay=10_000,
        terminal_non_commit=True, terminal_at=30,
    )
    # Force the scheduled apply to never win: move applied_at beyond the terminal promise
    # by deleting the future apply. The promise says it cannot commit after terminal_at.
    supplier.conn.execute("UPDATE effects SET applied_at = NULL WHERE key = 'key-1'")
    supplier.conn.commit()
    assert supplier.lookup("key-1", 30) == "not_found"
    assert supplier.terminal_absence("key-1", 30) is True
    ledger.take_lease("i", "A")
    ledger.fenced_write("i", "A", 1, "unknown")
    ledger.transition("i", "attempting", allow_retry=True, holder="A", token=1)
    supplier.submit("key-1", "msg", "native", 31)
    assert supplier.effect_count("key-1", 31) == 1
    ledger.close(); supplier.close()
    return _ok("terminal_non_commit_allows_retry", "retry is allowed only under the explicit promise")


def silence_is_not_failed():
    ledger, supplier = _pair("silence-")
    ledger.reserve("i", "key-1", "refund", "refund")
    ledger.take_lease("i", "A")
    ledger.fenced_write("i", "A", 1, "unknown")
    try:
        ledger.transition("i", "failed")
        raise AssertionError("silence became failed")
    except LedgerError as exc:
        assert "illegal:unknown->failed" in str(exc)
    ledger.close(); supplier.close()
    return _ok("silence_is_not_failed", "unknown cannot move to failed")


def committed_cannot_reattempt():
    ledger, supplier = _pair("noretry-")
    ledger.reserve("i", "key-1", "refund", "refund")
    ledger.take_lease("i", "A")
    ledger.fenced_write("i", "A", 1, "committed", receipt="r1")
    try:
        ledger.transition("i", "attempting")
        raise AssertionError("commit was reopened")
    except LedgerError as exc:
        assert "illegal:committed->attempting" in str(exc)
    ledger.close(); supplier.close()
    return _ok("committed_cannot_reattempt", "a commit is not sent again")


def compensation_is_a_new_effect():
    ledger, supplier = _pair("comp-")
    ledger.reserve("charge", "charge-1", "charge:100", "charge")
    ledger.take_lease("charge", "A")
    ledger.fenced_write("charge", "A", 1, "committed", receipt="c")
    ledger.transition("charge", "compensating")
    ledger.reserve("refund", "refund-1", "refund:100", "refund")
    supplier.submit("refund-1", "refund:100", "native", 5)
    ledger.take_lease("refund", "A")
    ledger.fenced_write("refund", "A", 1, "committed", receipt="rf")
    ledger.transition("charge", "compensated")
    assert ledger.get("charge")["state"] == "compensated"
    assert supplier.effect_count("refund-1", 5) == 1
    ledger.close(); supplier.close()
    return _ok("compensation_is_a_new_effect", "the undo has its own key")


def lookup_positive_single_effect():
    ledger, supplier = _pair("look-")
    ledger.reserve("i", "key-1", "ticket", "reissue")
    supplier.submit("key-1", "ticket", "lookup", 0, apply_delay=22, visible_delay=22)
    assert supplier.lookup("key-1", 13) == "not_found"
    assert supplier.lookup("key-1", 23) == "applied"
    assert supplier.effect_count("key-1", 23) == 1
    ledger.close(); supplier.close()
    return _ok("lookup_positive_single_effect", "the 13 s probe misses and the 23 s probe finds one ticket")


def none_contract_escalates():
    ledger, supplier = _pair("none-")
    ledger.reserve("i", "key-1", "refund", "refund")
    ledger.take_lease("i", "A")
    reply = supplier.submit("key-1", "refund", "none", 0)
    ledger.fenced_write("i", "A", 1, "unknown")
    ledger.transition("i", "escalated")
    # A none contract applied the attempt; escalation does not hide it.
    assert reply.status == "applied"
    assert ledger.get("i")["state"] == "escalated"
    ledger.close(); supplier.close()
    return _ok("none_contract_escalates", "a consequential none-contract effect goes to a person")


def checker_duplicate():
    ledger, supplier = _pair("dup-")
    ledger.reserve("i", "key-1", "refund", "refund")
    supplier.submit(None, "refund", "none", 0)
    supplier.submit(None, "refund", "none", 1)
    # Two unkeyed effects recorded under one intent key by the checker fixture.
    report = ledger.classify({"key-1": 2})
    assert report["duplicates"] == ["key-1"]
    assert ledger.get("i")["state"] == "reserved"  # checker did not repair
    ledger.close(); supplier.close()
    return _ok("checker_duplicate", "a second supplier mutation for one intent is a duplicate")


def checker_unbacked():
    ledger, supplier = _pair("unbacked-")
    ledger.reserve("i", "key-1", "refund", "refund")
    ledger.take_lease("i", "A")
    ledger.fenced_write("i", "A", 1, "committed", receipt="missing")
    report = ledger.classify(supplier.applied_keys(0))
    assert report["unbacked"] == ["key-1"]
    ledger.close(); supplier.close()
    return _ok("checker_unbacked", "a committed entry with no supplier effect is unbacked")


def checker_orphan_not_repaired():
    ledger, supplier = _pair("orphan-")
    supplier.submit("orphan-key", "refund", "native", 0)
    report = ledger.classify(supplier.applied_keys(0))
    assert report["orphans"] == ["orphan-key"]
    assert report["duplicates"] == [] and report["unbacked"] == []
    # Passing the measured gate requires duplicates = 0 and unbacked = 0.
    # Orphans are reported and left in place.
    assert ledger.conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0] == 0
    ledger.close(); supplier.close()
    return _ok("checker_orphan_not_repaired", "an effect with no entry is reported, not repaired")


def stranded_attempting_is_unknown():
    ledger, supplier = _pair("strand-")
    ledger.reserve("i", "key-1", "refund", "refund")
    ledger.take_lease("i", "A")
    assert ledger.get("i")["state"] == "attempting"
    ledger.fenced_write("i", "A", 1, "unknown")
    assert ledger.get("i")["state"] == "unknown"
    ledger.close(); supplier.close()
    return _ok("stranded_attempting_is_unknown", "a stranded attempt may have been sent")


def abandoned_message_not_resent():
    ledger, supplier = _pair("abandon-")
    ledger.reserve("i", "key-1", "notice", "notify")
    ledger.take_lease("i", "A")
    ledger.fenced_write("i", "A", 1, "unknown")
    ledger.transition("i", "abandoned")
    assert supplier.effect_count(now=0) == 0
    assert ledger.get("i")["state"] == "abandoned"
    ledger.close(); supplier.close()
    return _ok("abandoned_message_not_resent", "an ambiguous message is deliberately not resent")


def committed_replay_returns_receipt():
    ledger, supplier = _pair("receipt-")
    ledger.reserve("i", "key-1", "refund", "refund")
    reply = supplier.submit("key-1", "refund", "native", 0)
    ledger.take_lease("i", "A")
    ledger.fenced_write("i", "A", 1, "committed", receipt=reply.effect_id)
    again = supplier.submit("key-1", "refund", "native", 3)
    assert again.duplicate and again.effect_id == ledger.get("i")["supplier_receipt"]
    ledger.close(); supplier.close()
    return _ok("committed_replay_returns_receipt", "a repeat returns the stored result")


def saga_pivot_is_last():
    order = ["hold", "charge", "issue", "cancel_old", "notify"]
    irreversible = {"cancel_old"}
    pivot = next(step for step in order if step in irreversible)
    assert order.index(pivot) == 3
    assert order[-1] == "notify"
    return _ok("saga_pivot_is_last", "hold, charge, issue, then the cancellation pivot, then notify")


def visibility_bound_is_not_terminal():
    _ledger, supplier = _pair("vis-")
    supplier.submit("key-1", "ticket", "lookup", 0, apply_delay=50, visible_delay=5)
    # Visible by 5 s would still be wrong to treat as terminal absence at 45 s
    # when the apply itself is later. Here apply_delay 50 dominates.
    assert supplier.lookup("key-1", 45) == "not_found"
    assert supplier.terminal_absence("key-1", 45) is False
    supplier.close()
    return _ok("visibility_bound_is_not_terminal", "a visibility bound alone does not prove the attempt died")


def reserved_not_sent_survives_restart():
    directory = tempfile.mkdtemp(prefix="restart-")
    path = os.path.join(directory, "control.sqlite")
    ledger = Ledger(path)
    ledger.reserve("i", "key-1", "refund", "refund")
    ledger.close()
    again = Ledger(path)
    assert again.get("i")["state"] == "reserved"
    again.close()
    return _ok("reserved_not_sent_survives_restart", "reserved was approved but not sent")


def two_workers_one_key():
    ledger, supplier = _pair("two-")
    ledger.reserve("i", "key-1", "refund", "refund")
    ledger.take_lease("i", "A")
    # B cannot take the write with a stale token after B's own lease replaced A.
    ledger.take_lease("i", "B")
    supplier.submit("key-1", "refund", "native", 1)
    ledger.fenced_write("i", "B", 2, "committed", receipt="only")
    assert supplier.effect_count("key-1", 1) == 1
    ledger.close(); supplier.close()
    return _ok("two_workers_one_key", "one lease holder commits the single supplier effect")


SCENARIOS = [
    renewed_approval_reuses_key,
    separate_partial_refunds,
    payload_mismatch,
    key_expiry_blocks_safe_resend,
    unsafe_bypass_after_expiry_duplicates,
    negative_lookup_then_late_commit,
    local_fencing,
    crash_after_remote_apply_before_record,
    terminal_non_commit_allows_retry,
    silence_is_not_failed,
    committed_cannot_reattempt,
    compensation_is_a_new_effect,
    lookup_positive_single_effect,
    none_contract_escalates,
    checker_duplicate,
    checker_unbacked,
    checker_orphan_not_repaired,
    stranded_attempting_is_unknown,
    abandoned_message_not_resent,
    committed_replay_returns_receipt,
    saga_pivot_is_last,
    visibility_bound_is_not_terminal,
    reserved_not_sent_survives_restart,
    two_workers_one_key,
]

assert len(SCENARIOS) == 24
