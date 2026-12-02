"""Reviewed labels for the four claims. This does not discover truth from prose."""

from __future__ import annotations

DOCUMENTS = [
    {"id": "vendor-v2", "origin": "vendor", "primary": True, "version": "v2", "claim": "p95", "value": 140, "copied_from": None},
    {"id": "lab-v2", "origin": "independent-lab", "primary": True, "version": "v2", "claim": "p95", "value": 190, "copied_from": None},
    {"id": "press-1", "origin": "press", "primary": False, "version": "v2", "claim": "p95", "value": 140, "copied_from": "vendor-v2"},
    {"id": "press-2", "origin": "press", "primary": False, "version": "v2", "claim": "p95", "value": 140, "copied_from": "vendor-v2"},
    {"id": "vendor-v1", "origin": "vendor", "primary": True, "version": "v1", "claim": "p95", "value": 60, "copied_from": None},
    {"id": "policy", "origin": "controller", "primary": True, "version": "current", "claim": "retention", "value": 7, "copied_from": None},
    {"id": "price", "origin": "vendor", "primary": True, "version": "current", "claim": "price", "value": 0.04, "unit": "accepted_task", "copied_from": None},
]


QUESTIONS = {
    "p95": {
        "text": "v2 p95 <= 150 ms at 100 requests/s",
        "outcome": "Contested",
        "origins": ["vendor", "independent-lab"],
    },
    "retention": {
        "text": "Active policy promises <= 7 days of raw-log retention",
        "outcome": "Supported as a policy promise",
    },
    "cost": {
        "text": "Cost <= 0.04 per verified outcome",
        "outcome": "Unresolved denominator mismatch",
    },
    "voice": {
        "text": "Assisted-voice error <= 2%",
        "outcome": "Unresolved missing facet",
    },
}


def primary_origins(claim: str) -> list[str]:
    seen = []
    for doc in DOCUMENTS:
        if doc["claim"] != claim or doc["copied_from"] or not doc["primary"]:
            continue
        if doc.get("version") not in (None, "v2", "current") and claim == "p95":
            continue
        if doc["origin"] not in seen:
            seen.append(doc["origin"])
    return seen


def audit_claim(name: str) -> dict:
    question = QUESTIONS[name]
    return {"claim": question["text"], "outcome": question["outcome"]}


def investigate(budget: int = 8) -> dict:
    """Eight local steps. No live search."""
    steps = [
        "read vendor-v2", "read lab-v2", "follow press-1", "follow press-2",
        "read vendor-v1", "read policy", "read price", "lookup assisted-voice",
    ]
    return {
        "steps": steps[:budget],
        "budget": budget,
        "latency": "contested",
        "unresolved_facets": ["cost per verified outcome", "assisted-voice error"],
        "stopping_state": "qualified partial answer",
        "live_web_searches": 0,
    }


def quote_changed(original: str, quoted: str) -> bool:
    return original.casefold() != quoted.casefold()
