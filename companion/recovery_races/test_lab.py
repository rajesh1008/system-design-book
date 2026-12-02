import unittest

from recovery_races.races import SCENARIOS


def _make(name, fn):
    def test(self):
        self.assertTrue(fn(), name)
    test.__name__ = f"test_{name}"
    return test


Recovery = type(
    "Recovery",
    (unittest.TestCase,),
    {f"test_{name}": _make(name, fn) for name, fn in SCENARIOS.items()},
)

if __name__ == "__main__":
    unittest.main()
