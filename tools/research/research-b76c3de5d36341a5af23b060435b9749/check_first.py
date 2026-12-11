"""Read the first real account and reconcile one changed formation from raw input."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, RunStore
from quant_research.continuity.contracts import verify_ref, require
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope

root = Path(__file__).resolve().parents[3]
run = Path(__file__).parent.name
out = root / 'artifacts/research-sessions' / run
ledger = MySQLResearchLedger('trend_following', workspace=root)
with session_scope(ledger) as timer, timer.stage('first_candidate_economic_crosscheck'):
    trial = ledger.status()['state']['trials']['TREND-R8-TAIL-BUDGET']
    account_root = verify_ref(trial['evaluation_ref'], root).parent
    refs = read_json(account_root / 'accounts.json')['accounts']
    candidate = RunStore(account_root).load_account(refs['candidate:normal']['account_id'], refs['candidate:normal']['identity'], required=True)[0]
    parent = RunStore(account_root).load_account(refs['control:parent7:normal']['account_id'], refs['control:parent7:normal']['identity'], required=True)[0]
    symbols = trial['candidate']['config']['symbols']
    quotes = pd.read_parquet(verify_ref(read_json(out / 'source-before-design.json')['quotes_ref'], root))
    prices = quotes.pivot(index='trade_date', columns='ts_code', values='adjusted_close')[symbols].sort_index()
    prices.index = pd.to_datetime(prices.index)
    dates = pd.DatetimeIndex(pd.to_datetime(candidate['daily_account'].trade_date))
    # Use the last original formation, fixed by calendar rather than largest return.
    day = dates[:-1:20][-1]
    returns = prices.pct_change(fill_method=None).loc[:day].tail(63)
    momentum = prices.loc[day] / prices.shift(252).loc[day] - 1
    tail = (-returns.apply(lambda x: x.sort_values().head(7).mean())).clip(lower=0)
    good = momentum.gt(0) & tail.gt(0) & momentum.notna()
    inverse = 1 / tail[good]
    before_cap = .75 * (inverse / inverse.sum()).clip(upper=.25)
    risk = float(np.sqrt(252 * before_cap.to_numpy() @ returns[good.index[good]].cov().to_numpy() @ before_cap.to_numpy()))
    expected = (before_cap * min(1., .045 / risk)).reindex(symbols, fill_value=0.)
    actual = candidate['targets'].loc[pd.to_datetime(candidate['targets'].formation_date).eq(day)].set_index('ts_code').target_weight.reindex(symbols)
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12)
    require(float(candidate['execution_contract'].iloc[0].initial_cash) == 100000., 'capital differs')
    c_fees = float(candidate['fills'].cost.sum())
    p_fees = float(parent['fills'].cost.sum())
    result = {'trial_id': trial['trial_id'], 'formula_sample_date': str(day.date()),
              'formula': 'inverse mean loss of worst7/63 returns, then original concentration and full covariance cap',
              'raw_tail_loss': tail.to_dict(), 'before_covariance_cap': before_cap.to_dict(),
              'ex_ante_risk_before_cap': risk, 'expected_weights': expected.to_dict(), 'actual_weights': actual.to_dict(),
              'numeric_target_passed': True, 'candidate_commission_cny': c_fees, 'parent_commission_cny': p_fees,
              'candidate_slippage_cny': float(candidate['fills'].slippage_cost.sum()),
              'parent_slippage_cny': float(parent['fills'].slippage_cost.sum()),
              'target_day_definition': 'targets logs every held daily target; 1392 changed target days are not1392 rebalances or independent interventions',
              'execution_evidence_ref': trial['evaluation_ref'], 'source_ref': read_json(out / 'source-before-design.json')['quotes_ref']}
    write_json(out / 'candidates/tail_budget/formula-crosscheck.json', result)
print(json.dumps({'date': result['formula_sample_date'], 'numeric_target_passed': True, 'commission_delta_cny': c_fees - p_fees}))
