"""FIRE61 source-only audit; no targets, accounts, or returns."""
from pathlib import Path
import hashlib
import json

import pandas as pd

from quant_research.adapters.storage import Snapshot, write_json

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-27d08e18221c48309bd0dd08c200825e"
SOURCE = Path("D:/bt_shared_data/quant_research/round5-fire-snapshots-v3/stocks")
OUT = ROOT / "artifacts/research-sessions" / RUN / "source-audit-v2.json"


def main():
    snapshot = Snapshot(SOURCE)
    raw = snapshot.table("dividend").copy()
    forms = snapshot.table("formation_features")[["formation_date", "ts_code"]].copy()
    days = pd.DatetimeIndex(sorted(pd.to_datetime(forms.formation_date).unique()))
    days = days[(days >= "2022-01-04") & (days <= "2025-12-31")][::12]
    assert len(days) == 17 and days[0] == pd.Timestamp("2022-01-04")
    for col in ("ann_date", "imp_ann_date", "end_date", "record_date", "ex_date", "pay_date"):
        raw[col] = pd.to_datetime(raw[col], format="%Y%m%d", errors="coerce")
    raw["cash_div_tax"] = pd.to_numeric(raw.cash_div_tax, errors="coerce")
    # Keep zero and missing amounts before selecting the first proposal row.
    # A later positive version must not resurrect an earlier zero proposal.
    proposal = raw[raw.div_proc.eq("预案") & raw.ann_date.notna()].copy()
    actual = raw[raw.div_proc.eq("实施") & raw.imp_ann_date.notna() & raw.cash_div_tax.gt(0)].copy()
    key = ["ts_code", "end_date"]
    stage = proposal.sort_values(["ts_code", "end_date", "ann_date"], kind="stable").drop_duplicates(key, keep="first")
    final = actual.sort_values("imp_ann_date").drop_duplicates(key, keep="first")
    linked = stage.merge(final[key + ["cash_div_tax", "imp_ann_date", "pay_date"]], on=key,
                         how="left", suffixes=("_proposal", "_implementation"))
    changed = linked.cash_div_tax_implementation.notna() & (
        (linked.cash_div_tax_proposal - linked.cash_div_tax_implementation).abs() > 1e-8)
    coverage = []
    for day in days:
        active = stage[(stage.ann_date < day) & ((day - stage.end_date).dt.days.between(0, 550))]
        # Latest fiscal period first. A late published old report cannot roll
        # the issuer backward to an older fiscal period.
        active = active.sort_values(["ts_code", "end_date", "ann_date"], kind="stable").drop_duplicates("ts_code", keep="last")
        codes = set(forms.loc[pd.to_datetime(forms.formation_date).eq(day), "ts_code"])
        recent = active[active.cash_div_tax.gt(0) & active.ann_date.ge(day-pd.Timedelta(days=180))]
        coverage.append({"formation_date": str(day.date()), "latest_fiscal_proposal_codes": len(set(active.ts_code) & codes),
                         "recent_positive_first_proposal_codes": len(set(recent.ts_code) & codes),
                         "proposal_rows": len(active), "formation_source_codes": len(codes)})
    out = {
        "source_root": str(SOURCE), "snapshot_identity": snapshot.identity,
        "manifest_sha256": hashlib.sha256((SOURCE / "manifest.json").read_bytes()).hexdigest(),
        "dividend_entry_sha256": snapshot.manifest["entries"]["dividend"]["sha256"],
        "vintage_limit": "Current vendor snapshot with proposal-stage rows; row timestamps do not certify immutable first publication. Only first proposal-stage row fields may be used for conditional descriptive formation signals; subsequent state changes are ignored because shareholder-approval/cancellation timestamps are not independently certified. Implementation values are not backfilled.",
        "rows": len(raw), "status_counts": raw.div_proc.value_counts(dropna=False).to_dict(),
        "proposal_positive_cash_rows": int(proposal.cash_div_tax.gt(0).sum()), "proposal_unique_issuer_fiscal": len(stage),
        "first_proposal_positive_cash": int(stage.cash_div_tax.gt(0).sum()),
        "first_proposal_zero_or_missing_cash": int((~stage.cash_div_tax.gt(0)).sum()),
        "proposal_duplicate_issuer_fiscal": int(proposal.duplicated(key, keep=False).sum()),
        "proposal_same_day_conflicts": int(proposal.groupby(key + ["ann_date"], dropna=False).cash_div_tax.nunique().gt(1).sum()),
        "implementation_positive_cash_rows": len(actual), "implementation_unique_issuer_fiscal": len(final),
        "linked_implemented_proposals": int(linked.cash_div_tax_implementation.notna().sum()),
        "linked_nominal_cash_amount_differs": int(changed.sum()),
        "linked_implementation_time_not_after_proposal": int((linked.imp_ann_date_implementation.notna() &
                                                           linked.imp_ann_date_implementation.le(linked.ann_date)).sum()),
        "proposal_date_min": str(stage.ann_date.min().date()),
        "proposal_date_max": str(stage.ann_date.max().date()),
        "cash_amount_unit": "cash_div_tax is pretax CNY per raw entitlement share. Historical share issues effective by formation must adjust a proposal's share denominator; future implementation or ex-date data cannot enter the signal.",
        "formation_coverage": coverage,
        "returns_observed": False, "targets_generated": False,
    }
    write_json(OUT, out)
    print(json.dumps({k: out[k] for k in ("proposal_unique_issuer_fiscal", "first_proposal_positive_cash", "first_proposal_zero_or_missing_cash", "proposal_same_day_conflicts",
             "linked_implemented_proposals", "linked_nominal_cash_amount_differs", "linked_implementation_time_not_after_proposal")}, ensure_ascii=False))
    print(json.dumps(coverage, ensure_ascii=False))


if __name__ == "__main__":
    main()
