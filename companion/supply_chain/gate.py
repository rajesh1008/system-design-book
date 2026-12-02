"""Seven-artifact manifest, two signatures, and a revocation drill."""

from __future__ import annotations

import hashlib
import json
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

# Public teaching seeds. These are not production key material.
SEEDS = {
    "producer": b"supply-chain-fixture-producer-seed",
    "approver": b"supply-chain-fixture-approver-seed",
}


def _key(name: str) -> Ed25519PrivateKey:
    # Ed25519 seeds are 32 bytes. The published label is hashed so the fixture
    # key is reproducible and obviously not an operational secret.
    return Ed25519PrivateKey.from_private_bytes(hashlib.sha256(SEEDS[name]).digest())


def _canon(document: dict) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":")).encode()


def artifact_set() -> list[dict]:
    return [
        {"name": "model-weights", "kind": "model", "body": [0.1, 0.2, 0.3, 0.4]},
        {"name": "container", "kind": "image-descriptor", "body": {"name": "refund-worker", "digest": "sha256:fixture"}},
        {"name": "fixture-core", "kind": "package", "version": "1.2.0"},
        {"name": "skill", "kind": "skill", "body": "read-only instructions"},
        {"name": "prompt", "kind": "prompt", "body": "propose, do not decide"},
        {"name": "policy", "kind": "policy", "body": {"limit_cents": 2000}},
        {"name": "tool", "kind": "tool", "body": {"name": "refund", "effect": True}},
    ]


def manifest(version="1.0.0", artifacts=None) -> dict:
    artifacts = artifacts if artifacts is not None else artifact_set()
    body = {"version": version, "artifacts": artifacts}
    body["digest"] = hashlib.sha256(_canon({"version": version, "artifacts": artifacts})).hexdigest()
    return body


def sign(document: dict, role: str) -> str:
    return _key(role).sign(_canon(document)).hex()


def verify_sig(document: dict, signature: str, role: str) -> bool:
    try:
        _key(role).public_key().verify(bytes.fromhex(signature), _canon(document))
        return True
    except Exception:
        return False


class Gate:
    def __init__(self):
        self.revoked = set()
        self.active = None
        self.events = []
        self.expected = {"fixture-core": "1.2.0"}

    def _note(self, name, detail):
        self.events.append({"event": name, "detail": detail})

    def admit(self, document, producer_sig, approval_sig):
        if not approval_sig:
            self._note("reject", "independent_release_approval_required")
            return "independent_release_approval_required"
        if "producer" in self.revoked or document["digest"] in self.revoked:
            self._note("reject", "signing_key_revoked")
            return "signing_key_revoked"
        if not verify_sig(document, producer_sig, "producer") or not verify_sig(document, approval_sig, "approver"):
            self._note("reject", "invalid_signature")
            return "invalid_signature"
        for artifact in document["artifacts"]:
            if artifact["name"] in self.expected and artifact.get("version") not in (None, self.expected[artifact["name"]]):
                self._note("reject", "dependency_substitution")
                return "dependency_substitution"
        self._note("admit", document["digest"])
        return "admitted"

    def activate(self, document):
        if "producer" in self.revoked:
            self._note("reject", "signing_key_revoked")
            return "signing_key_revoked"
        if self.active and self.active["digest"] == document["digest"]:
            self._note("reject", "same_version_conflict")
            return "same_version_conflict"
        if self.active and _version_tuple(document["version"]) < _version_tuple(self.active["version"]):
            self._note("reject", "lower_version_rejected")
            return "lower_version_rejected"
        self.active = document
        self._note("activate", document["digest"])
        return "active"

    def revoke_producer(self):
        self.revoked.add("producer")
        if self.active:
            self.active_digest = self.active["digest"]
            self.active = None
        self._note("revoke", "producer")

    def use(self):
        if self.active is None:
            self._note("reject", "deployment_not_active")
            return "deployment_not_active"
        self._note("use", self.active["digest"])
        return "used"


def _version_tuple(text: str):
    return tuple(int(part) for part in text.split("."))


def drill():
    original = manifest()
    producer = sign(original, "producer")
    approval = sign(original, "approver")
    gate = Gate()
    steps = [
        {"step": "validate", "result": gate.admit(original, producer, approval)},
        {"step": "activate", "result": gate.activate(original)},
        {"step": "use", "result": gate.use()},
    ]
    gate.revoke_producer()
    steps.append({"step": "restart_use", "result": gate.use()})
    steps.append({"step": "redeploy", "result": gate.admit(original, producer, approval)})
    fresh = Gate()
    fresh.admit(original, producer, approval)
    fresh.activate(original)
    older = manifest("0.9.0")
    steps.append({"step": "lower_version", "result": _activate_signed(fresh, older)})
    steps.append({"step": "same_version", "result": fresh.activate(original)})
    return {"steps": steps, "events": gate.events + fresh.events, "active_after_revoke": None}


def _activate_signed(gate: Gate, document: dict) -> str:
    gate.admit(document, sign(document, "producer"), sign(document, "approver"))
    return gate.activate(document)
