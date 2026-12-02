"""Capstone steps 6, 8, 9 and 17 (deterministic, standard library plus optional `cryptography`), printed as
JSON. The live steps run separately because they need the host's tools:
  python3 -m capstone.sandbox_live    step 12 (bubblewrap, Google Chrome)
  python3 -m capstone.regions_live    step 19 (three local processes; about 45 s)
  python3 -m capstone.k8slive         step 18 (a control plane from capstone/k8s/live/up.sh)
The budget race in step 17 uses real threads, so its spend varies by a few cents between runs."""
import json
from . import orchestrate, modelgw, registry, tenancy

def main():
    print(json.dumps({"step06_orchestration": orchestrate.report(), "step08_model_gateway": modelgw.report(),
                      "step09_registry": registry.report(), "step17_tenancy": tenancy.report()}, indent=1, default=str))

if __name__ == "__main__":
    main()
