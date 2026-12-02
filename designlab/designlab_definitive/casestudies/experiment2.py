"""Numbers for case studies 2 (personal assistant) and 15 (one million users), Chapter 28 sections 28.3 to 28.8."""
import json
from . import assistant, scale

def main():
    out = {"cs02_estimates": assistant.estimates(), "cs02_deletion_residual_copies": assistant.deletion(),
           "cs02_context_budget": assistant.context_budget(),
           "cs15_estimates": scale.estimates(), "cs15_day": {p: scale.day(p) for p in ("fifo", "admission")},
           "cs15_lag_sensitivity": scale.lag_sensitivity()}
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    main()
