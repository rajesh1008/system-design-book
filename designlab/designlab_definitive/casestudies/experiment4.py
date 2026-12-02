"""Numbers for case study 14 (a safely self-improving harness), Chapter 30 sections 30.13 to 30.17."""
import json
from . import selfimprove

def estimates(a=selfimprove.ASSUME, usd_per_task_run=0.05):
    runs = a["candidates_per_round"] * a["dev_n"] + 2 * a["holdout_n"]
    return {"task_runs_per_round": runs, "usd_per_round": round(runs * usd_per_task_run, 2),
            "usd_per_300_rounds": round(runs * usd_per_task_run * a["rounds"], 2), "usd_per_task_run_assumed": usd_per_task_run}

def main():
    print(json.dumps({"cs14_estimates": estimates(), "cs14_policies": selfimprove.compare()}, indent=1))

if __name__ == "__main__":
    main()
