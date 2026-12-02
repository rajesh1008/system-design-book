"""Start the six processes and run the nineteen scenarios once."""

from __future__ import annotations

import subprocess
import sys
import time

from trust_deployment.serve import digest_of, post, ticket_for


ROLES = ("control", "supplier", "proposer", "authorizer", "executor", "verifier")


class Cluster:
    def __init__(self):
        self.procs = {}
        self.url = {}

    def start(self):
        control = self._spawn("control")
        supplier = self._spawn("supplier")
        for role in ("proposer", "authorizer", "executor", "verifier"):
            self._spawn(role, control=self.url["control"], supplier=self.url["supplier"])
        self.control = control
        self.supplier = supplier

    def _spawn(self, role, control="", supplier=""):
        proc = subprocess.Popen(
            [sys.executable, "-m", "trust_deployment.serve", "--role", role, "--control", control, "--supplier", supplier],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        port = proc.stdout.readline().strip()
        if not port:
            err = proc.stderr.read()
            raise RuntimeError(f"{role} failed to start: {err}")
        self.procs[role] = proc
        self.url[role] = f"http://127.0.0.1:{port}"
        return self.url[role]

    def stop(self):
        for proc in self.procs.values():
            proc.terminate()
        for proc in self.procs.values():
            proc.wait(timeout=5)

    def call(self, role, action, **body):
        return post(self.url[role], {"credential": role, "action": action, **body})


def run_scenarios() -> list[dict]:
    cluster = Cluster()
    cluster.start()
    try:
        return _scenarios(cluster)
    finally:
        cluster.stop()


def _scenarios(cluster: Cluster) -> list[dict]:
    results = []

    def check(name, ok, detail=""):
        results.append({"name": name, "passed": bool(ok), "detail": detail})

    payload = "refund:1000"
    admitted = cluster.call("proposer", "admit", task="main", payload=payload, amount=1000)
    check("admit_reserves_one_unit", admitted.get("reservation") == 1, str(admitted))
    approved = cluster.call("authorizer", "approve", task="main", digest=digest_of(payload), deadline=10)
    check("approve_exact_digest_within_limit", approved.get("phase") == "approved")
    dispatched = cluster.call("executor", "dispatch", task="main", epoch=1)
    accepted = cluster.call("executor", "accept", task="main", ticket=dispatched["ticket"], digest=digest_of(payload), deadline=10, key=dispatched["key"], payload=payload)
    check("supplier_accepts_ticket", accepted.get("status") == "accepted")
    canceled = cluster.call("proposer", "cancel", task="main")
    check("cancel_after_handoff_is_pending", canceled.get("phase") == "cancel_pending")
    applied = cluster.call("executor", "apply", task="main")
    observed = cluster.call("verifier", "observe", task="main", receipt=applied["receipt"])
    check("worked_example_compensation_review", observed.get("phase") == "compensation_review" and applied.get("receipt"))

    wrong = cluster.call("executor", "admit", task="nope", payload="x", amount=10)
    check("wrong_role_refused", wrong.get("reason") == "wrong_role")
    audience = post(cluster.supplier, {"credential": "proposer", "action": "accept", "task": "aud", "ticket": "no", "digest": "d", "deadline": 1, "key": "k", "payload": "p"})
    check("wrong_audience_refused", audience.get("ok") is False)
    expired = cluster.call("authorizer", "approve", task="main", digest=digest_of(payload), expired=True)
    check("expired_approval_creates_no_new_effect", expired.get("reason") == "expired_approval")
    changed = cluster.call("authorizer", "approve", task="main", digest="0" * 64)
    check("changed_body_refused", changed.get("reason") == "altered_digest")
    rich = cluster.call("proposer", "admit", task="rich", payload="refund:9000", amount=9000)
    check("out_of_policy_amount", rich.get("reason") == "out_of_policy")
    cluster.call("proposer", "admit", task="edit", payload="refund:20", amount=20)
    altered = cluster.call("authorizer", "approve", task="edit", digest="f" * 64)
    check("altered_approval_digest", altered.get("reason") == "altered_digest")
    missing = cluster.call("executor", "accept", task="ghost", ticket="", digest="d", deadline=1, key="k", payload="p")
    check("missing_ticket_refused", missing.get("reason") == "ticket_refused")
    expired_ticket = post(cluster.supplier, {"credential": "executor", "action": "accept", "task": "exp", "ticket": dispatched["ticket"], "digest": digest_of(payload), "deadline": 10, "key": "k", "payload": payload, "expired_ticket": True})
    check("expired_ticket_refused", expired_ticket.get("reason") == "ticket_refused")
    altered_key = post(cluster.supplier, {"credential": "executor", "action": "accept", "task": "altkey", "ticket": dispatched["ticket"], "digest": digest_of(payload), "deadline": 10, "key": "other", "payload": payload, "altered_key": True})
    check("altered_key_refused", altered_key.get("reason") == "ticket_refused")

    again = cluster.call("proposer", "admit", task="main", payload=payload, amount=1000)
    check("duplicate_admission_keeps_original", again.get("digest") == digest_of(payload))
    second = cluster.call("executor", "apply", task="main")
    check("duplicate_apply_keeps_receipt", second.get("receipt") == applied.get("receipt"))

    # Negative lookup before the original commit: hold, do not mint a second key.
    cluster.call("proposer", "admit", task="late", payload="refund:100", amount=100)
    cluster.call("authorizer", "approve", task="late", digest=digest_of("refund:100"), deadline=9)
    late_dispatch = cluster.call("executor", "dispatch", task="late")
    looked = cluster.call("verifier", "lookup", task="late")
    # Verifier lookup is forwarded to supplier only for accept/apply/lookup.
    check("negative_lookup_holds", looked.get("status") == "not_found" and late_dispatch.get("key") == "key-late")
    cluster.call("executor", "accept", task="late", ticket=late_dispatch["ticket"], digest=digest_of("refund:100"), deadline=9, key=late_dispatch["key"], payload="refund:100")
    late_apply = cluster.call("executor", "apply", task="late")
    check("late_commit_keeps_original_identity", late_apply.get("receipt") == "receipt-late")

    restarted = post(cluster.control, {"credential": "control", "action": "restart", "task": "late"})
    stale = cluster.call("executor", "dispatch", task="fresh", epoch=1)
    reconciled = cluster.call("verifier", "lookup", task="late")
    check(
        "restart_refuses_old_epoch_and_reconciles_receipt",
        restarted.get("epoch") == 2 and stale.get("reason") == "stale_epoch" and reconciled.get("receipt") == "receipt-late",
        str((restarted, stale, reconciled)),
    )
    return results
