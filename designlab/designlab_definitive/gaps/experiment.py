"""Numbers for the gap sections: Chapter 14 (knowledge), 15 (context), 17 (migration), 21/22/20/27 (security),
7 (ops), 26 (edge) and 20 (integration). Usage: python3 -m gaps.experiment [module]"""
import json, sys
from . import knowledge, context, migration, security, ops, edge, integration
MODS = {"knowledge": knowledge, "context": context, "migration": migration, "security": security, "ops": ops, "edge": edge, "integration": integration}

def main():
    pick = sys.argv[1:] or list(MODS)
    print(json.dumps({m: MODS[m].experiment() for m in pick}, indent=1))

if __name__ == "__main__":
    main()
