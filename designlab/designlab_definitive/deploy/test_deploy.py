import glob, os, shutil, subprocess, unittest
from deploy import admission, canary, regions
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.environ.get("CH26_TOOLS", "/workspace/d3-tools/ch26")
KC, TF = os.path.join(TOOLS, "kubeconform"), os.path.join(TOOLS, "terraform")

class Admission(unittest.TestCase):
    def test_reference_manifests_clean(self):
        self.assertEqual(admission.check(admission.load(sorted(glob.glob(os.path.join(HERE, "k8s", "*.yaml"))))), [])
    def test_agent_generated_manifest_findings(self):
        f = admission.check(admission.load([os.path.join(HERE, "mutants", "agent-generated-worker.yaml")]))
        self.assertEqual(len(f), 10); self.assertEqual({r for r, _, _ in f}, {"R1", "R2", "R3", "R4", "R6", "R7", "R8", "R9"})

class Canary(unittest.TestCase):
    def test_fixed_n(self): self.assertEqual(canary.fixed_n(0.02, 0.03), 2016)
    def test_sprt_error_rates(self):
        out, mean, _, _, _ = canary.simulate(0.02); self.assertLess(out["rollback"] / 2000, 0.06); self.assertLess(mean, 2016)
        out, _, _, _, _ = canary.simulate(0.03); self.assertLess(out["promote"] / 2000, 0.11)

class Regions(unittest.TestCase):
    def test_arithmetic(self):
        self.assertAlmostEqual(regions.downtime_hours(0.9995), 4.383, places=3)
        self.assertAlmostEqual(regions.active_passive(0.9995, 0.99, 15, 4), 1 - 4 * (0.99 * 0.25 + 0.01 * 4.383 / 4) / 8766, places=9)

@unittest.skipUnless(os.path.exists(KC), "kubeconform not available")
class Schema(unittest.TestCase):
    def test_kubeconform(self):
        r = subprocess.run([KC, "-strict", "-summary", "-kubernetes-version", "1.33.0", *sorted(glob.glob(os.path.join(HERE, "k8s", "*.yaml")))], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("Valid: 16, Invalid: 0", r.stdout)
        r = subprocess.run([KC, "-strict", "-kubernetes-version", "1.33.0", os.path.join(HERE, "mutants", "gateway-schema-errors.yaml")], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)

@unittest.skipUnless(os.path.exists(TF) and os.path.isdir(os.path.join(HERE, "terraform", ".terraform")), "terraform not initialised")
class Terraform(unittest.TestCase):
    def test_validate_and_test(self):
        d = os.path.join(HERE, "terraform")
        self.assertEqual(subprocess.run([TF, "validate", "-no-color"], cwd=d, capture_output=True).returncode, 0)
        r = subprocess.run([TF, "test", "-no-color"], cwd=d, capture_output=True, text=True)
        self.assertIn("4 passed, 0 failed", r.stdout)

if __name__ == "__main__": unittest.main()
