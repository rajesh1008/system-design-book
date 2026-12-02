"""Step 18: Kubernetes manifests for the capstone services, generated from one service catalog, then checked.

The catalog declares each service, its replicas, whether it is on the effect path, and WHICH SERVICES IT
CALLS. Manifests are generated from it (Namespace, PriorityClass, ServiceAccounts, Deployments, a
StatefulSet, Services, PodDisruptionBudgets, HorizontalPodAutoscalers and NetworkPolicies), so the
network policy is derived from the same call graph the architecture diagram shows. Checks:
  1. the Chapter 26 admission rules (deploy.admission) report no findings;
  2. the pod-to-pod reachability the NetworkPolicies allow equals the declared call graph exactly;
  3. a rollout order exists (dependencies first) and is computed from the call graph;
  4. every replicated workload keeps capacity during a voluntary node drain;
  5. seeded mutants (unpinned image, missing probe, missing default deny, an extra egress edge) are caught.
These are teaching manifests for a hypothetical platform; they have not been applied to a cluster.
"""
import copy, os, yaml
from deploy.admission import check
from foundations.dag import topo_order

NS = "capstone"
DIGEST = "@sha256:" + "0123456789abcdef" * 4
PROVIDER_CIDR = "203.0.113.0/24"     # documentation range standing in for the payment provider and model API
CATALOG = {
    "planner-agent":    {"replicas": 3, "port": 8080, "effect": False, "calls": ["model-gateway", "tool-gateway", "approval-service"], "hpa": (3, 12)},
    "task-worker":      {"replicas": 4, "port": 8080, "effect": True,  "calls": ["tool-gateway", "workflow-store"], "hpa": (4, 32)},
    "approval-service": {"replicas": 2, "port": 8443, "effect": False, "calls": ["workflow-store"]},
    "tool-gateway":     {"replicas": 3, "port": 8443, "effect": True,  "calls": ["workflow-store"], "external": True},
    "model-gateway":    {"replicas": 2, "port": 8443, "effect": False, "calls": [], "external": True},
    "workflow-store":   {"replicas": 3, "port": 5432, "effect": True,  "calls": [], "stateful": True},
}

def _container(name, s):
    return {"name": name, "image": f"registry.example.internal/capstone/{name}{DIGEST}",
            "ports": [{"containerPort": s["port"], "name": "svc"}],
            "resources": {"requests": {"cpu": "250m", "memory": "256Mi"}, "limits": {"cpu": "1", "memory": "1Gi"}},
            "readinessProbe": {"tcpSocket": {"port": s["port"]}, "periodSeconds": 5},
            "livenessProbe": {"tcpSocket": {"port": s["port"]}, "periodSeconds": 10, "failureThreshold": 6},
            "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True, "capabilities": {"drop": ["ALL"]}}}

def _pod(name, s):
    labels = {"app": name, "tier": "effect-path" if s["effect"] else "control"}
    spec = {"serviceAccountName": name, "terminationGracePeriodSeconds": 60 if s["effect"] else 30,
            "securityContext": {"runAsNonRoot": True, "seccompProfile": {"type": "RuntimeDefault"}},
            "topologySpreadConstraints": [{"maxSkew": 1, "topologyKey": "topology.kubernetes.io/zone",
                                           "whenUnsatisfiable": "DoNotSchedule", "labelSelector": {"matchLabels": {"app": name}}}],
            "containers": [_container(name, s)]}
    if s["effect"]: spec["priorityClassName"] = "effect-path"
    return {"metadata": {"labels": labels}, "spec": spec}

def manifests(catalog=CATALOG):
    docs = [{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": NS, "labels": {"pod-security.kubernetes.io/enforce": "restricted"}}},
            {"apiVersion": "scheduling.k8s.io/v1", "kind": "PriorityClass", "metadata": {"name": "effect-path"}, "value": 100000,
             "globalDefault": False, "description": "Services that move money or hold workflow state."},
            {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": {"name": "default-deny", "namespace": NS},
             "spec": {"podSelector": {}, "policyTypes": ["Ingress", "Egress"]}}]
    dns = {"to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}}}], "ports": [{"port": 53, "protocol": "UDP"}]}
    for name, s in catalog.items():
        meta = {"name": name, "namespace": NS, "labels": {"app": name}}
        docs.append({"apiVersion": "v1", "kind": "ServiceAccount", "metadata": {"name": name, "namespace": NS}, "automountServiceAccountToken": False})
        if s.get("stateful"):
            docs.append({"apiVersion": "apps/v1", "kind": "StatefulSet", "metadata": meta, "spec": {
                "serviceName": name, "replicas": s["replicas"], "selector": {"matchLabels": {"app": name}}, "template": _pod(name, s),
                "volumeClaimTemplates": [{"metadata": {"name": "data"}, "spec": {"accessModes": ["ReadWriteOnce"], "resources": {"requests": {"storage": "50Gi"}}}}]}})
        else:
            docs.append({"apiVersion": "apps/v1", "kind": "Deployment", "metadata": meta, "spec": {
                "replicas": s["replicas"], "revisionHistoryLimit": 5, "selector": {"matchLabels": {"app": name}},
                "strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxUnavailable": 0 if s["effect"] else 1, "maxSurge": 1}},
                "template": _pod(name, s)}})
        docs.append({"apiVersion": "v1", "kind": "Service", "metadata": {"name": name, "namespace": NS},
                     "spec": {"selector": {"app": name}, "ports": [{"name": "svc", "port": s["port"], "targetPort": s["port"]}]}})
        docs.append({"apiVersion": "policy/v1", "kind": "PodDisruptionBudget", "metadata": {"name": name, "namespace": NS},
                     "spec": {"maxUnavailable": 1, "selector": {"matchLabels": {"app": name}}}})
        if "hpa" in s:
            docs.append({"apiVersion": "autoscaling/v2", "kind": "HorizontalPodAutoscaler", "metadata": {"name": name, "namespace": NS},
                         "spec": {"scaleTargetRef": {"apiVersion": "apps/v1", "kind": "Deployment", "name": name},
                                  "minReplicas": s["hpa"][0], "maxReplicas": s["hpa"][1],
                                  "metrics": [{"type": "Resource", "resource": {"name": "cpu", "target": {"type": "Utilization", "averageUtilization": 65}}}]}})
        callers = [c for c, cs in catalog.items() if name in cs["calls"]]
        if callers:
            docs.append({"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": {"name": f"{name}-ingress", "namespace": NS},
                         "spec": {"podSelector": {"matchLabels": {"app": name}}, "policyTypes": ["Ingress"],
                                  "ingress": [{"from": [{"podSelector": {"matchLabels": {"app": c}}} for c in sorted(callers)],
                                               "ports": [{"port": s["port"], "protocol": "TCP"}]}]}})
        egress = [{"to": [{"podSelector": {"matchLabels": {"app": t}}}], "ports": [{"port": catalog[t]["port"], "protocol": "TCP"}]} for t in s["calls"]]
        if s.get("external"): egress.append({"to": [{"ipBlock": {"cidr": PROVIDER_CIDR}}], "ports": [{"port": 443, "protocol": "TCP"}]})
        docs.append({"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": {"name": f"{name}-egress", "namespace": NS},
                     "spec": {"podSelector": {"matchLabels": {"app": name}}, "policyTypes": ["Egress"], "egress": egress + [dns]}})
    return docs

def reachability(docs):
    """Pod-to-pod edges allowed by the policies: an edge needs an egress rule at the source AND an ingress rule
    at the destination (Kubernetes NetworkPolicy semantics once default deny selects every pod)."""
    pols = [d for d in docs if d["kind"] == "NetworkPolicy"]
    apps = [d["metadata"]["name"] for d in docs if d["kind"] in ("Deployment", "StatefulSet")]
    def selects(p, app): return p["spec"]["podSelector"].get("matchLabels", {}).get("app") == app
    def peer_apps(rules, key):
        return {pe["podSelector"]["matchLabels"]["app"] for r in rules for pe in r.get(key, []) if "podSelector" in pe}
    edges = set()
    for a in apps:
        out = set().union(*[peer_apps(p["spec"].get("egress", []), "to") for p in pols if selects(p, a) and "Egress" in p["spec"]["policyTypes"]])
        for b in out:
            inn = set().union(*[peer_apps(p["spec"].get("ingress", []), "from") for p in pols if selects(p, b) and "Ingress" in p["spec"]["policyTypes"]])
            if a in inn: edges.add((a, b))
    return edges

def declared(catalog=CATALOG): return {(a, b) for a, s in catalog.items() for b in s["calls"]}

def rollout_order(catalog=CATALOG):
    return topo_order({a: set(s["calls"]) for a, s in catalog.items()})

def drain_capacity(docs):
    """Minimum share of replicas serving while one node is drained, given PDB maxUnavailable=1 and minimum replicas."""
    out = {}
    hpa = {d["spec"]["scaleTargetRef"]["name"]: d["spec"]["minReplicas"] for d in docs if d["kind"] == "HorizontalPodAutoscaler"}
    for d in docs:
        if d["kind"] in ("Deployment", "StatefulSet"):
            r = hpa.get(d["metadata"]["name"], d["spec"]["replicas"]); out[d["metadata"]["name"]] = round((r - 1) / r, 3)
    return out

def mutants(docs):
    res = {}
    m = copy.deepcopy(docs)
    d = next(x for x in m if x["kind"] == "Deployment" and x["metadata"]["name"] == "tool-gateway")
    d["spec"]["template"]["spec"]["containers"][0]["image"] = "registry.example.internal/capstone/tool-gateway:latest"
    res["unpinned_image"] = any(r == "R1" for r, _, _ in check(m))
    m = copy.deepcopy(docs); d = next(x for x in m if x["kind"] == "Deployment" and x["metadata"]["name"] == "approval-service")
    d["spec"]["template"]["spec"]["containers"][0].pop("readinessProbe")
    res["missing_readiness_probe"] = any(r == "R4" for r, _, _ in check(m))
    m = [x for x in copy.deepcopy(docs) if x["metadata"]["name"] != "default-deny"]
    res["missing_default_deny"] = any(r == "R9" for r, _, _ in check(m))
    m = copy.deepcopy(docs); e = next(x for x in m if x["metadata"]["name"] == "planner-agent-egress")
    e["spec"]["egress"].insert(0, {"to": [{"podSelector": {"matchLabels": {"app": "workflow-store"}}}], "ports": [{"port": 5432, "protocol": "TCP"}]})
    i = next(x for x in m if x["metadata"]["name"] == "workflow-store-ingress")
    i["spec"]["ingress"][0]["from"].append({"podSelector": {"matchLabels": {"app": "planner-agent"}}})
    res["extra_edge_planner_to_store"] = reachability(m) != declared()
    return res

def write(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("# Generated by capstone/k8sgen.py from CATALOG. Teaching manifests for a hypothetical platform.\n")
        yaml.safe_dump_all(manifests(), f, sort_keys=False)
    return path

def report():
    docs = manifests()
    for d in docs: d.setdefault("_file", "capstone.yaml")
    return {"documents": len(docs), "kinds": dict(sorted({k: sum(d["kind"] == k for d in docs) for k in {d["kind"] for d in docs}}.items())),
            "admission_findings": len(check(docs)), "reachability_equals_call_graph": reachability(docs) == declared(),
            "edges": len(declared()), "rollout_order": rollout_order(), "drain_capacity": drain_capacity(docs), "mutants_caught": mutants(docs)}
