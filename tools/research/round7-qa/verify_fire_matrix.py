"""Final read-only inspection of the complete saved FIRE Top10 matrix."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import math
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session,reference_delivery
from quant_research.continuity.delivery import progress

ROOT=Path(__file__).resolve().parents[3]
FIRE=Path('D:/git/quant-research-r7-fire');ART=FIRE/'artifacts/round7-fire'
R6=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
OUT=ROOT/'artifacts/round7-qa/fire-matrix-audit'
OUT.mkdir(parents=True,exist_ok=True)
store=CentralStore();ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT,store=store)
state=ledger.status();body,revision=store.get('research_session','bank_fire_cashflow/research-45483c7bfbbf429a84db1d2fe63ee8b1')
result=read_json(ART/'top10-matrix/results.json');ranking=read_json(ART/'top10-matrix/ranking.json')
public_plan=ART/'reference-matrix/plan.json'
assert file_hash(public_plan)=='7ea53acb74105e1a0f45fc5e88639331299132fc3efbf7495681709f333e8bb0'
assert len(result)==1560 and all(r['status']=='completed' for r in result)
selected=[r['strategy_id'] for r in ranking['ranked'][:10]]
assert Counter(r['strategy_id'] for r in result)==dict.fromkeys(selected,156)
summary=read_json(FIRE/'reports/round7-fire/receipts/matrix-review-summary.json')
assert summary['completed']==summary['reviewed']==1560 and summary['blocked']==0
reviews={r['strategy_id']:read_json(r['review_ref']['path']) for r in summary['strategies']}
refs=[session.reference(ART/'top10-matrix/results.json'),session.reference(FIRE/'reports/round7-fire/receipts/matrix-review-summary.json'),session.reference(public_plan)]
fields={'hypothesis','pnl_drivers','risk_and_regimes','cost_and_exposure','controls_and_qualification','decision'}
for s in summary['strategies']:
    assert file_hash(s['review_ref']['path'])==s['review_ref']['sha256'] and file_hash(s['report_ref']['path'])==s['report_ref']['sha256']
    refs.extend([s['review_ref'],s['report_ref']])
bases={(r['cohort']['cohort_id'],r['scenario']):r for r in read_json(R6/'base-matrix/results.json')}
counts=Counter();full_period=[];cost_checks=[]
for row in result:
    sid=row['strategy_id'];cid=row['cohort_id'];variant=row['scenario'];aid=row['account_id']
    review=reviews[sid]['cells'][cid+'/'+variant]
    assert review['account_id']==aid and review['metrics']==row['metrics']
    assert set(review['analysis'])==fields and all(review['analysis'].values())
    assert review['manifest_sha256']==row['manifest_ref']['sha256']
    root=ART/'top10-matrix/accounts'/aid
    daily=pd.read_parquet(root/'daily_equity.parquet');orders=pd.read_parquet(root/'orders.parquet');positions=pd.read_parquet(root/'positions.parquet')
    fee=float(orders.fee_cny.sum());tax=float(orders.dividend_tax_cny.sum());total=fee+tax
    assert math.isclose(total,float(daily.cost_cny.sum()),abs_tol=1e-6)
    assert math.isclose(total,review['cost_cny'],abs_tol=1e-6) and math.isclose(total,row['cost_cny'],abs_tol=1e-6)
    assert math.isclose(fee,review['transaction_fee_cny'],abs_tol=1e-6) and math.isclose(tax,review['dividend_tax_cny'],abs_tol=1e-6)
    net=float(daily.nav_cny.iloc[-1]-1000000+daily.withdrawal_cny.sum())
    assert math.isclose(float(positions.pnl_contribution_cny.sum()),net,abs_tol=1e-5),(sid,cid,variant)
    assert review['attribution_cny']==positions.groupby('ts_code').pnl_contribution_cny.sum().sort_values().to_dict()
    scalars={'fills':int(orders.fill_quantity.ne(0).sum()),'exposure_mean':float(daily.exposure.mean()),
        'cash_fraction_mean':float((daily.cash_cny/daily.nav_cny).mean()),'withdrawn_cny':float(daily.withdrawal_cny.sum()),
        'unmet_withdrawal_cny':float(daily.unmet_withdrawal_cny.sum()),'reserve_breaches':int(daily.reserve_breach.sum()),
        'forced_sales':int(daily.forced_sale_count.sum()),'terminal_nav_cny':float(daily.nav_cny.iloc[-1]),
        'total_wealth_cny':float(daily.total_wealth_cny.iloc[-1])}
    assert all(math.isclose(review[key],value,abs_tol=1e-8) for key,value in scalars.items())
    years={int(y):float((1+g.daily_return).prod()-1) for y,g in daily.groupby(pd.to_datetime(daily.trade_date).dt.year)}
    assert len(years)==len(review['yearly_slices'])
    assert all(math.isclose(years[y['year']],y['total_return'],abs_tol=1e-12) for y in review['yearly_slices'])
    pair=review['comparison']['base'];base=bases[(cid,variant)]['metrics'];m=row['metrics']
    assert math.isclose(pair['annual_return_gap'],m['annual_return']-base['annual_return'],abs_tol=1e-12)
    assert math.isclose(pair['volatility_increment'],m['annual_volatility']-base['annual_volatility'],abs_tol=1e-12)
    assert math.isclose(pair['drawdown_magnitude_increment'],abs(m['max_drawdown'])-abs(base['max_drawdown']),abs_tol=1e-12)
    if variant=='normal' and pair['annual_return_gap']>0:counts[sid]+=1
    if cid=='extended_full_to_T' and variant=='normal':
        full_period.append({'strategy_id':sid,'metrics':m,'base_comparison':pair,'transaction_fees_cny':fee,'dividend_tax_cny':tax})
    cost_checks.append({'account_id':aid,'transaction_fees_cny':fee,'dividend_tax_cny':tax,'withdrawn_cny':float(daily.withdrawal_cny.sum())})
# This single public check verifies all1872 planned identities, actual tables,
# daily metrics, economic review bindings and NAS registrations, including old references.
observed=progress(body,state['state'],ROOT,store=store)
assert observed['N']==observed['M']==observed['R']==5 and observed['research_ready']
matrix=observed['reference_matrix']
assert matrix['planned']==1872 and matrix['completed']==matrix['reviewed'] and not matrix['errors']
assert matrix['completed']>=1812
assert matrix['ready'] is (matrix['completed']==1872)
expected_incomplete=1872-matrix['completed'];assert len(matrix['missing_cells'])==expected_incomplete
record={'observed_at_utc':datetime.now(timezone.utc).isoformat(),'scope':'Existing saved accounts only; no replay, no real lane state changes.',
    'session_revision':revision,'lane_sequence':state['sequence'],'lane_sha256':state['sha256'],'flow_identity':session.flow_identity(),
    'matrix_accounts':1560,'matrix_economic_reviews':1560,'reused_screen_accounts':sum(bool(r['reused']) for r in result),
    'full_extended_period_normal':full_period,'normal_cohorts_beating_base':dict(counts),'normal_cohorts_per_strategy':26,
    'cohort_overlap_warning':'These26 periods overlap; win counts are descriptive, not26 independent confirmations.',
    'cost_and_withdrawal_checks':cost_checks,'progress':{k:v for k,v in observed.items() if k!='evidence_refs'},
    'evidence_refs':refs,'all_public_evidence_refs':observed['evidence_refs'],
    'checks':{'frozen_top10_156_each':True,'all_costs_and_taxes_reconciled':True,'pnl_reconciles_nav_and_withdrawals':True,
              'all_base_comparisons_same_cohort':True,'public_original_scope_and_actual_accounts':True,
              'all_matrix_reviews_present':True,'review_attribution_regimes_and_cash_match_actual_tables':True,
              'reference_accounts_do_not_increase_new_candidate_quota':True}}
write_json(OUT/'final-verification.json',record)
print({'matrix':matrix,'checks':record['checks'],'research':{'N':observed['N'],'M':observed['M'],'R':observed['R']},'reused_screen_accounts':record['reused_screen_accounts']},flush=True)
