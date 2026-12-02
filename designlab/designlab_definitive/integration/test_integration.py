import unittest
from decimal import Decimal
from . import contracts, outbox, cdc, adapters, identity, process_mining as pm, registry, migration, itsm, experiment

class T(unittest.TestCase):
    def test_schema_modes(self):
        r = experiment.schema_evolution()
        self.assertTrue(r["v2 add optional channel with default"]["FULL"])
        self.assertFalse(r["v2 add required reason, no default"]["BACKWARD"])
        self.assertEqual(r["v2 widen amount int->long"], {"BACKWARD": True, "FORWARD": False, "FULL": False})
    def test_transitive(self):
        v1 = {"a": {"type": "int", "required": True}}
        v2 = {"a": {"type": "int", "required": True}, "b": {"type": "int", "required": False}}
        v3 = {"b": {"type": "int", "required": True, "default": 0}}
        self.assertEqual(contracts.check("FORWARD", v3, [v1, v2]), contracts.check("FORWARD", v3, [v2]))
        self.assertTrue(contracts.check("FORWARD_TRANSITIVE", v3, [v1, v2]))
    def test_cloudevents(self):
        self.assertEqual(contracts.cloudevent_problems({"id": "1", "source": "/refunds", "specversion": "1.0", "type": "com.lakeshore.refund.issued"}), [])
        self.assertIn("missing source", contracts.cloudevent_problems({"id": "1", "specversion": "1.0", "type": "x"}))
    def test_unit_change_caught_by_contract_not_schema(self):
        r = experiment.unit_change()
        self.assertEqual(r["schema_check_on_cents_batch"], []); self.assertEqual(r["good_findings"], 0)
        self.assertGreater(r["cents_rule_findings"], 0); self.assertTrue(r["cents_distribution_findings"])
    def test_outbox_invariants(self):
        o = outbox.score("outbox", dedupe=True, consumer_crash_p=0.05)
        self.assertEqual((o["lost"], o["phantom"], o["applied_twice_or_more"]), (0, 0, 0))
        self.assertGreater(outbox.score("dual_write_commit_first")["lost"], 0)
        self.assertGreater(outbox.score("dual_write_publish_first")["phantom"], 0)
    def test_cdc(self):
        r = cdc.compare(10.0)
        self.assertEqual(r["log_unique"], r["changes"]); self.assertEqual(r["poll_deletes_seen"], 0)
        self.assertLess(r["poll_observed"], r["changes"])
    def test_comp3(self):
        for v in ("0.00", "412.50", "-17.05", "9999999.99"):
            self.assertEqual(adapters.unpack_comp3(adapters.pack_comp3(Decimal(v), 9, 2), 2), Decimal(v))
        self.assertEqual(adapters.pack_comp3(Decimal("412.50"), 9, 2).hex(), "000041250c")
        with self.assertRaises(OverflowError): adapters.pack_comp3(Decimal("10000000.00"), 9, 2)
    def test_adapters(self):
        r = adapters.RefundRequest("RF1", "ABC123", Decimal("10.00"), "USD", "SKD")
        self.assertTrue(adapters.journal_balanced(adapters.ErpJournalAdapter().post(r)))
        self.assertEqual(adapters.parse_mainframe(adapters.MainframeAdapter().post(r))["BKG-REF"], "ABC123")
        with self.assertRaises(adapters.UnknownStatus): adapters.PssStatusACL().translate("ZZ")
    def test_identity(self):
        self.assertEqual(identity.exhaustive(identity.exchange_safe)["violating"], 0)
        self.assertGreater(identity.exhaustive(identity.exchange_naive)["violating"], 0)
        u = {"sub": "u", "scope": frozenset(identity.SCOPES), "exp": 2000, "act_chain": ("a", "b")}
        with self.assertRaises(PermissionError):
            identity.exchange_safe(u, {"client_id": "c", "allowed": frozenset(identity.SCOPES)}, identity.SCOPES, {"name": "x", "accepts": frozenset(identity.SCOPES)}, 1000)
    def test_mining(self):
        log = pm.generate()
        self.assertGreater(pm.fitness(log), 0.9); self.assertLess(pm.fitness(log), 1.0)
        self.assertNotIn("close", [r[0] for r in pm.automation_candidates(log)])
    def test_registry(self):
        r = experiment.registry_demo()
        self.assertEqual(r["ok"], []); self.assertTrue(all(r[k] for k in r if k != "ok"))
    def test_migration(self):
        lo, hi = migration.wilson(95, 100); self.assertTrue(0.88 < lo < 0.95 < hi < 0.99)
        self.assertTrue(migration.promote(migration.shadow()))
    def test_itsm(self):
        r = experiment.itsm_demo()
        self.assertTrue(r["restart one pod"].startswith("execute")); self.assertTrue(r["restart one pod in freeze"].startswith("queue"))

if __name__ == "__main__":
    unittest.main()
