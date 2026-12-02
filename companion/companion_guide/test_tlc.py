import os
import shutil
import unittest
from pathlib import Path

JAR = os.environ.get("TLA2TOOLS", "")
COMPANION = Path(__file__).resolve().parents[1]


@unittest.skipUnless(JAR and os.path.isfile(JAR) and shutil.which("java"), "TLC not available")
class TLC(unittest.TestCase):
    def test_run_checks_invokes_the_jar(self):
        import subprocess
        import sys
        completed = subprocess.run(
            [sys.executable, "companion_guide/formal/run_checks.py", "--jar", JAR],
            cwd=COMPANION, capture_output=True, text=True, timeout=300,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)


if __name__ == "__main__":
    unittest.main()
