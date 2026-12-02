"""Step 18, live: apply the generated capstone manifests to a REAL Kubernetes control plane and test them.

What is real and what is not:
  REAL      kube-apiserver, etcd, kube-controller-manager and kube-scheduler (v1.31.4 release binaries):
            schema validation, defaulting, Pod Security admission, RBAC, the Deployment/ReplicaSet/StatefulSet
            controllers, PodDisruptionBudgets on the Eviction API, and scheduling with topology spread.
  SIMULATED Nodes and pod lifecycle are provided by KWOK (Kubernetes WithOut Kubelet): nodes are API objects
            whose status KWOK keeps Ready, and pods become Running without containers being started.
  ABSENT    No container runtime, no CNI (NetworkPolicy objects are accepted but NOT enforced), no
            metrics server (the HPAs cannot scale), no cloud load balancer.
Run tools-k8s/up.sh first (or point KUBECONFIG at any cluster you are allowed to change), then:
    python3 -m capstone.k8slive
Every check returns a dict; the experiment prints them as JSON.
"""
import json, os, subprocess, time, copy, yaml
from . import k8sgen

KUBECTL = os.environ.get("KUBECTL", "kubectl")
NS = k8sgen.NS

def k(*args, input=None, check=True):
    r = subprocess.run([KUBECTL, *args], input=input, capture_output=True, text=True)
    if check and r.returncode: raise RuntimeError(r.stderr.strip())
    return r

def kj(*args): return json.loads(k(*args, "-o", "json").stdout)

def docs_yaml(docs): return yaml.safe_dump_all(docs, sort_keys=False)

def pods(app=None):
    sel = ["-l", f"app={app}"] if app else []
    return kj("-n", NS, "get", "pods", *sel)["items"]

def ready(p):
    return p["status"].get("phase") == "Running" and p["metadata"].get("deletionTimestamp") is None and any(
        c["type"] == "Ready" and c["status"] == "True" for c in p["status"].get("conditions", []))

def wait_ready(expected, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        ps = pods(); n = sum(ready(p) for p in ps)
        if n >= expected: return round(time.time() - t0, 1)
        time.sleep(1)
    raise TimeoutError(f"only {n} of {expected} pods ready")

def apply_all():
    docs = k8sgen.manifests()
    ns, rest = docs[:1], docs[1:]
    k("apply", "--server-side", "-f", "-", input=docs_yaml(ns))           # namespace first, so dry-run can resolve it
    dry = k("apply", "--dry-run=server", "--server-side", "-f", "-", input=docs_yaml(rest), check=False)
    accepted = sum(1 for line in dry.stdout.splitlines() if "serverside-applied" in line)
    k("apply", "--server-side", "-f", "-", input=docs_yaml(rest))
    expected = sum(d["spec"]["replicas"] for d in docs if d["kind"] in ("Deployment", "StatefulSet"))
    secs = wait_ready(expected)
    return {"documents": len(docs), "server_dry_run_accepted": accepted + 1, "dry_run_errors": dry.stderr.strip()[:300],
            "pods_expected": expected, "pods_ready": sum(ready(p) for p in pods()), "seconds_to_all_ready": secs}

def spread():
    nodes = {n["metadata"]["name"]: n["metadata"]["labels"].get("topology.kubernetes.io/zone") for n in kj("get", "nodes")["items"]}
    out = {}
    for app in k8sgen.CATALOG:
        zones = {}
        for p in pods(app):
            z = nodes.get(p["spec"].get("nodeName")); zones[z] = zones.get(z, 0) + 1
        counts = [zones.get(z, 0) for z in sorted(set(nodes.values()))]
        out[app] = {"per_zone": counts, "max_skew": max(counts) - min(counts)}
    return out

def pod_security_mutants():
    """Pods that the namespace's 'restricted' Pod Security level must refuse. Each is sent to the real server."""
    base = {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "mutant", "namespace": NS},
            "spec": copy.deepcopy(k8sgen._pod("task-worker", k8sgen.CATALOG["task-worker"])["spec"])}
    base["spec"].pop("topologySpreadConstraints"); base["spec"].pop("priorityClassName", None)
    cases = {}
    m = copy.deepcopy(base); m["spec"]["containers"][0]["securityContext"]["privileged"] = True
    m["spec"]["containers"][0]["securityContext"]["allowPrivilegeEscalation"] = True; cases["privileged"] = m
    m = copy.deepcopy(base); m["spec"]["hostNetwork"] = True; cases["host_network"] = m
    m = copy.deepcopy(base); m["spec"]["securityContext"]["runAsNonRoot"] = False; m["spec"]["securityContext"]["runAsUser"] = 0; cases["run_as_root"] = m
    m = copy.deepcopy(base); m["spec"]["containers"][0]["securityContext"]["capabilities"] = {"add": ["NET_ADMIN"]}; cases["added_capability"] = m
    m = copy.deepcopy(base); m["spec"]["volumes"] = [{"name": "h", "hostPath": {"path": "/"}}]
    m["spec"]["containers"][0]["volumeMounts"] = [{"name": "h", "mountPath": "/host"}]; cases["host_path"] = m
    m = copy.deepcopy(base); m["metadata"]["name"] = "compliant"; cases["compliant_control"] = m
    out = {}
    for name, doc in cases.items():
        r = k("apply", "--dry-run=server", "-f", "-", input=docs_yaml([doc]), check=False)
        out[name] = "rejected" if r.returncode else "admitted"
    return out

def rbac():
    out = {}
    for sa in k8sgen.CATALOG:
        who = f"system:serviceaccount:{NS}:{sa}"
        out[sa] = {verb_res: k("auth", "can-i", *verb_res.split(), "-n", NS, "--as", who, check=False).stdout.strip()
                   for verb_res in ("get secrets", "create pods", "list pods", "delete deployments")}
    return out

def _evict(n):
    ev = {"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": n, "namespace": NS}}
    r = k("create", "--raw", f"/api/v1/namespaces/{NS}/pods/{n}/eviction", "-f", "-", input=json.dumps(ev), check=False)
    return "evicted" if r.returncode == 0 else ("refused: disruption budget" if "disruption budget" in r.stderr else "error: " + r.stderr[:80])

def pdb_eviction(app="planner-agent"):
    """Evict two pods of one app through the Eviction API (PDB maxUnavailable=1), in two situations:
    (a) replacements can start at once: the first replacement is Ready within a second, so the budget is
        restored and the second eviction is allowed; (b) as in a drain, every node is cordoned first, so the
        replacement stays Pending and the PDB must refuse the second eviction."""
    out = {}
    for case in ("replacement_can_start", "nodes_cordoned"):
        nodes = [n["metadata"]["name"] for n in kj("get", "nodes")["items"]]
        if case == "nodes_cordoned":
            for n in nodes: k("cordon", n)
        names = [p["metadata"]["name"] for p in pods(app) if ready(p)][:2]
        first = _evict(names[0]); time.sleep(3); second = _evict(names[1])
        allowed_after = kj("-n", NS, "get", "pdb", app)["status"].get("disruptionsAllowed")
        if case == "nodes_cordoned":
            for n in nodes: k("uncordon", n)
        wait_ready(sum(s["replicas"] for s in k8sgen.CATALOG.values()))
        out[case] = {"first": first, "second": second, "pdb_disruptions_allowed_after": allowed_after}
    return out

def rolling_update(app="task-worker"):
    """Change the image digest of an effect-path Deployment (maxUnavailable 0) and watch ready replicas."""
    want = k8sgen.CATALOG[app]["replicas"]
    new = f"registry.example.internal/capstone/{app}@sha256:" + "fedcba9876543210" * 4
    k("-n", NS, "set", "image", f"deployment/{app}", f"{app}={new}")
    t0 = time.time(); min_ready = want; samples = 0
    while time.time() - t0 < 120:
        ps = pods(app); r = sum(ready(p) for p in ps); min_ready = min(min_ready, r); samples += 1
        d = kj("-n", NS, "get", "deployment", app)
        st = d["status"]
        if st.get("updatedReplicas") == want and st.get("readyReplicas") == want and st.get("replicas") == want and r == want: break
        time.sleep(0.2)
    return {"app": app, "replicas": want, "min_ready_during_rollout": min_ready, "samples": samples,
            "rollout_seconds": round(time.time() - t0, 1), "image_now": new.split("@")[1][:19] + "..."}

def node_loss(timeout=420):
    """Delete one node that hosts a workflow-store pod (stands in for losing a machine) and time recovery per app.
    Deployments replace lost pods as soon as the pod garbage collector removes them; a StatefulSet must wait
    until the old pod object is gone, because the replacement reuses its name (at-most-one identity)."""
    victim = next(p["spec"]["nodeName"] for p in pods("workflow-store"))
    lost = sorted({p["metadata"]["labels"]["app"] for p in pods() if p["spec"].get("nodeName") == victim})
    want = {a: s["replicas"] for a, s in k8sgen.CATALOG.items()}
    t0 = time.time(); k("delete", "node", victim, "--wait=false"); back = {}
    while time.time() - t0 < timeout and len(back) < len(lost):
        ps = pods()
        for a in lost:
            if a not in back and sum(ready(p) and p["spec"].get("nodeName") != victim for p in ps if p["metadata"]["labels"]["app"] == a) >= want[a]:
                back[a] = round(time.time() - t0, 1)
        time.sleep(1)
    return {"node": victim, "apps_hit": lost, "seconds_to_full_replicas_by_app": back,
            "not_recovered_within_timeout": [a for a in lost if a not in back],
            "note": "after node deletion the pod garbage collector removes its pods; a real unreachable node first waits for the not-ready toleration (300 s by default)"}

def network_policy_status():
    pols = kj("-n", NS, "get", "networkpolicies")["items"]
    return {"stored": len(pols), "enforced": False, "why": "no CNI plugin in this control plane; reachability is checked statically by k8sgen.reachability"}

def hpa_status():
    h = kj("-n", NS, "get", "hpa")["items"]
    conds = {x["metadata"]["name"]: [c["reason"] for c in x.get("status", {}).get("conditions", []) if c["status"] == "False"] for x in h}
    return {"hpas": len(h), "failing_conditions": conds, "why": "no metrics server; the HPAs exist but cannot scale"}

def main():
    out = {"server": k("version", "-o", "json").stdout and json.loads(k("version", "-o", "json").stdout)["serverVersion"]["gitVersion"],
           "nodes": len(kj("get", "nodes")["items"])}
    out["apply"] = apply_all(); out["spread"] = spread(); out["pod_security"] = pod_security_mutants(); out["rbac"] = rbac()
    out["pdb_eviction"] = pdb_eviction(); out["rolling_update"] = rolling_update(); out["node_loss"] = node_loss()
    out["network_policy"] = network_policy_status(); out["hpa"] = hpa_status()
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    main()
