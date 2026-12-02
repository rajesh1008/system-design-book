import unittest

from knowledge_lifecycle.lifecycle import run_cases


def _make(case_name):
    def test(self):
        found = next(case for case in run_cases() if case["name"] == case_name)
        self.assertTrue(found["passed"], found)
    test.__name__ = f"test_{case_name}"
    return test


_cases = run_cases()
Lifecycle = type(
    "Lifecycle",
    (unittest.TestCase,),
    {f"test_{case['name']}": _make(case["name"]) for case in _cases},
)

if __name__ == "__main__":
    unittest.main()
