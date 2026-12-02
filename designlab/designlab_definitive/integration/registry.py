"""Enterprise agent registry and reusable domain capabilities.

A registry entry is a contract the platform can check: owner, the capabilities it exposes, the
domain capabilities (shared, versioned business functions) it consumes, data classes, autonomy
level, and current evaluation evidence. Resolution refuses entries whose evidence is stale or
whose consumed capabilities are not published at a compatible major version.
"""
REQUIRED = ("agent_id", "owner_team", "exposes", "consumes", "data_classes", "autonomy", "evaluation")
AUTONOMY = ("suggest", "assisted", "bounded", "unattended")

def problems(entry, capabilities, today, max_eval_age_days=30):
    p = [f"missing {k}" for k in REQUIRED if k not in entry]
    if p: return p
    if entry["autonomy"] not in AUTONOMY: p.append("unknown autonomy level")
    ev = entry["evaluation"]
    if today - ev["date"] > max_eval_age_days: p.append("evaluation evidence stale")
    if entry["autonomy"] in ("bounded", "unattended") and ev.get("pass_rate_lower_95", 0) < ev.get("gate", 0.9):
        p.append("autonomy above what evidence supports")
    for name, ver in entry["consumes"].items():
        pub = capabilities.get(name)
        if pub is None: p.append(f"consumes unpublished capability {name}")
        elif pub["version"].split(".")[0] != ver.split(".")[0]: p.append(f"{name}: needs v{ver}, published v{pub['version']}")
        elif "restricted" in pub.get("data_classes", ()) and "restricted" not in entry["data_classes"]:
            p.append(f"{name}: handles restricted data the agent is not cleared for")
    return p
