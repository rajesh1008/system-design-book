import unittest
from . import coding, research, voice, browser, crm

class Coding(unittest.TestCase):
    def test_more_attempts_more_accepted_and_more_escapes(self):
        r = coding.repair_loop(tasks=4000, attempts=(1, 5))
        self.assertGreater(r["5 attempts"]["accepted_share"], r["1 attempts"]["accepted_share"])
        self.assertGreater(r["5 attempts"]["wrong_after_review_per_1000_tasks"], r["1 attempts"]["wrong_after_review_per_1000_tasks"])

class Research(unittest.TestCase):
    def test_diminishing_returns_and_checker(self):
        c = research.coverage(questions=300)
        self.assertLess(c["40 searches"]["key_fact_coverage"] - c["20 searches"]["key_fact_coverage"], c["10 searches"]["key_fact_coverage"] - c["5 searches"]["key_fact_coverage"])
        k = research.citations(reports=200); self.assertLess(k["after_checker"], k["unsupported_or_misattributed_before"])

class Voice(unittest.TestCase):
    def test_streaming_faster_and_threshold_tradeoff(self):
        l = voice.latency(n=3000); self.assertLess(l["streaming"]["p95_ms"], l["cascaded"]["p95_ms"])
        e = voice.endpointing(turns=3000); self.assertLess(e["silence 800 ms"]["turns_cut_in"], e["silence 300 ms"]["turns_cut_in"])
        self.assertLess(e["silence 300 ms + semantic check"]["turns_cut_in"], e["silence 300 ms"]["turns_cut_in"])

class Browser(unittest.TestCase):
    def test_verification_and_binding(self):
        t = browser.tasks(n=1000); self.assertGreater(t["30 steps"]["success_verified"], t["30 steps"]["success_unverified"])
        i = browser.injection(); self.assertLess(i["harmful_or_offtask_actions"]["bound"], i["harmful_or_offtask_actions"]["naive"])

class CRM(unittest.TestCase):
    def test_threshold_and_policy(self):
        t = crm.threshold(n=5000)
        self.assertLess(t["threshold 0.85"]["wrong_resolution_share_of_contained"], t["threshold 0.5"]["wrong_resolution_share_of_contained"])
        c = crm.commitments(); self.assertEqual(c["leakage_usd_with_check"], 0); self.assertGreater(c["leakage_usd_without_check"], 0)

if __name__ == "__main__":
    unittest.main()
