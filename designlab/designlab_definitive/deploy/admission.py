"""Admission policy checks for the refund namespace, in plain Python (a stand-in for an
admission controller such as a policy engine; the rules, not the engine, are the point)."""
import glob, os, re, sys, yaml

def load(paths):
    docs = []
    for p in paths:
        for d in yaml.safe_load_all(open(p)):
            if d: d["_file"] = os.path.basename(p); docs.append(d)
    return docs

def pod_spec(d):
    k = d["kind"]
    if k in ("Deployment", "StatefulSet", "Job"): return d["spec"]["template"]["spec"], d["spec"]["template"]["metadata"].get("labels", {})
    if k == "CronJob": t = d["spec"]["jobTemplate"]["spec"]["template"]; return t["spec"], t["metadata"].get("labels", {})
    return None, None

def check(docs):
    f = []
    def add(rule, d, msg): f.append((rule, f'{d["kind"]}/{d["metadata"]["name"]}', msg))
    pdbs = [d for d in docs if d["kind"] == "PodDisruptionBudget"]
    hpas = {d["spec"]["scaleTargetRef"]["name"]: d for d in docs if d["kind"] == "HorizontalPodAutoscaler"}
    nps = [d for d in docs if d["kind"] == "NetworkPolicy"]
    for d in docs:
        spec, labels = pod_spec(d)
        if spec is None: continue
        sc = spec.get("securityContext", {})
        if not sc.get("runAsNonRoot"): add("R3", d, "pod does not require runAsNonRoot")
        for c in spec["containers"]:
            if "@sha256:" not in c["image"]: add("R1", d, f'image {c["image"]} not pinned by digest')
            r = c.get("resources", {})
            if not r.get("requests") or not r.get("limits"): add("R2", d, f'container {c["name"]} lacks requests or limits')
            csc = c.get("securityContext", {})
            if csc.get("allowPrivilegeEscalation", True) or not csc.get("readOnlyRootFilesystem") or "ALL" not in csc.get("capabilities", {}).get("drop", []):
                add("R3", d, f'container {c["name"]} security context too permissive')
            if d["kind"] == "Deployment" and "readinessProbe" not in c: add("R4", d, f'container {c["name"]} has no readiness probe')
        if labels.get("tier") == "effect-path":
            if spec.get("priorityClassName") != "effect-path": add("R6", d, "effect-path pod without effect-path priority")
            if spec.get("terminationGracePeriodSeconds", 30) < 30: add("R6", d, "grace period too short to finish an in-flight effect")
        if d["kind"] == "Deployment":
            sel = d["spec"]["selector"]["matchLabels"]
            mine = [p for p in pdbs if p["spec"]["selector"]["matchLabels"].items() <= labels.items()]
            reps = hpas[d["metadata"]["name"]]["spec"]["minReplicas"] if d["metadata"]["name"] in hpas else d["spec"].get("replicas", 1)
            if reps > 1 and not mine: add("R5", d, "replicated Deployment without a PodDisruptionBudget")
            for p in mine:
                ma = p["spec"].get("minAvailable")
                if isinstance(ma, int) and ma >= reps: add("R7", d, f"PDB minAvailable {ma} >= replicas {reps}: node drains will block")
    sas = [d for d in docs if d["kind"] == "ServiceAccount"]
    for s in sas:
        if s.get("automountServiceAccountToken", True): add("R8", s, "service account token automounted")
    namespaces = {d["metadata"].get("namespace") for d in docs if d["kind"] in ("Deployment", "CronJob")}
    for ns in namespaces:
        if not any(n["metadata"].get("namespace") == ns and n["spec"]["podSelector"] == {} and set(n["spec"].get("policyTypes", [])) >= {"Ingress", "Egress"} for n in nps):
            f.append(("R9", f"Namespace/{ns}", "no default-deny NetworkPolicy for ingress and egress"))
    return f

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    paths = sys.argv[1:] or sorted(glob.glob(os.path.join(here, "k8s", "*.yaml")))
    res = check(load(paths))
    for r in res: print(*r, sep=" | ")
    print(f"{len(res)} findings")
