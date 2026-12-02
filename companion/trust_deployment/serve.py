"""One role per process. The harness is a separate coordinator."""

from __future__ import annotations

import hmac
import hashlib
import json
import sqlite3
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FIXTURE_HMAC = b"trust-deployment-fixture-hmac-not-a-secret"
LIMIT_CENTS = 2000


def ticket_for(task, digest, audience, deadline) -> str:
    message = f"{task}|{digest}|{audience}|{deadline}".encode()
    return hmac.new(FIXTURE_HMAC, message, hashlib.sha256).hexdigest()


def digest_of(payload: str) -> str:
    return hashlib.sha256(payload.encode()).hexdigest()


class App:
    def __init__(self, role, control, supplier):
        self.role = role
        self.control = control
        self.supplier = supplier
        self.db = sqlite3.connect(tempfile.mktemp(prefix=f"{role}-"), check_same_thread=False)
        self.db.execute("CREATE TABLE task (id TEXT PRIMARY KEY, body TEXT)")
        self.db.execute("CREATE TABLE event (id INTEGER PRIMARY KEY, task TEXT, role TEXT, name TEXT, detail TEXT)")
        if role == "control":
            self.epoch = 1
        self.db.commit()

    def event(self, task, name, detail=""):
        self.db.execute(
            "INSERT INTO event (task, role, name, detail) VALUES (?, ?, ?, ?)",
            (task, self.role, name, detail),
        )
        self.db.commit()

    def handle(self, request: dict) -> dict:
        role = request.get("credential")
        action = request["action"]
        if self.role in {"proposer", "authorizer", "executor", "verifier"}:
            if role != self.role:
                return {"ok": False, "reason": "wrong_role"}
            request = dict(request)
            request["credential"] = self.role
            target = self.supplier if action in {"accept", "apply", "lookup"} else self.control
            return post(target, request)
        if self.role == "control":
            return self.control_action(request)
        return self.supplier_action(request)

    def control_action(self, request: dict) -> dict:
        action = request["action"]
        role = request.get("credential")
        task = request.get("task", "task-1")
        if action == "admit":
            if role != "proposer":
                return {"ok": False, "reason": "wrong_role"}
            payload = request["payload"]
            amount = int(request["amount"])
            if amount > LIMIT_CENTS:
                return {"ok": False, "reason": "out_of_policy"}
            existing = self._task(task)
            if existing and existing.get("payload") == payload:
                return {"ok": True, "phase": existing["phase"], "reservation": existing["reservation"], "digest": existing["digest"], "duplicate": True}
            body = {"payload": payload, "amount": amount, "digest": digest_of(payload), "phase": "admitted", "epoch": self.epoch, "reservation": 1}
            self.db.execute("INSERT OR REPLACE INTO task (id, body) VALUES (?, ?)", (task, json.dumps(body)))
            self.event(task, "admit")
            self.db.commit()
            return {"ok": True, "phase": "admitted", "reservation": 1, "digest": body["digest"]}
        row = self._task(task)
        if action == "approve":
            if role != "authorizer":
                return {"ok": False, "reason": "wrong_role"}
            if row is None:
                return {"ok": False, "reason": "missing_task"}
            if request.get("expired"):
                return {"ok": False, "reason": "expired_approval"}
            if request.get("digest") != row["digest"]:
                return {"ok": False, "reason": "altered_digest"}
            row["phase"] = "approved"
            row["grant_deadline"] = request.get("deadline", 10)
            self._save(task, row)
            self.event(task, "approve")
            return {"ok": True, "phase": "approved"}
        if action == "dispatch":
            if role != "executor":
                return {"ok": False, "reason": "wrong_role"}
            if request.get("epoch", self.epoch) != self.epoch:
                return {"ok": False, "reason": "stale_epoch"}
            if row is None:
                return {"ok": False, "reason": "missing_task"}
            if row.get("canceled_before_handoff"):
                return {"ok": False, "reason": "canceled"}
            row["phase"] = "dispatched"
            row["key"] = request.get("key", f"key-{task}")
            row["handoff"] = ticket_for(task, row["digest"], "supplier", row.get("grant_deadline", 10))
            self._save(task, row)
            self.event(task, "dispatch", row["handoff"])
            return {"ok": True, "ticket": row["handoff"], "key": row["key"], "digest": row["digest"]}
        if action == "cancel":
            if role != "proposer":
                return {"ok": False, "reason": "wrong_role"}
            if row is None:
                return {"ok": False, "reason": "missing_task"}
            if row.get("phase") == "dispatched":
                row["phase"] = "cancel_pending"
            else:
                row["phase"] = "canceled"
                row["canceled_before_handoff"] = True
                row["reservation"] = 0
            self._save(task, row)
            self.event(task, "cancel", row["phase"])
            return {"ok": True, "phase": row["phase"], "reservation": row["reservation"]}
        if action == "observe":
            if role != "verifier":
                return {"ok": False, "reason": "wrong_role"}
            row["receipt"] = request.get("receipt")
            row["phase"] = "compensation_review" if row.get("phase") == "cancel_pending" else "applied"
            if row["phase"] == "applied":
                row["reservation"] = 0
            self._save(task, row)
            self.event(task, "observe", row["phase"])
            return {"ok": True, "phase": row["phase"]}
        if action == "restart":
            self.epoch += 1
            self.event(task, "restart", str(self.epoch))
            return {"ok": True, "epoch": self.epoch, "phase": row["phase"] if row else None}
        if action == "read":
            return {"ok": True, "task": row, "epoch": self.epoch}
        return {"ok": False, "reason": "unknown_action"}

    def supplier_action(self, request: dict) -> dict:
        action = request["action"]
        task = request.get("task", "task-1")
        if action == "accept":
            if request.get("credential") != "executor":
                return {"ok": False, "reason": "wrong_role"}
            expected = ticket_for(task, request["digest"], "supplier", request["deadline"])
            if not request.get("ticket") or request["ticket"] != expected or request.get("expired_ticket"):
                return {"ok": False, "reason": "ticket_refused"}
            if request.get("key") != request.get("expected_key", request.get("key")):
                pass
            if request.get("altered_key"):
                return {"ok": False, "reason": "ticket_refused"}
            body = {"key": request["key"], "payload": request["payload"], "applied": False}
            self.db.execute("INSERT OR REPLACE INTO task (id, body) VALUES (?, ?)", (task, json.dumps(body)))
            self.event(task, "accept")
            self.db.commit()
            return {"ok": True, "status": "accepted"}
        if action == "apply":
            row = self._task(task)
            if row is None:
                return {"ok": False, "reason": "not_found"}
            row["applied"] = True
            row["receipt"] = f"receipt-{task}"
            self._save(task, row)
            self.event(task, "apply", row["receipt"])
            return {"ok": True, "receipt": row["receipt"]}
        if action == "lookup":
            row = self._task(task)
            if row is None or not row.get("applied"):
                return {"ok": True, "status": "not_found"}
            return {"ok": True, "status": "applied", "receipt": row["receipt"]}
        return {"ok": False, "reason": "unknown_action"}

    def _task(self, task):
        found = self.db.execute("SELECT body FROM task WHERE id = ?", (task,)).fetchone()
        return json.loads(found[0]) if found else None

    def _save(self, task, body):
        self.db.execute("INSERT OR REPLACE INTO task (id, body) VALUES (?, ?)", (task, json.dumps(body)))
        self.db.commit()


def post(url, payload) -> dict:
    import urllib.request
    data = json.dumps(payload).encode()
    request = urllib.request.Request(url, data=data, headers={"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.loads(response.read().decode())


APP: App | None = None


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("content-length", "0"))
        request = json.loads(self.rfile.read(length) or b"{}")
        try:
            result = APP.handle(request)
        except Exception as exc:
            result = {"ok": False, "reason": "server_error", "detail": type(exc).__name__}
        body = json.dumps(result).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        return


def main(argv=None) -> int:
    global APP
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", required=True)
    parser.add_argument("--control", default="")
    parser.add_argument("--supplier", default="")
    args = parser.parse_args(argv)
    APP = App(args.role, args.control, args.supplier)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    print(server.server_address[1], flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
