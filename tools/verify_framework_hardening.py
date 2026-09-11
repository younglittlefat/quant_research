"""Engineering acceptance using frozen real Base books and suspension sources.

No candidate selection, mandate revision, production change or data request.
"""
from pathlib import Path
import json
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, Snapshot, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity, verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research.lanes.aer_actual import prepare
from quant_research.lanes.aer_source_preflight import load_session, quote_preflight
from quant_research.runner import account_identity

ROOT=Path(__file__).resolve().parents[1]


def ref(path): return {'path':str(path.resolve()),'sha256':file_hash(path)}


def main():
    out=ROOT/'reports/framework-hardening-v1';out.mkdir(exist_ok=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); mandate=ledger.mandate(before['state'])
    central=CentralStore();base=ROOT/'artifacts/aer-base-accounts-v2'
    provider=read_json(base/'provider.json'); accounts=read_json(base/'accounts.json')
    inputs=[ref(base/'provider.json'),ref(base/'accounts.json')]
    for r in inputs: assert file_hash(central.resolve(r['sha256']))==r['sha256']
    parity=[]
    # One full supported cohort at normal and stress cost; compare every table.
    cohort='2021-07-01_2023-12-29'
    for variant in ['normal','cost']:
        old=accounts[cohort+':'+variant]; identity=old['identity']
        tables,_=RunStore(base/'run').load_account(old['account_id'],identity,required=True)
        request={'config':provider['config'],'workspace':str(ROOT),'window':{'start':'2021-07-01','end':'2023-12-29'},
                 'execution':mandate['execution'],'constraints':mandate['constraints']}
        prepared=prepare(request)
        fresh_identity=account_identity(prepared['adapter'],prepared['targets'],prepared['details'],
            cost=identity['cost'],delay=identity['delay'],withdrawal=False)
        actual,audit=prepared['adapter'].replay(prepared['targets'],prepared['details'],
            cost=identity['cost'],delay=identity['delay'],withdrawal=False,account_id=canonical_hash(fresh_identity))
        actual={k:v for k,v in actual.items() if isinstance(v,pd.DataFrame)}
        assert set(actual)==set(tables)
        for key in tables:
            pd.testing.assert_frame_equal(actual[key].drop(columns=['item_id','account_id'],errors='ignore'),
                tables[key].drop(columns=['item_id','account_id'],errors='ignore'),check_exact=True)
        parity.append({'cohort':cohort,'variant':variant,'old_account_id':old['account_id'],
            'new_account_id':canonical_hash(fresh_identity),'tables_equal':len(tables),
            'max_nav_difference_cny':0.,'audit_status':audit['status']})
    snapshot=Snapshot(ROOT/provider['config']['snapshot_root'])
    raw=snapshot.table('base_quotes').copy();raw.trade_date=pd.to_datetime(raw.trade_date)
    quotes={f:raw.pivot(index='trade_date',columns='ts_code',values=f) for f in ['open','close','pre_close','volume']}
    coverage=quote_preflight(quotes,sources={'snapshot':snapshot.identity})
    policy_path=ROOT/'artifacts/aer-liquidity-repair-v1/suspensions.json';old_policy=read_json(policy_path)
    for r in old_policy['source_refs']: assert file_hash(verify_ref(r,ROOT))==r['sha256']
    price_path=ROOT/'artifacts/aer-suspension-recovery-v1/sources/fund_daily.parquet'
    price=pd.read_parquet(price_path); price.trade_date=pd.to_datetime(price.trade_date)
    price=price.sort_values('trade_date').set_index('trade_date')
    raw_susp={f:price[[source]].rename(columns={source:old_policy['code']})
              for f,source in [('open','open'),('close','close'),('pre_close','pre_close'),('volume','vol')]}
    # Include officially absent full-halt dates from the verified trading calendar.
    calendar=read_json(verify_ref(provider['config']['calendar_ref'],ROOT))['rows']
    days=pd.DatetimeIndex(sorted({pd.Timestamp(r['cal_date']) for r in calendar if r['is_open'] and '20230101'<=str(r['cal_date']).replace('-','')[:8]<='20231231'}))
    raw_susp={k:v.reindex(days) for k,v in raw_susp.items()}
    policy={'clock':'scheduled_0930','rows':[{'date':r['date'],'code':old_policy['code'],
            'state':r['kind'],'evidence_refs':old_policy['source_refs']} for r in old_policy['events']]}
    write_json(out/'verified-session-policy.json',policy)
    session=load_session(raw_susp,ref(out/'verified-session-policy.json'),ROOT)
    checks=[]
    for event in old_policy['events']:
        day=pd.Timestamp(event['date']);code=old_policy['code']
        assert not session['eligible'].at[day,code]
        assert pd.notna(session['valuation_close'].at[day,code])
        checks.append({**event,'opening_eligible':False,'valuation_close':float(session['valuation_close'].at[day,code])})
    after=ledger.status();assert before['sha256']==after['sha256']
    result={'evidence_class':'engineering_real_source_and_account_regression',
        'code_identity':runtime_identity(),'script_ref':ref(Path(__file__)),'input_refs':inputs+[ref(policy_path),ref(price_path)],
        'base_parity':parity,'source_preflight':coverage,'suspension_checks':checks,
        'ledger_sha256':after['sha256'],'lane_unchanged':True,'research_trials_added':0,
        'limitations':['Daily first prints retain their historical interpretation. Strict opening qualification, capacity and historical first publications remain unproven.',
                      'Real source regression is not a candidate backtest or a deployment qualification.']}
    write_json(out/'real-validation.json',result)
    print(json.dumps({'base_accounts':len(parity),'tables':sum(r['tables_equal'] for r in parity),
                      'suspension_dates':len(checks),'lane_unchanged':True}))


if __name__=='__main__':main()
