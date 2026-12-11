"""Read-only first native executable 100-share lot burden on frozen targets."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.markets.cash_account import transaction_cost

import policy

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-0938b891320f4b1d9956864889b27917'
OUT = ROOT / 'artifacts/research-sessions' / RUN


def main():
    pre = json.loads((OUT / 'target-preflight-v1.json').read_text(encoding='utf8'))
    a = FIRERound6(Context(policy.f64.SNAPSHOTS, initial_cash=1e6))
    formation = pd.Timestamp('2022-01-04')
    execution = a.market.next_session(formation)
    # Native account pays January's first-session due before the next-session
    # formation signal can trade. 8% reserve stays locked for buys.
    first_due = 1e6 * .04 / 12
    reserve = 1e6 * .08
    stock_slot = (1e6 - first_due - reserve) * .05
    rows = []
    for candidate, card in pre.items():
        for role, states in card['formation_states'].items():
            names = states[0]['selected']
            lots = []
            for code in names:
                q = a.market.quote(execution, code)
                opening = float(q['open'])
                gross = 100. * opening
                fee = transaction_cost(gross, execution, True, False, 1.)
                lots.append({'code': code, 'open': opening, 'gross_100_shares_cny': gross,
                             'gross_plus_buy_fee_cny': gross + fee,
                             'fits_initial_slot': bool(gross + fee <= stock_slot + 1e-8)})
            rows.append({'candidate': candidate, 'role': role,
                         'selected': len(names), 'largest_100_share_cost_with_fee_cny':
                             max(x['gross_plus_buy_fee_cny'] for x in lots),
                         'nonfit_count': sum(not x['fits_initial_slot'] for x in lots),
                         'lots': lots})
    result = {'schema': 'fire67_opening_lot_audit_v1', 'run_id': RUN,
              'formation': str(formation.date()), 'first_executable': str(execution.date()),
              'first_month_due_cny': first_due, 'reserve_cny': reserve,
              'first_stock_slot_after_due_and_reserve_cny': stock_slot,
              'rows': rows, 'account_returns_observed': False,
              'limitation': 'A per-slot one-lot budget proxy. Simultaneous orders, price moves, capacities and actual cash fills must be read from native accounts; this is not a fill guarantee.'}
    path = OUT / 'opening-lot-audit-v1.json'
    assert not path.exists()
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print({'first_executable': result['first_executable'], 'stock_slot': stock_slot,
           'roles': len(rows), 'nonfit_roles': sum(r['nonfit_count'] > 0 for r in rows),
           'max_lot_with_fee': max(r['largest_100_share_cost_with_fee_cny'] for r in rows)}, flush=True)


if __name__ == '__main__':
    main()
