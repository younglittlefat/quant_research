"""Read-only parent check of AER220's post-warmup economic realization."""
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-64b679907d8e4af49b0eaa4af5e28a16'
SOURCE = Path('D:/git/quant-research-aer220')/'reports'/RUN/'receipts/economic-mechanism-acceptance.json'
DEST = ROOT/'reports/three-lane-research-20260922/receipts/adaptive_etf_rotation-economic-mechanisms.json'


def main():
    store = CentralStore()
    body, revision = store.get('research_session', 'adaptive_etf_rotation/'+RUN)
    assert body['status'] == 'completed' and not DEST.exists()
    receipt = read_json(SOURCE)
    accepted = ['AER220-01','AER220-02','AER220-03','AER220-04','AER220-06']
    assert receipt['economic_accepted'] == accepted
    assert set(receipt['economic_excluded']) == {'AER220-05'}
    refs, checked = [reference(SOURCE), receipt['numerical_receipt_ref']], []
    assert {row['item_id'] for row in receipt['rows']} == set(accepted)|{'AER220-05'}
    for row in receipt['rows']:
        roles = {}
        for role, proof in row['roles'].items():
            path = Path(proof['manifest_ref']['path'])
            assert file_hash(path) == proof['manifest_ref']['sha256']
            manifest = read_json(path)
            assert manifest['audit']['status'] == 'passed'
            refs.append(proof['manifest_ref'])
            tables = {}
            for name in ('holding_ledger','order_ledger','daily_equity','formation_receipt'):
                table = manifest['tables'][name]; source = path.parent/table['file']
                assert file_hash(source) == table['sha256']
                refs.append({'path': str(source), 'sha256': table['sha256']})
                tables[name] = pd.read_parquet(source)
            formation = tables['formation_receipt']
            signal = pd.to_datetime(formation.loc[formation.risk_ready, 'formation_date']).min()
            assert str(signal.date()) == proof['first_new_rule_signal']
            calendar = pd.DatetimeIndex(tables['daily_equity'].trade_date)
            delay = 2 if role.endswith(':delay') else 1
            execution = calendar[calendar > signal][delay-1]
            assert str(execution.date()) == proof['first_new_rule_execution']
            days = calendar[calendar >= execution]
            holds, orders = tables['holding_ledger'], tables['order_ledger']
            holds = holds[pd.to_datetime(holds.trade_date).ge(execution) & holds.shares.gt(0)]
            # Native quantity is signed: sells are negative, both sides count as fills.
            fills = orders[pd.to_datetime(orders.signal_date).ge(signal) & orders.filled_shares.ne(0)]
            assert len(fills) == proof['new_rule_filled_orders']
            carriers = {}
            for code, expected in proof['carriers'].items():
                positions = holds[holds.ts_code.eq(code)]
                buys = fills[fills.ts_code.eq(code) & fills.side.eq('buy') & fills.filled_shares.gt(0)]
                observed = {
                    'holding_days_after_new_rule_execution': int(positions.trade_date.nunique()),
                    'buy_fills_with_new_rule_signal': len(buys),
                    'mean_weight_after_new_rule_execution': float(positions.groupby('trade_date').weight.sum().reindex(days, fill_value=0).mean())}
                for key in observed:
                    assert abs(observed[key]-expected[key]) < 1e-10, (row['item_id'], role, code, key)
                carriers[code] = observed
            if row['item_id'] == 'AER220-05' and role.startswith('information:'):
                assert carriers['511260.SH']['holding_days_after_new_rule_execution'] == 0
                assert carriers['511260.SH']['buy_fills_with_new_rule_signal'] == 0
            if row['item_id'] == 'AER220-06':
                assert carriers['511260.SH']['holding_days_after_new_rule_execution'] >= 544
                assert carriers['511260.SH']['buy_fills_with_new_rule_signal'] >= 1
            if row['item_id'] in ('AER220-01','AER220-03') and role == 'information:normal':
                assert all(v['holding_days_after_new_rule_execution'] > 0 for v in carriers.values())
            if row['item_id'] in accepted and role == 'information:normal':
                assert len(fills) > 0
            roles[role] = {'first_new_rule_signal': str(signal.date()),
                           'first_new_rule_execution': str(execution.date()),
                           'filled_orders': len(fills), 'carriers': carriers,
                           'manifest_ref': proof['manifest_ref']}
        checked.append({'item_id': row['item_id'], 'roles': roles})
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(DEST, {'status': 'passed', 'run_id': RUN, 'session_revision': revision,
        'accepted_item_ids': accepted, 'excluded_item_ids': ['AER220-05'],
        'central_descriptive_candidates': 6, 'economic_mechanism_candidates': 5,
        'actual_candidate_period_holdings_checked': True, 'checked': checked, 'evidence_refs': refs,
        'audit_correction': 'Initial parent-only audit counted positive quantities as all fills and failed its first count assertion; native quantities are signed. Corrected to nonzero for both sides and positive buys. No account, child receipt, or central state was changed.',
        'scope': 'Independent post-new-rule date/holding/fill/weight reconstruction; fifth mechanism excluded. Formula/target/effectiveness reviewed separately. Does not promote scientific qualification.'})
    store.archive_evidence([reference(DEST)], ROOT)
    print('AER220 parent economic mechanism acceptance passed: 5 accepted, 1 excluded', flush=True)


if __name__ == '__main__':
    main()
