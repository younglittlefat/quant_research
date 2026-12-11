"""Read-only FIRE65-05 paid-cash timing from native withdrawal books."""
from collections import defaultdict
import json

import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
import study_v3 as study


def main():
    item = 'FIRE65-05'
    result = read_json(study.OUT / 'campaign/bank_fire_cashflow/items' / item / 'result.json')
    store = RunStore(study.OUT / 'campaign/_accounts')
    rows = []
    summaries = {}
    for role in ('candidate_withdrawal', 'control_withdrawal', 'parent_withdrawal',
                 'extra_withdrawal', 'base:candidate_withdrawal'):
        ref = (result['base_accounts'] if role.startswith('base:') else result['accounts'])[role]
        book, _ = store.load_account(ref['account_id'], ref['identity'], required=True)
        pay = book['corporate_actions'].loc[book['corporate_actions'].phase.eq('pay_close')].copy()
        pay['quarter'] = pd.to_datetime(pay.trade_date).dt.to_period('Q').astype(str)
        paid = pay.groupby('quarter').cash.agg(['sum', 'count'])
        tax = book['tax_ledger'].copy()
        tax['quarter'] = pd.to_datetime(tax.trade_date).dt.to_period('Q').astype(str)
        taxed = tax.groupby('quarter').tax_cny.sum()
        daily = book['daily_equity'].copy()
        daily['quarter'] = pd.to_datetime(daily.trade_date).dt.to_period('Q').astype(str)
        for quarter, group in daily.groupby('quarter', sort=True):
            events = pay.loc[pay.quarter.eq(quarter)]
            rows.append({'role': role, 'quarter': quarter,
                         'paid_cash_cny': round(float(paid.loc[quarter, 'sum']) if quarter in paid.index else 0, 2),
                         'payment_events': int(paid.loc[quarter, 'count']) if quarter in paid.index else 0,
                         'payment_stocks': int(events.ts_code.nunique()),
                         'tax_ledger_cny': round(float(taxed.get(quarter, 0)), 2),
                         'withdrawals_cny': round(float(group.withdrawal_cny.sum()), 2),
                         'forced_sale_count': int(group.forced_sale_count.sum()),
                         'reserve_breach_days': int(group.reserve_breach.sum()),
                         'min_cash_cny': round(float(group.cash_cny.min()), 2),
                         'end_net_nav_cny': round(float(group.nav_cny.iloc[-1]), 2),
                         'end_total_wealth_cny': round(float(group.total_wealth_cny.iloc[-1]), 2)})
        role_rows = [x for x in rows if x['role'] == role]
        summaries[role] = {'quarters': len(role_rows),
                           'quarters_without_payment': sum(x['payment_events'] == 0 for x in role_rows),
                           'payment_events': sum(x['payment_events'] for x in role_rows),
                           'payment_stocks_per_positive_quarter': [x['payment_stocks'] for x in role_rows if x['payment_events']],
                           'paid_cash_cny': round(sum(x['paid_cash_cny'] for x in role_rows), 2),
                           'tax_ledger_cny': round(sum(x['tax_ledger_cny'] for x in role_rows), 2),
                           'forced_sale_count': sum(x['forced_sale_count'] for x in role_rows),
                           'reserve_breach_days': sum(x['reserve_breach_days'] for x in role_rows),
                           'lowest_quarter_cash_cny': min(x['min_cash_cny'] for x in role_rows)}
    out = {'item_id': item, 'account_origin': 'native withdrawal account corporate_actions pay_close, tax_ledger and daily_equity',
           'historical_quarter_slots': 'Four names per formation are historical input, not a future-payment guarantee; see target-only-diagnostics-v1.json.',
           'interpretation': 'Cash is booked at native pay_close. Tax ledger is dated independently; quarter cash minus quarter tax is not necessarily event-level net paid cash. NAV is already after withdrawals; total wealth adds paid withdrawals.',
           'summary': summaries, 'quarters': rows}
    path = study.OUT / 'analysis' / item / 'paid-quarter-diagnostic.json'
    write_json(path, out)
    print(json.dumps(summaries, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
