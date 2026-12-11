"""Read-only source eligibility audit for exact FIRE67 draft policy; no targets/accounts."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-0938b891320f4b1d9956864889b27917'
SOURCE = Path(__file__).with_name('policy_draft_v1.py')
spec = importlib.util.spec_from_file_location('fire67_audited_draft_policy', SOURCE)
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)
OUT = ROOT / 'artifacts/research-sessions' / RUN / 'source-audit-draft-v2.json'


def capacity(frame):
    return int(frame.groupby('industry').size().clip(upper=2).sum())


def main():
    a = FIRERound6(Context(policy.f64.SNAPSHOTS, initial_cash=1e6))
    events = policy.actions(a.market)
    frame = policy.source_frame(a, events)
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
    assert len(days) == 17
    rows = []
    for day in days:
        entry = {'formation': str(day.date()), 'by_key': {}}
        for key in policy.KEYS:
            p = policy.pool(key, frame, day, a.market, events)
            item = {'stocks': int(len(p)), 'industry_capacity': capacity(p),
                    'score_unique': {k: int(p[k].nunique()) for k in
                                     ('candidate_raw', 'control_raw', 'parent_raw', 'extra_raw')}}
            if key == 'gap_repair':
                item['min_valid_pairs'] = int(p.valid_pairs.min())
                item['min_negative_gaps'] = int(p.negative_gaps.min())
            if key == 'inventory_receipts':
                item['positive_inventory_decline'] = int(p.inventory_decline.gt(0).sum())
                item['positive_receipts_growth'] = int(p.customer_receipts_growth.gt(0).sum())
                item['visible_all'] = bool((p.prior67_wc_visible.le(day) &
                                            p.balance_detail_visible.le(day) &
                                            p.p_cash_visible.le(day) &
                                            p.prior_p_cash_visible.le(day)).all())
                item['same_fiscal_year_pair'] = bool((p.prior67_wc_fiscal_end.dt.year ==
                                                       p.end_date.dt.year-1).all())
            if key == 'peer_coloss':
                item['min_common_days'] = int(p.valid_days.min())
            if key == 'stress_sell_gate':
                passing = p[p.stress_rate.eq(1)]
                item['stress_gate_stocks'] = int(len(passing))
                item['stress_gate_industry_capacity'] = capacity(passing)
                item['stress_rate_unique'] = int(p.stress_rate.nunique())
                item['stress_rate_equal_one_fraction'] = float(p.stress_rate.eq(1).mean())
                item['general_rate_unique'] = int(p.general_rate.nunique())
                item['fixed_stress_denominator'] = int(p.stress_denominator.iloc[0])
                item['fixed_general_denominator'] = int(p.general_denominator.iloc[0])
                item['min_valid_members_of_stress_market_median'] = int(
                    p.stress_median_valid_members_min.iloc[0])
                item['stress_failure_reason_occurrences'] = {
                    label: int(p['stress_failed_' + label].sum()) for label in
                    ('open', 'volume', 'adv', 'limit', 'lot', 'suspended')}
            if key == 'loss_run':
                item['min_valid_days'] = int(p.valid_days.min())
                item['run_length_unique'] = int(p.candidate_raw.nunique())
            entry['by_key'][key] = item
        rows.append(entry)
        print(entry, flush=True)
    result = {'schema': 'fire67_executable_source_audit_draft_v2', 'run_id': RUN,
              'policy_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              'formations': len(days), 'rows': rows, 'by_key': {
                  key: {'min_stocks': min(r['by_key'][key]['stocks'] for r in rows),
                        'min_industry_capacity': min(r['by_key'][key]['industry_capacity'] for r in rows)}
                  for key in policy.KEYS},
              'returns_observed': False, 'targets_generated': False,
              'scope': 'Final-source-rule eligibility and cross-sectional variation, no selected targets or accounts.'}
    assert not OUT.exists()
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('wrote', OUT, flush=True)


if __name__ == '__main__':
    main()
