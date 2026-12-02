"""Change management for agent-proposed changes, ITSM style.

Change types: standard (pre-authorized template, low risk), normal (assessed and approved by a change
authority), emergency (expedited, reviewed afterwards). An agent may raise a change; it may execute
only standard changes whose template it is registered for, outside freeze windows, within blast radius.
"""
STANDARD_TEMPLATES = {"restart-worker-pod": {"max_blast": 1}, "rotate-gateway-cert": {"max_blast": 3}}

def risk(change):
    s = {"low": 1, "medium": 2, "high": 3}[change["impact"]] * {"low": 1, "medium": 2, "high": 3}[change["likelihood"]]
    return "low" if s <= 2 else "medium" if s <= 4 else "high"

def decide(change, agent_templates, freeze=False):
    if change.get("template") in STANDARD_TEMPLATES:
        t = STANDARD_TEMPLATES[change["template"]]
        if change["template"] not in agent_templates: return "refuse: agent not registered for template"
        if freeze: return "queue: freeze window"
        if change["blast_radius"] > t["max_blast"]: return "route: normal change (blast radius above template)"
        return "execute: standard change"
    if change.get("emergency"):
        return "route: emergency change authority (human)"
    return f"route: normal change, {risk(change)} risk, change authority approval required"
