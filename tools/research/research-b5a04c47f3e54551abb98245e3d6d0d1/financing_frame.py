"""Join verified annual cashflow pages to the inherited FIRE source grid.

This is a source-only step: it does not construct targets or read returns.
"""
from pathlib import Path
import hashlib
import importlib.util
import json

import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-b5a04c47f3e54551abb98245e3d6d0d1"
OUT = ROOT / "artifacts/research-sessions" / RUN
MANIFEST = OUT / "provider-financing-manifest-v2.json"
SOURCE = OUT / "source-frame-inherited.parquet"
SOURCE_SHA = "02fce19dd059d44b6e50af3d113feffe52b91ac83bc079e49818399929a84e7d"
F55 = ROOT / "tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py"


def verified_pages():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert not manifest["errors"]
    chunks = []
    for page in manifest["pages"]:
        raw = Path(page["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == page["sha256"]
        body = json.loads(raw)
        assert body["code"] == 0
        fields = body["data"]["fields"]
        items = body["data"]["items"]
        assert fields == page["fields"] and len(items) == page["rows"]
        if items:
            chunks.append(pd.DataFrame(items, columns=fields))
    assert len(manifest["pages"]) == 40
    return pd.concat(chunks, ignore_index=True)


def annual(calendar):
    raw = verified_pages()
    for c in ("ann_date", "f_ann_date", "end_date"):
        raw[c] = pd.to_datetime(raw[c], errors="coerce")
    raw = raw[raw.end_date.dt.month.eq(12) & raw.end_date.dt.day.eq(31)]
    raw = raw[raw.report_type.astype(str).eq("1")].copy()
    raw["visible"] = raw[["ann_date", "f_ann_date"]].max(axis=1)
    raw = raw.dropna(subset=["visible"])
    meta = {"ts_code", "ann_date", "f_ann_date", "end_date", "report_type", "update_flag", "visible"}
    cols = [c for c in raw if c not in meta]
    for c in cols:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw = raw.sort_values(["ts_code", "end_date", "visible", "update_flag"])
    selected = raw.drop_duplicates(["ts_code", "end_date"], keep="last").copy()
    idx = calendar.searchsorted(selected.visible.to_numpy(), side="right")
    selected["available"] = pd.to_datetime([calendar[i] if i < len(calendar) else pd.NaT for i in idx])
    stats = {
        "raw_rows": len(raw), "company_years": len(selected),
        "nonnull_company_years": {c: int(selected[c].notna().sum()) for c in cols},
        "positive_company_years": {c: int(selected[c].gt(0).sum()) for c in cols},
        "earliest_visible": str(selected.visible.min().date()),
        "latest_visible": str(selected.visible.max().date()),
    }
    selected = selected[["ts_code", "end_date", "visible", "available"] + cols]
    selected = selected.rename(columns={c: "fin_" + c for c in cols})
    selected = selected.rename(columns={"visible": "fin_visible", "available": "fin_available"})
    return selected, stats


def main():
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA
    spec = importlib.util.spec_from_file_location("f55_source_dependency", F55)
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    adapter = FIRERound6(Context(prior.SNAPSHOTS, initial_cash=1e6))
    finance, stats = annual(adapter.market.calendar)
    source = pd.read_parquet(SOURCE)
    source = source.merge(finance, on=["ts_code", "end_date"], how="left", validate="many_to_one")
    prior_finance = finance.copy()
    prior_finance["fin_fiscal_end"] = prior_finance.end_date
    prior_finance.end_date = prior_finance.end_date + pd.DateOffset(years=1)
    prior_finance = prior_finance.rename(columns={c: "prior_" + c for c in prior_finance if c not in ("ts_code", "end_date")})
    source = source.merge(prior_finance, on=["ts_code", "end_date"], how="left", validate="many_to_one")
    assert source[["ts_code", "formation_date"]].duplicated().sum() == 0
    out_path = OUT / "source-frame-financing.parquet"
    assert not out_path.exists()
    source.to_parquet(out_path, index=False)
    formation_days = sorted(source.formation_date.unique())[::12]
    g = source[source.formation_date.isin(formation_days)]
    common = g.fin_visible.eq(g.p_cash_visible) & g.fin_available.le(g.formation_date) & g.p_cash_available.le(g.formation_date)
    comparison = {}
    for fin, inherited in (("fin_c_fr_sale_sg", "p_cash_c_fr_sale_sg"),
                           ("fin_c_paid_goods_s", "p_cash_c_paid_goods_s"),
                           ("fin_c_paid_to_for_empl", "p_cash_c_paid_to_for_empl"),
                           ("fin_c_paid_for_taxes", "p_cash_c_paid_for_taxes"),
                           ("fin_n_cashflow_act", "p_cash_n_cashflow_act")):
        same = common & g[fin].notna() & g[inherited].notna()
        comparison[fin] = {"common_rows": int(same.sum()),
                           "different_values": int((same & ~g[fin].eq(g[inherited])).sum())}
    audit = {
        "kind": "source_only", "run_id": RUN,
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "inherited_frame_sha256": SOURCE_SHA,
        "financing_frame_sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
        "source_grid_rows": len(source), "formation_rows": len(g),
        "formation_days": len(formation_days), "stats": stats,
        "same_visible_existing_cash_fields": comparison,
        "limitation": "Latest captured vendor revisions, not first-publication PIT; annual cashflows describe past periods, not committed future receipts. Missing remains NaN.",
    }
    (OUT / "financing-frame-audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
