"""Check the existing T22 comparison accounts against recovered halt intervals."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shutil

import pandas as pd

from quant_research.adapters.storage import RunStore
from trend_early_definitions import file_ref


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    root = Path(args.out)
    assert not root.exists()
    root.mkdir(parents=True)
    shutil.copyfile(__file__, root / Path(__file__).name)
    base = Path(__file__).resolve().parents[1] / 'artifacts'
    reference_path = base / 'trend-capital-v1/cohort-validation-latest.json'
    previous = json.loads(reference_path.read_text(encoding='utf-8'))
    oldroot = Path(previous['root'])
    halt_path = base / 'trend-history-capital-v1/input-preparation/etf-halt-events-v1/events.json'
    halt = json.loads(halt_path.read_text(encoding='utf-8'))
    days = pd.DataFrame(halt['events'])
    days = days.loc[days.kind.isin(['opening_hour', 'full_session']), ['symbol', 'date', 'kind']]
    days = days.rename(columns={'symbol': 'ts_code', 'date': 'trade_date'})
    accounts, bad_fills, refs = [], [], []
    for result in json.loads((oldroot / 'cohort-results.json').read_text(encoding='utf-8')):
        cohort = result['cohort']['window_id']
        folder = oldroot / cohort / 'evaluated'
        store = RunStore(folder)
        mapping = folder / 'accounts.json'
        refs.append(file_ref(mapping))
        for role, record in json.loads(mapping.read_text(encoding='utf-8'))['accounts'].items():
            tables, _ = store.load_account(record['account_id'], record['identity'], required=True)
            common = dict(cohort=cohort, role=role, account_id=record['account_id'])
            fills = tables['fills'].merge(days, on=['ts_code', 'trade_date'])
            positions = tables['positions'].merge(days, on=['ts_code', 'trade_date'])
            positive = fills.loc[fills.fill_quantity.ne(0)]
            held = positions.loc[positions.position_before.gt(0)]
            bad_fills.extend(dict(**common, **r) for r in positive.to_dict('records'))
            accounts.append(dict(**common, forbidden_opening_fills=len(positive), halt_order_attempts=len(fills),
                                 prior_positions_on_known_halts=len(held),
                                 requires_corrected_source_replay=bool(len(fills) or len(held))))
    assert len(accounts) == 204
    pd.DataFrame(accounts).to_parquet(root / 'accounts.parquet', index=False)
    pd.DataFrame(bad_fills).to_parquet(root / 'forbidden-opening-fills.parquet', index=False)
    body = dict(schema='trend_existing_baseline_halt_audit.v1', code_ref=file_ref(__file__),
                reference_ref=file_ref(reference_path), original_bundle=previous['bundle'],
                source_account_refs=refs, halt_events_ref=file_ref(halt_path), accounts=len(accounts),
                affected_accounts=sum(r['requires_corrected_source_replay'] for r in accounts),
                forbidden_opening_fills=len(bad_fills), forbidden_by_role=Counter(r['role'] for r in bad_fills),
                table_refs={p.stem: file_ref(p) for p in root.glob('*.parquet')}, candidate_returns_computed=0,
                boundary='T22 remains preserved at its old source identity. Newly evidenced forbidden fills or opening '
                'holdings require source correction before reuse as a common baseline. This audit computes no new return.')
    (root / 'audit.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: body[k] for k in ['accounts', 'affected_accounts', 'forbidden_opening_fills', 'forbidden_by_role']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
