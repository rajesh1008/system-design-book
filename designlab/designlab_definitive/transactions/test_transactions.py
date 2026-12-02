import unittest
from . import twopc, eventsourcing as es

class T(unittest.TestCase):
    def test_2pc_atomic_with_recovery(self):
        r = twopc.enumerate_all(3)
        self.assertEqual(r["2pc_violations"], 0); self.assertGreater(r["naive_violations"], 0)
        self.assertGreater(r["2pc_no_recovery_stuck"], 0)
    def test_2pc_in_doubt(self):
        f, d = twopc.two_pc([True, True, True], 1)
        self.assertEqual(d, 3); self.assertEqual(set(f), {"aborted"})
        f, d = twopc.two_pc([True, True, True], 3)
        self.assertEqual(d, 2); self.assertEqual(set(f), {"committed"})
    def test_occ(self):
        s = es.Store(); s.append("a", [{"type": "Paid", "v": 2, "cents": 100}], 0)
        with self.assertRaises(es.ConcurrencyError): s.append("a", [], 0)
    def test_invariant(self):
        s = es.Store(); s.append("a", [{"type": "Paid", "v": 2, "cents": 100}], 0)
        self.assertEqual(es.refund(s, "a", 80), "accepted"); self.assertTrue(es.refund(s, "a", 30).startswith("rejected"))
    def test_upcast(self):
        self.assertEqual(es.upcast({"type": "Paid", "v": 1, "amount": 412.5})["cents"], 41250)
    def test_race(self):
        self.assertEqual(es.race(check="write_side")["over_refunded"], 0)
        self.assertGreater(es.race(check="read_model")["over_refunded"], 0)
    def test_snapshot(self):
        self.assertTrue(es.snapshot_check()["equal"])

if __name__ == "__main__":
    unittest.main()
