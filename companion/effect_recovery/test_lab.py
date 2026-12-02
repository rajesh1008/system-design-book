"""Pytest and unittest entry for the 24 effect-recovery scenarios."""

import unittest

from effect_recovery.scenarios import SCENARIOS


def _make(fn):
    def test(self):
        result = fn()
        self.assertTrue(result["passed"], result)
    test.__name__ = f"test_{fn.__name__}"
    return test


attrs = {f"test_{fn.__name__}": _make(fn) for fn in SCENARIOS}
EffectRecovery = type("EffectRecovery", (unittest.TestCase,), attrs)


if __name__ == "__main__":
    unittest.main()
