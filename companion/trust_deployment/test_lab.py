import unittest

from trust_deployment.harness import run_scenarios


class Boundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {item["name"]: item for item in run_scenarios()}


def _add(name):
    def test(self):
        self.assertTrue(self.results[name]["passed"], self.results[name])
    test.__name__ = f"test_{name}"
    return test


for _name in []:
    pass


def _bind():
    # The class is completed after setUpClass's names are known at runtime.
    # Bind from a dry list kept in harness by importing the recorded names
    # once the suite starts. Individual methods are added below from a
    # static list so collection does not start the cluster.
    names = [
        "admit_reserves_one_unit",
        "approve_exact_digest_within_limit",
        "supplier_accepts_ticket",
        "cancel_after_handoff_is_pending",
        "worked_example_compensation_review",
        "wrong_role_refused",
        "wrong_audience_refused",
        "expired_approval_creates_no_new_effect",
        "changed_body_refused",
        "out_of_policy_amount",
        "altered_approval_digest",
        "missing_ticket_refused",
        "expired_ticket_refused",
        "altered_key_refused",
        "duplicate_admission_keeps_original",
        "duplicate_apply_keeps_receipt",
        "negative_lookup_holds",
        "late_commit_keeps_original_identity",
        "restart_refuses_old_epoch_and_reconciles_receipt",
    ]
    for name in names:
        setattr(Boundary, f"test_{name}", _add(name))


_bind()

if __name__ == "__main__":
    unittest.main()
