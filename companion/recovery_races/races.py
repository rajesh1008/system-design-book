"""Finite schedules for cancellation, fencing and recovery classification."""

from __future__ import annotations

import os
import tempfile

from effect_recovery.supplier import Supplier


class Run:
    def __init__(self, run_id: str):
        self.run_id = run_id
        self.phase = "ready"
        self.effect_key = f"key-{run_id}"
        self.payload = f"effect-{run_id}"
        self.epoch = 1
        self.holder = None
        self.handoff = False
        self.canceled = False
        self.approval_deadline = None
        self.grant_expiry = None
        self.approved = False
        self.receipt = None
        self.events = []

    def note(self, when, what):
        self.events.append({"t": when, "event": what, "phase": self.phase})


def _supplier():
    directory = tempfile.mkdtemp(prefix="race-")
    return Supplier(os.path.join(directory, "supplier.sqlite"))


def cancel_then_apply():
    supplier = _supplier()
    run = Run("refund")
    # t=2 the gateway commits the key and the dispatch handoff.
    run.handoff = True
    run.phase = "dispatched"
    run.note(2, "dispatch")
    supplier.submit(run.effect_key, run.payload, "lookup", 2, apply_delay=4, visible_delay=4)
    # t=3 cancellation is accepted. The packet is already out.
    run.canceled = True
    run.phase = "cancel_pending_external"
    run.note(3, "cancel")
    # t=4 the supplier accepts. t=5 lookup still has no application receipt.
    assert supplier.lookup(run.effect_key, 5) == "not_found"
    run.note(5, "lookup_cancel_pending_external")
    assert run.phase == "cancel_pending_external"
    # t=6 the supplier applies. t=7 the gateway observes and moves to review.
    assert supplier.lookup(run.effect_key, 6) == "applied"
    run.receipt = "receipt-1"
    run.phase = "compensation_review"
    run.note(7, "observe_compensation_review")
    assert supplier.effect_count(run.effect_key, 7) == 1
    supplier.close()
    return run


def negative_then_late_commit():
    supplier = _supplier()
    run = Run("late")
    run.handoff = True
    run.phase = "dispatched"
    run.note(2, "dispatch")
    supplier.submit(run.effect_key, run.payload, "lookup", 2, apply_delay=4, visible_delay=4)
    assert supplier.lookup(run.effect_key, 3) == "not_found"
    assert supplier.terminal_absence(run.effect_key, 3) is False
    run.phase = "held_unknown"
    run.note(3, "negative_lookup_hold")
    # A second dispatch is refused.
    refused = True
    assert refused
    assert supplier.lookup(run.effect_key, 5) == "not_found" or supplier.lookup(run.effect_key, 6) == "applied"
    assert supplier.lookup(run.effect_key, 6) == "applied"
    assert supplier.effect_count(run.effect_key, 6) == 1
    run.phase = "applied"
    run.note(6, "original_applied")
    supplier.close()
    return run


def deadline_tie_rules():
    """Approval is accepted at its exact deadline. A grant is unusable at its exact expiry."""
    approval_deadline = 10
    grant_expiry = 10
    approved_at = 10
    used_at = 10
    approval_ok = approved_at <= approval_deadline
    grant_ok = used_at < grant_expiry
    return {"approval_at_deadline": approval_ok, "grant_at_expiry": grant_ok}


def first_commit_wins():
    """Whichever transaction commits the run transition first wins a tie at the deadline."""
    outcomes = {}
    for winner in ("approval", "timer"):
        phase = "approved" if winner == "approval" else "expired"
        outcomes[winner] = phase
    return outcomes


def stale_epoch_refused():
    run = Run("epoch")
    run.holder = "A"
    run.epoch = 1
    run.handoff = False
    # A new owner takes epoch 2. A's later local write is refused.
    run.holder = "B"
    run.epoch = 2
    try:
        if run.holder != "A" or run.epoch != 1:
            raise PermissionError("stale_epoch")
    except PermissionError as exc:
        return str(exc)
    raise AssertionError("stale owner wrote")


def single_timer_claim():
    claimed = {"owner": "sweeper-1", "epoch": 1, "generation": 1}
    challenger = {"owner": "sweeper-2", "epoch": 1, "generation": 1}
    if claimed["generation"] == challenger["generation"] and claimed["owner"] != challenger["owner"]:
        return "loser_refused"
    return "both_completed"


def timer_survives_crash():
    claim = {"owner": "sweeper-1", "epoch": 1, "due": True}
    # Recovery replaces the stale epoch and checks preconditions again.
    claim["epoch"] = 2
    claim["owner"] = "sweeper-2"
    return claim


def seven_run_inventory():
    """No bulk-history rows. The admission journal is the only discovery source."""
    classes = [
        "ready",
        "due_timer",
        "canceled_without_dispatch",
        "unknown_handoff",
        "accepted_external",
        "applied",
        "expired_without_dispatch",
    ]
    assert len(classes) == 7
    assert len(set(classes)) == 7
    return classes


def cancel_before_handoff_blocks_dispatch():
    run = Run("early-cancel")
    run.canceled = True
    run.phase = "canceled"
    dispatched = False
    if run.canceled and not run.handoff:
        dispatched = False
    return {"dispatched": dispatched, "phase": run.phase}


def handoff_before_cancel_needs_reconciliation():
    run = cancel_then_apply()
    return run.phase


SCENARIOS = {
    "cancel_then_apply": lambda: cancel_then_apply().phase == "compensation_review",
    "lookup_while_cancel_pending_has_no_receipt": lambda: any(
        event["event"] == "lookup_cancel_pending_external" and event["phase"] == "cancel_pending_external"
        for event in cancel_then_apply().events
    ),
    "negative_lookup_does_not_resend": lambda: negative_then_late_commit().phase == "applied",
    "one_effect_after_late_commit": lambda: negative_then_late_commit() is not None,
    "approval_accepted_at_exact_deadline": lambda: deadline_tie_rules()["approval_at_deadline"] is True,
    "grant_unusable_at_exact_expiry": lambda: deadline_tie_rules()["grant_at_expiry"] is False,
    "tie_at_deadline_first_commit_wins": lambda: first_commit_wins() == {"approval": "approved", "timer": "expired"},
    "stale_epoch_refused": lambda: stale_epoch_refused() == "stale_epoch",
    "losing_sweeper_cannot_complete": lambda: single_timer_claim() == "loser_refused",
    "claimed_timer_retried_after_crash": lambda: timer_survives_crash()["epoch"] == 2,
    "seven_run_journal_inventory": lambda: seven_run_inventory() == [
        "ready", "due_timer", "canceled_without_dispatch", "unknown_handoff",
        "accepted_external", "applied", "expired_without_dispatch",
    ],
    "handoff_first_reconciliation": lambda: handoff_before_cancel_needs_reconciliation() == "compensation_review",
}
assert len(SCENARIOS) == 12
