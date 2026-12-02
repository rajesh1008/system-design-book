import unittest

from supply_chain.gate import Gate, artifact_set, drill, manifest, sign, verify_sig


class Supply(unittest.TestCase):
    def test_seven_artifacts(self):
        self.assertEqual(len(artifact_set()), 7)

    def test_model_weights_are_four_numbers(self):
        weights = next(item for item in artifact_set() if item["kind"] == "model")
        self.assertEqual(weights["body"], [0.1, 0.2, 0.3, 0.4])

    def test_producer_signature_verifies(self):
        document = manifest()
        self.assertTrue(verify_sig(document, sign(document, "producer"), "producer"))

    def test_approver_signature_verifies(self):
        document = manifest()
        self.assertTrue(verify_sig(document, sign(document, "approver"), "approver"))

    def test_keys_are_reproducible(self):
        document = manifest()
        self.assertEqual(sign(document, "producer"), sign(document, "producer"))

    def test_producer_signature_is_not_an_approval(self):
        document = manifest()
        self.assertFalse(verify_sig(document, sign(document, "producer"), "approver"))

    def test_changed_bytes_break_the_old_approval(self):
        original = manifest()
        approval = sign(original, "approver")
        stolen = manifest("1.0.1")
        stolen_producer = sign(stolen, "producer")
        gate = Gate()
        self.assertEqual(gate.admit(stolen, stolen_producer, approval), "invalid_signature")

    def test_missing_approval(self):
        document = manifest()
        self.assertEqual(Gate().admit(document, sign(document, "producer"), ""), "independent_release_approval_required")

    def test_dependency_substitution(self):
        artifacts = artifact_set()
        for item in artifacts:
            if item["name"] == "fixture-core":
                item["version"] = "9.9.9"
        document = manifest(artifacts=artifacts)
        gate = Gate()
        self.assertEqual(
            gate.admit(document, sign(document, "producer"), sign(document, "approver")),
            "dependency_substitution",
        )

    def test_activate_original(self):
        document = manifest()
        gate = Gate()
        self.assertEqual(gate.admit(document, sign(document, "producer"), sign(document, "approver")), "admitted")
        self.assertEqual(gate.activate(document), "active")

    def test_revoke_then_use_is_inactive(self):
        document = manifest()
        gate = Gate()
        gate.admit(document, sign(document, "producer"), sign(document, "approver"))
        gate.activate(document)
        gate.use()
        gate.revoke_producer()
        self.assertEqual(gate.use(), "deployment_not_active")

    def test_redeploy_after_revoke(self):
        document = manifest()
        gate = Gate()
        gate.revoke_producer()
        self.assertEqual(gate.admit(document, sign(document, "producer"), sign(document, "approver")), "signing_key_revoked")

    def test_lower_version_rejected(self):
        report = drill()
        self.assertEqual(report["steps"][-2]["result"], "lower_version_rejected")

    def test_same_version_conflict(self):
        report = drill()
        self.assertEqual(report["steps"][-1]["result"], "same_version_conflict")

    def test_drill_records_revocation(self):
        names = [event["event"] for event in drill()["events"]]
        self.assertIn("revoke", names)

    def test_container_is_a_descriptor(self):
        container = next(item for item in artifact_set() if item["kind"] == "image-descriptor")
        self.assertNotIn("layers", container)

    def test_inventory_digest_changes_with_bytes(self):
        self.assertNotEqual(manifest("1.0.0")["digest"], manifest("1.0.1")["digest"])

    def test_public_seeds_are_labeled(self):
        from supply_chain.gate import SEEDS
        self.assertTrue(all(seed.startswith(b"supply-chain-fixture-") for seed in SEEDS.values()))


if __name__ == "__main__":
    unittest.main()
