import unittest
from fractions import Fraction
from .anomalies import lost_update, write_skew, materialised_conflict
from .quorum import p_stale, p_stale_enumerated
from .fencing import paused_worker_scenario, LedgerWithoutFencing, FencedLedger
from .clocks import Lamport, vc_relation, approval_vs_revocation
from .dag import topo_order, critical_path, CycleError, REBOOK, REBOOK_DUR

class Isolation(unittest.TestCase):
    def test_lost_update_under_read_committed(self):
        self.assertEqual(lost_update("read_committed"), (160, ["commit", "commit"]))
    def test_snapshot_prevents_lost_update(self):
        self.assertEqual(lost_update("snapshot"), (140, ["commit", "abort"]))
    def test_write_skew_breaks_cap_under_snapshot(self):
        total, out = write_skew("snapshot")
        self.assertEqual((total, out), (600, ["commit", "commit"]))
    def test_serializable_prevents_write_skew(self):
        self.assertEqual(write_skew("serializable"), (300, ["commit", "abort"]))
    def test_materialised_conflict_fixes_snapshot(self):
        self.assertEqual(materialised_conflict("snapshot"), (300, 300, ["commit", "abort"]))
    def test_materialised_counter_lies_under_read_committed(self):
        # The budget row says 300 while 600 has been approved: a lost update on the counter.
        self.assertEqual(materialised_conflict("read_committed"), (300, 600, ["commit", "commit"]))
    def test_read_committed_still_breaks_cap(self):
        self.assertEqual(write_skew("read_committed")[0], 600)

class Quorum(unittest.TestCase):
    def test_formula_matches_enumeration(self):
        for n in range(1, 6):
            for w in range(1, n + 1):
                for r in range(1, n + 1):
                    self.assertEqual(p_stale(n, w, r), p_stale_enumerated(n, w, r))
    def test_known_values(self):
        self.assertEqual(p_stale(3, 1, 1), Fraction(2, 3))
        self.assertEqual(p_stale(3, 2, 1), Fraction(1, 3))
        self.assertEqual(p_stale(3, 2, 2), 0)
        self.assertEqual(p_stale(5, 2, 2), Fraction(3, 10))

class Fencing(unittest.TestCase):
    def test_unfenced_double_effect(self):
        *_, writes = paused_worker_scenario(LedgerWithoutFencing())
        self.assertEqual(len(writes), 2)
    def test_fenced_rejects_stale_holder(self):
        t1, t2, ok2, ok1, writes = paused_worker_scenario(FencedLedger())
        self.assertEqual((t1, t2, ok2, ok1, len(writes)), (1, 2, True, False, 1))

class Clocks(unittest.TestCase):
    def test_lamport_receive(self):
        a = Lamport(); a.tick(); a.tick(); b = Lamport(); self.assertEqual(b.recv(a.t), 3)
    def test_concurrent_grant_and_revoke(self):
        rel, view = approval_vs_revocation()
        self.assertEqual(rel, "concurrent"); self.assertEqual(view, {"P": 1, "Q": 1})
    def test_ordered(self):
        self.assertEqual(vc_relation({"P": 1}, {"P": 1, "Q": 1}), "before")

class Dag(unittest.TestCase):
    def test_order_respects_dependencies(self):
        order = topo_order(REBOOK); pos = {n: i for i, n in enumerate(order)}
        for n, ps in REBOOK.items():
            for p in ps: self.assertLess(pos[p], pos[n])
    def test_cycle(self):
        with self.assertRaises(CycleError): topo_order({"a": {"b"}, "b": {"a"}})
    def test_critical_path(self):
        path, total = critical_path(REBOOK, REBOOK_DUR)
        self.assertEqual(path, ["load_case", "search_flights", "hold_seat", "approval", "ticket", "refund_difference", "verify_effects"])
        self.assertEqual(total, 321)

if __name__ == "__main__":
    unittest.main()
