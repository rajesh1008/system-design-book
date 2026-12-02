import os, unittest, random
from . import plan_loop, distributed, approvals, k8sgen, failover, improve

class Step05(unittest.TestCase):
    def test_validation_blocks_unsafe_and_replanning_completes(self):
        r = plan_loop.compare(n=1500)
        self.assertGreater(r["execute"]["unsafe_executed"], 0.1)
        self.assertEqual(r["escalate"]["unsafe_executed"], 0); self.assertEqual(r["replan"]["unsafe_executed"], 0)
        self.assertGreater(r["replan"]["completed"], r["escalate"]["completed"] + 0.3)

class Step07(unittest.TestCase):
    def test_idempotency_and_fencing(self):
        a, b, c = (distributed.simulate(n_tasks=1000, mode=m) for m in ("none", "idempotent", "fenced"))
        self.assertGreater(a["duplicate_effects"], 0); self.assertEqual(b["duplicate_effects"], 0)
        self.assertGreater(b["stale_writes_accepted"], 0); self.assertEqual(c["stale_writes_accepted"], 0)
        self.assertEqual(c["completed"], 1000)
    def test_hedging_cuts_tail(self):
        h = distributed.hedging(n=5000); self.assertLess(h["hedged_p999_s"], h["p999_s"]); self.assertLess(h["extra_work_share"], 0.05)

class Step14(unittest.TestCase):
    def test_rules_and_audit(self):
        r = approvals.invariants(n=2000)
        self.assertEqual(r["rule_violations"], 0); self.assertTrue(r["audit_chain_ok"]); self.assertTrue(r["tampered_chain_detected"])
    def test_self_approval_and_four_eyes(self):
        p = {"case_id": "C1", "requester": "ana", "action": "refund", "amount_gbp": 4000, "policy_rule": "R", "evidence": ["x"], "plan_hash": "h"}
        self.assertEqual(approvals.decide(p, [("ana", "approve")])[0], "rejected")
        self.assertEqual(approvals.decide(p, [("ben", "approve")])[0], "pending")
        self.assertEqual(approvals.decide(p, [("ben", "approve"), ("chen", "approve")])[0], "approved")
        self.assertIn("approve", approvals.card_html(p))

class Step18(unittest.TestCase):
    def test_manifests(self):
        r = k8sgen.report()
        self.assertEqual(r["admission_findings"], 0); self.assertTrue(r["reachability_equals_call_graph"])
        self.assertTrue(all(r["mutants_caught"].values()))
        self.assertEqual(r["rollout_order"][-1], "task-worker")

class Step19(unittest.TestCase):
    def test_failover(self):
        r = failover.run(trials=60)
        self.assertGreater(r["async,idem=on,fence=on"]["mean_rpo_steps"], 0); self.assertEqual(r["sync,idem=on,fence=on"]["max_rpo_steps"], 0)
        self.assertGreater(r["sync,idem=off,fence=off"]["mean_duplicate_refunds"], 0)
        self.assertEqual(r["sync,idem=on,fence=off"]["mean_duplicate_refunds"], 0)
        self.assertEqual(r["async,idem=on,fence=on"]["mean_stale_primary_calls_accepted"], 0)

class Step20(unittest.TestCase):
    def test_gate_blocks_unsafe_candidate(self):
        r = improve.pipeline(dev_n=500, test_n=2000)
        self.assertFalse(r["gates"]["skip_validation"]["promote"]); self.assertTrue(r["gates"]["probe_inventory"]["promote"])
        self.assertEqual(r["canary"]["skip_validation (gate bypassed)"][0], "rollback")

if __name__ == "__main__":
    unittest.main()
