"""Numbers for case studies 1 (governed agent fabric), 11 (knowledge intelligence platform), 16 (multi-region
durable execution engine) and 17 (finance reconciliation), Chapter 29 sections 29.15 to 29.22."""
import json
from . import fabric, kip, durable, recon

def main():
    print(json.dumps({"cs01_fabric": fabric.experiment(), "cs11_knowledge": kip.experiment(),
                      "cs16_durable": durable.experiment(), "cs17_reconciliation": recon.experiment()}, indent=1))

if __name__ == "__main__":
    main()
