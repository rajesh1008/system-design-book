"""Executable refund boundary. Separate from the TLA+ model; not a refinement proof."""

from __future__ import annotations


class Model:
    def __init__(self):
        self.grant = "none"
        self.canceled = False
        self.dispatched = False
        self.grant_at_dispatch = None
        self.accepted = False
        self.applied = False
        self.key = "refund-1"
        self.reservation = 0
        self.settled = 0
        self.lookups = []

    def approve(self):
        if self.grant == "none":
            self.grant = "approved"

    def expire(self):
        if self.grant == "approved":
            self.grant = "expired"

    def cancel(self):
        self.canceled = True

    def dispatch(self) -> bool:
        if self.grant != "approved" or self.canceled or self.dispatched:
            return False
        self.dispatched = True
        self.grant_at_dispatch = self.grant
        self.reservation = 1
        return True

    def lose_response(self):
        return self.dispatched

    def accept(self):
        if self.dispatched:
            self.accepted = True

    def apply(self):
        if self.accepted:
            self.applied = True

    def lookup(self) -> str:
        status = "applied" if self.applied else "not_found"
        self.lookups.append(status)
        return status

    def restart(self):
        return {
            "key": self.key,
            "applied": self.applied,
            "reservation": self.reservation,
        }

    def ok(self) -> bool:
        effects = 1 if self.applied else 0
        if effects > 1:
            return False
        if self.dispatched and self.grant_at_dispatch != "approved":
            return False
        if self.settled > self.reservation and self.applied:
            return False
        if self.applied:
            self.settled = 1
        return self.reservation + (0 if self.applied else 0) >= self.settled
