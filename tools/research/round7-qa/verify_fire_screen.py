"""Read-only independent ranking and same-account economic checks for FIRE."""
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
import ast
import math
import pandas as pd
import numpy as np
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.core.experiment import canonical_hash
from quant_research.runner import frame_identity

ROOT=Path(__file__).resolve().parents[3]
FIRE=Path('D:/git/quant-research-r7-fire')
ART=FIRE/'artifacts/round7-fire'
OUT=ROOT/'artifacts/round7-qa/fire-economic-audit'
R6=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
OUT.mkdir(parents=True,exist_ok=True)
refs={}
def load(path):
    path=Path(path);refs[str(path)]=session.reference(path)
    return read_json(path)
def frame(path):
    path=Path(path);refs[str(path)]=session.reference(path)
    return pd.read_parquet(path)
def numbers(daily):
    returns=daily.daily_return
    wealth=(1+returns).cumprod()
    peak=pd.concat([pd.Series([1.]),wealth],ignore_index=True).cummax().iloc[1:].to_numpy()
    vol=float(returns.std(ddof=1)*math.sqrt(252))
    return {'annual_return':float(wealth.iloc[-1]**(252/len(daily))-1),'annual_volatility':vol,
            'max_drawdown':float((wealth.to_numpy()/peak-1).min()),'sharpe':float(returns.mean()*252/vol),
            'total_return':float(wealth.iloc[-1]-1),'sessions':len(daily)}
def equal_metrics(a,b):
    assert set(a)==set(b)
    assert all(math.isclose(a[k],b[k],rel_tol=1e-12,abs_tol=1e-12) for k in a),(a,b)

source=load(ART/'screen/plan.json');results=load(ART/'screen/results-resumed.json')
ranking=load(ART/'top10-matrix/ranking.json');formal=load(ART/'top10-matrix/plan.json');public=load(ART/'reference-matrix/plan.json')
assert file_hash(ART/'reference-matrix/plan.json')=='7ea53acb74105e1a0f45fc5e88639331299132fc3efbf7495681709f333e8bb0'
assert {r['strategy_id'] for r in source['pool']}=={r['strategy_id'] for r in results} and len(results)==68
assert Counter(r['status'] for r in results)=={'completed':49,'blocked':19}
assert source['capital']==1000000 and source['execution']['actual_commission_bps']==10
assert source['cohort']['sessions']==ranking['cohort']['sessions'] and len(source['cohort']['sessions'])==1699
code_refs=load(ART/'early-target-recovery/code-refs.json')
selected_code=[r for r in code_refs if any(name in Path(r['path']).name for name in (
    'iter11_same_risk_return_uplift_round_core','iter12_execution_carry_state_same_risk_round_core',
    'iter12_execution_carry_state_same_risk_round_contracts','iter13_independent_same_risk_frontier_round_core'))]
assert len(selected_code)==4
for ref in selected_code:
    assert file_hash(ref['path'])==ref['sha256'];refs[ref['path']]=ref
verified=[]
base_source=load(R6/'base-matrix/results.json');treasury_source=load(R6/'treasury-matrix/results.json')
base=next(r for r in base_source if r['cohort']['cohort_id']=='2019-01-02__2025-12-31' and r['scenario']=='normal')
base_id=base['account']['account_id'];base_daily=frame(R6/'base-matrix/accounts'/base_id/'daily_equity.parquet')
base_orders=frame(R6/'base-matrix/accounts'/base_id/'orders.parquet');base_metrics=numbers(base_daily)
equal_metrics(base_metrics,base['metrics'])
base_fees=float(base_orders.fee_cny.sum()+base_orders.dividend_tax_cny.sum())
assert math.isclose(base_fees,base['cost_cny'],abs_tol=1e-7)
for row in results:
    if row['status']!='completed':
        assert '511270.SH' in row['reason'] and 'held quote gap' in row['reason'] and 'metrics' not in row
        continue
    sid=row['strategy_id'];aid=row['account']['account_id'];root=ART/'screen/accounts'/aid
    manifest=load(root/'manifest.json');identity=manifest['identity'];assert canonical_hash(identity)==aid
    assert identity['initial_cash']==1000000 and identity['cost']==1 and identity['delay']==1 and identity['withdrawal'] is False
    definition=load(row['definition_ref']['path']);assert file_hash(row['definition_ref']['path'])==row['definition_ref']['sha256']
    target=frame(definition['targets_ref']['path']);frozen=frame(root/'frozen_targets.parquet')
    assert frame_identity(target)==frame_identity(frozen)==identity['targets']
    daily=frame(root/'daily_equity.parquet');orders=frame(root/'orders.parquet');positions=frame(root/'positions.parquet')
    for name in ('daily_equity','orders','positions','frozen_targets'):
        assert file_hash(root/(name+'.parquet'))==manifest['tables'][name]['sha256']
    dates=[str(pd.Timestamp(d).date()) for d in daily.trade_date]
    assert dates==source['cohort']['sessions']
    m=numbers(daily);equal_metrics(m,row['metrics'])
    fills=orders[orders.fill_quantity.ne(0)]
    assert (fills.fill_quantity.abs()*fills.execution_price <= .01*fills.adv20_cny+1e-7).all()
    assert (pd.to_datetime(fills.formation)<pd.to_datetime(fills.trade_date)).all()
    fees=float(orders.fee_cny.sum()+orders.dividend_tax_cny.sum())
    assert math.isclose(fees,float(daily.cost_cny.sum()),abs_tol=1e-7) and math.isclose(fees,row['cost_cny'],abs_tol=1e-7)
    contribution=positions.groupby('ts_code').pnl_contribution_cny.sum().sort_values().to_dict()
    net=float(daily.nav_cny.iloc[-1]-1000000)
    assert math.isclose(sum(contribution.values()),net,abs_tol=1e-5),(sid,sum(contribution.values()),net)
    review=load(ART/'reviews/screen'/(sid+'.json'))['cells']['2019-01-02__2025-12-31/normal']
    equal_metrics(m,review['metrics']);assert review['account_id']==aid and review['manifest_sha256']==file_hash(root/'manifest.json')
    assert review['attribution_cny']==contribution and math.isclose(review['cost_cny'],fees,abs_tol=1e-7)
    assert math.isclose(review['comparison']['base']['annual_return_gap'],m['annual_return']-base_metrics['annual_return'],abs_tol=1e-12)
    rank_value=m['annual_return']/abs(m['max_drawdown']);assert math.isclose(rank_value,row['calmar'],abs_tol=1e-12)
    verified.append({'strategy_id':sid,'account_id':aid,'metrics':m,'calmar':rank_value,'cost_cny':fees,
                     'transaction_fees_cny':float(orders.fee_cny.sum()),'dividend_tax_cny':float(orders.dividend_tax_cny.sum()),
                     'fee_gap_to_base_cny':fees-base_fees,'fills':int(orders.fill_quantity.ne(0).sum()),
                     'annual_return_gap':m['annual_return']-base_metrics['annual_return'],'targets_identity':identity['targets']})
ordered=sorted(verified,key=lambda r:(-r['calmar'],-r['metrics']['sharpe'],r['cost_cny'],r['strategy_id']))
assert [r['strategy_id'] for r in ordered]==[r['strategy_id'] for r in ranking['ranked']]
assert [r['strategy_id'] for r in ordered[:10]]==[r['strategy_id'] for r in formal['strategies']]
assert len({r['targets_identity'] for r in ordered[:10]})==10
assert all(r['strategy_id']!='bank_fire_i9a3_exdiv_reentry_margin_veto' for r in ordered)
assert len(ranking['unranked'])==19 and ranking['technical_replacements']==[r['strategy_id'] for r in ordered[10:]]
lookup={(r['strategy_id'],r['cohort_id'],r['scenario']):r for r in public['cells']}
old_verified=[]
for sid,kind,old in [('bank_fire_i9a3_exdiv_reentry_margin_veto','base',base_source),('511010_initial_buy_hold','treasury',treasury_source)]:
    for row in old:
        if row['status']!='completed':continue
        cid=row['cohort']['cohort_id'];scenario=row['scenario'];aid=row['account']['account_id']
        expected=lookup[(sid,cid,scenario)];assert expected['account_id']==aid
        root=R6/(kind+'-matrix/accounts')/aid;manifest=load(root/'manifest.json')
        assert canonical_hash(manifest['identity'])==aid and file_hash(root/'manifest.json')==row['account']['manifest_sha256']
        d=frame(root/'daily_equity.parquet');cohort=next(c for c in public['cohorts'] if c['cohort_id']==cid)
        assert [str(pd.Timestamp(t).date()) for t in d.trade_date]==cohort['sessions']
        equal_metrics(numbers(d),row['metrics'])
        old_verified.append({'strategy_id':sid,'cohort_id':cid,'scenario':scenario,'account_id':aid,'manifest_sha256':file_hash(root/'manifest.json')})
assert len(old_verified)==252
result={'observed_at_utc':datetime.now(timezone.utc).isoformat(),'scope':'Read only: no account replay or central lane writes.',
        'screen_pool':68,'ranked':49,'source_blocked_unranked':19,'reviewed':49,'public_plan_sha256':file_hash(ART/'reference-matrix/plan.json'),
        'base_metrics':base_metrics,'base_cost_cny':base_fees,
        'base_transaction_fees_cny':float(base_orders.fee_cny.sum()),'base_dividend_tax_cny':float(base_orders.dividend_tax_cny.sum()),'top10':ordered[:10],'all_ranked':ordered,'old_252_mappings':old_verified,
        'original_code_refs':selected_code,'evidence_refs':list(refs.values()),
        'checks':{'ranking_recomputed':True,'top10_frozen_order':True,'distinct_targets':True,'base_excluded':True,'blocked_not_ranked':True,
                  'all_completed_economically_reviewed':True,'fees_equal_actual_orders':True,'fills_within_one_percent_adv':True,'formation_before_trade':True,'pnl_contribution_reconciles_nav':True,'old252_identity_and_windows_unchanged':True}}
write_json(OUT/'screen-and-original-mapping-final.json',result)
print({'checks':result['checks'],'ranked':49,'source_blocked':19,'top10':[r['strategy_id'] for r in ordered[:10]],'old_mappings':252},flush=True)
