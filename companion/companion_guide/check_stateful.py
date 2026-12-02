"""Four named regressions and one Hypothesis state machine.

Recorded edition instrumentation (Hypothesis 6.170.27): 156 machines and
8,358 rule steps. This process records its own counts and does not copy those
numbers into the result.
"""

from __future__ import annotations

import json
import platform
import sys
import unittest
from pathlib import Path

from hypothesis import settings
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from companion_guide.model import Model

COUNTER = {"machines": 0, "steps": 0}


class RefundMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        COUNTER["machines"] += 1
        self.model = Model()

    def _step(self, name):
        COUNTER["steps"] += 1
        getattr(self.model, name)()

    @rule()
    def approve(self):
        self._step("approve")

    @rule()
    def expire(self):
        self._step("expire")

    @rule()
    def cancel(self):
        self._step("cancel")

    @rule()
    def dispatch(self):
        self._step("dispatch")

    @rule()
    def accept(self):
        self._step("accept")

    @rule()
    def apply(self):
        self._step("apply")

    @rule()
    def lookup(self):
        self._step("lookup")

    @rule()
    def restart(self):
        self._step("restart")

    @invariant()
    def conserved(self):
        assert self.model.ok()


RefundMachine.TestCase.settings = settings(max_examples=150, stateful_step_count=60, derandomize=True, database=None)


class Regressions(unittest.TestCase):
    def test_cancel_after_accept_keeps_the_effect_and_blocks_a_new_dispatch(self):
        model = Model()
        model.approve()
        self.assertTrue(model.dispatch())
        model.accept()
        model.cancel()
        model.apply()
        self.assertTrue(model.applied)
        self.assertFalse(model.dispatch())

    def test_negative_lookup_does_not_release_or_retarget(self):
        model = Model()
        model.approve()
        model.dispatch()
        self.assertEqual(model.lookup(), "not_found")
        self.assertEqual(model.reservation, 1)
        self.assertEqual(model.key, "refund-1")
        self.assertFalse(model.dispatch())

    def test_at_most_one_supplier_effect(self):
        model = Model()
        model.approve()
        model.dispatch()
        model.accept()
        model.apply()
        model.apply()
        self.assertTrue(model.applied)
        self.assertTrue(model.ok())

    def test_expired_grant_blocks_dispatch(self):
        model = Model()
        model.approve()
        model.expire()
        self.assertFalse(model.dispatch())


def main() -> int:
    COUNTER["machines"] = 0
    COUNTER["steps"] = 0
    suite = unittest.TestSuite()
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(Regressions))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(RefundMachine.TestCase))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    receipt = {
        "passed": result.testsRun - len(result.failures) - len(result.errors),
        "tests": result.testsRun,
        "machines": COUNTER["machines"],
        "rule_steps": COUNTER["steps"],
        "book_machines": 156,
        "book_rule_steps": 8358,
        "hypothesis": __import__("hypothesis").__version__,
        "python": platform.python_version(),
    }
    path = Path(__file__).resolve().parent / "stateful_receipt.json"
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
