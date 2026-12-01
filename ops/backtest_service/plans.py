"""List approved engineering submissions available to the research client."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("--lane")
    parser.add_argument("--item", help="Original historical item ID, or the native trial ID")
    parser.add_argument("--cohort")
    args = parser.parse_args()
    release = args.release.resolve(strict=True)
    settings = json.loads((release / "installation.json").read_bytes())
    plan_dir = release / "plans"
    plans = [json.loads(path.read_bytes()) for path in sorted(plan_dir.glob("*.json"))]
    study_files = sorted((plan_dir / "prepared-dividend").glob("*.json"))
    if study_files:
        from quant_research_backtest_service.protocol import read_dividend_study
        for path in study_files:
            plans.extend(read_dividend_study(path)["plans"])
    rows = []
    for plan in plans:
        if plan["build_sha256"] != settings["build_sha256"] or "research" not in plan["principals"]:
            continue
        item = plan["trial_id"]
        if plan["runner"] == "historical":
            item = item.rsplit(":", 1)[-1]
        elif plan["runner"] == "dividend_core_satellite":
            item = plan["execution"]["candidate"]
        elif plan["runner"] in ("aer_reconstruction", "t43_reconstruction", "fire53_reconstruction",
                                 "fire_reserve_reconstruction", "trend_recent_reconstruction"):
            item = plan["execution"]["item"]
        cohorts = sorted({account["cohort"] for account in plan["accounts"]})
        if ((args.lane and plan["lane"] != args.lane) or (args.item and args.item != item)
                or (args.cohort and args.cohort not in cohorts)):
            continue
        rows.append({**{key: plan[key] for key in ("trial_id", "definition_sha256", "lane", "runner")},
                     "item": item, "cohorts": cohorts, "accounts": len(plan["accounts"])})
    print(json.dumps(sorted(rows, key=lambda p: (p["lane"], p["item"], p["cohorts"], p["trial_id"]))))


if __name__ == "__main__":
    main()
