"""Read-only decomposition of FIRE57-01 old-list retention decisions."""
from pathlib import Path
import argparse
import hashlib
import json

import numpy as np
import pandas as pd


def probe(workspace, output):
    source = Path(workspace).resolve() / 'artifacts/research-sessions/research-1794955741af479ebd122f6c96d10f39'
    frame_path = source / 'source-frame-v2.parquet'
    target_path = source / 'target-preflight-v3.json'
    frame = pd.read_parquet(frame_path).set_index(['formation_date', 'ts_code']).sort_index()
    states = json.loads(target_path.read_text(encoding='utf-8'))['FIRE57-01']['formation_states']['candidate']
    rows = []
    for prior, current in zip(states, states[1:]):
        day, earlier = pd.Timestamp(current['date']), pd.Timestamp(prior['date'])
        removed = 0
        for code in prior['income']:
            row = {'date': str(day.date()), 'ts_code': code,
                   'readmitted_to_current_income': code in current['income']}
            if (day, code) not in frame.index:
                rows.append({**row, 'reason': 'source_row_disappeared'})
                removed += 1
                continue
            item = frame.loc[[(day, code)]].iloc[0]
            revenue, old_revenue = item.f57_revenue, item.f57_prior_revenue
            allowed = (np.isfinite(revenue) and np.isfinite(old_revenue)
                       and revenue > 0 and old_revenue > 0
                       and item.prior57_income_detail_visible <= day and item.available_at <= day
                       and pd.notna(item.end_date) and 0 <= (day - item.end_date).days <= 550
                       and np.isfinite(item.operate_profit)
                       and np.isfinite(item.prior57_income_detail_operate_profit)
                       and item.operate_profit > 0
                       and item.operate_profit / revenue >= item.prior57_income_detail_operate_profit / old_revenue)
            if allowed:
                continue
            removed += 1
            previous = frame.loc[[(earlier, code)]].iloc[0]
            rows.append({**row, 'reason': 'financial_rule',
                         'fiscal_year_changed': bool(item.end_date != previous.end_date),
                         'income_disclosed_after_previous_formation': bool(
                             item.income_detail_visible > earlier or item.prior57_income_detail_visible > earlier)})
        assert removed == current['removed_old_count'], (day, removed, current['removed_old_count'])
    financial = [row for row in rows if row['reason'] == 'financial_rule']
    new_information = sum(row['fiscal_year_changed'] or row['income_disclosed_after_previous_formation'] for row in financial)
    summary = {'removed_old_list_positions': len(rows), 'source_row_disappeared': len(rows) - len(financial),
               'financial_rule': len(financial), 'new_fiscal_or_income_information': new_information,
               'no_new_fiscal_or_income_information': len(financial) - new_information,
               'readmitted_to_current_income': sum(row['readmitted_to_current_income'] for row in rows)}
    refs = [{'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in (frame_path, target_path, Path(__file__).resolve())]
    result = {'run_id': 'research-1794955741af479ebd122f6c96d10f39', 'candidate': 'FIRE57-01',
              'method': 'Reproduce frozen v3 retention eligibility on previous income assignments; distinguish disappeared source rows from financial-rule rejection, then compare fiscal year and income disclosure dates with prior formation. No targets or accounts generated.',
              'limitation': 'Counts are signal-list positions, not actual sells, source publications, independent events or causal return attribution. Same-day disclosure availability and other source timing remain subject to the frozen source checks.',
              'refs': refs, 'summary': summary, 'rows': rows}
    output = Path(output).resolve()
    assert not output.exists()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    probe(args.workspace, args.output)
