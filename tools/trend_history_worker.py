"""One registered frozen policy, independent cohorts, audited books and a ZIP."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import os
import time
import zipfile

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, ResearchTiming, timing_context, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref, runtime_identity
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity,execute_account
from trend_account import replay,audit
from trend_history_inventory import ref
from trend_history_targets import cohort_targets
from trend_review import attribute

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'


def central_operation(call):
    """Retry only a MySQL-aborted deadlock transaction, never an uncertain write."""
    from pymysql.err import OperationalError
    for attempt in range(8):
        try:return call()
        except OperationalError as exc:
            if not exc.args or exc.args[0]!=1213 or attempt==7:raise
            time.sleep(.15*(attempt+1)+(os.getpid()%13)/50.)


class HistoricalWeightAccount:
    lane='trend_following';is_fire=False;initial_cash=100000.
    def __init__(self,quotes,events,sessions,policy,sources):
        self.quotes=quotes;self.events=events;self.sessions=sessions;self.policy=policy;self.sources=sources
        self.session={'calendar':pd.DataFrame({'trade_date':sessions}),'initial_cash':100000.,'initial_positions':{},
            'native_open_target_policy':policy}

    def targets_match(self,tables,targets):
        expected=targets.iloc[:-1].stack()
        actual=tables['targets'].copy();actual.formation_date=pd.to_datetime(actual.formation_date)
        actual=actual.set_index(['formation_date','ts_code']).target_weight
        pd.testing.assert_series_equal(expected.sort_index(),actual.sort_index(),check_exact=True,check_names=False)

    def audit(self,tables,targets,cost=1.):
        self.targets_match(tables,targets)
        require(pd.DatetimeIndex(pd.to_datetime(tables['daily_account'].trade_date)).equals(self.sessions),'persisted cohort calendar changed')
        return audit(tables,self.quotes,self.events,cost=cost,initial_cash=self.initial_cash)

    def replay(self,targets,details,*,cost,delay,withdrawal,account_id):
        require(not withdrawal,'historical target account cannot withdraw')
        decisions=set(details['decisions'])
        def decision(day,portfolio):
            row=targets.loc[pd.Timestamp(day)]
            return {'orders':[],'rebalance':pd.Timestamp(day) in decisions,'decision_model':'frozen_weights_with_execution_open_sizing',
                'target_portfolio':{'target_positions':{s:{'target_weight':float(row[s])} for s in targets.columns}}}
        tables,checked=replay(self.quotes,self.events,self.sessions.strftime('%Y-%m-%d').tolist(),decision,
            cost=cost,delay=delay,initial_cash=self.initial_cash,open_target_policy=self.policy)
        self.targets_match(tables,targets)
        return tables,checked


def pack(folder,destination,identity):
    paths=sorted(p for p in folder.rglob('*') if p.is_file() and p.name!='bundle_manifest.json')
    manifest={'schema':'trend_policy_accounts.v1','identity':identity,
        'files':{p.relative_to(folder).as_posix():file_hash(p) for p in paths}}
    write_json(folder/'bundle_manifest.json',manifest)
    require(not destination.exists(),'refuse overwriting a completed policy package')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(destination,'w',compression=zipfile.ZIP_STORED) as archive:
        for path in [*paths,folder/'bundle_manifest.json']:archive.write(path,path.relative_to(folder).as_posix())
    with zipfile.ZipFile(destination) as archive:
        require(set(archive.namelist())==set(manifest['files'])|{'bundle_manifest.json'},'package file inventory differs')
        for name,digest in manifest['files'].items():
            require(sha256(archive.read(name)).hexdigest()==digest,'policy package bytes differ',file=name)
    return ref(destination)


def main(request_path):
    request = read_json(request_path)
    # Timing stays outside the immutable policy package.
    clock = ResearchTiming(Path(request['result_path']).parent/'_operations'/
                           (request['package_key']+'-'+str(os.getpid())+'.jsonl'),
                           run_id=timing_context().get('run_id', request['trial_id']), lane='trend_following',
                           trial_id=request['trial_id'])
    # A parent batch owns the whole-task clock; policy workers record spans only.
    with clock.stage('historical_policy', parent_mechanism=request['record']['definition_id']):
        return _main(request_path)


def _main(request_path):
    request=read_json(request_path)
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);state=central_operation(ledger.status)['state']
    lease=state['lease'];trial=state['trials'][request['trial_id']]
    require(lease and lease['token']==request['token'] and lease['trial_id']==request['trial_id'] and
        trial['status']=='running' and trial['stage']=='legacy_capital_validation','policy worker has no active registered research lease')
    require(trial['legacy_retest_ref']==request['contract_ref'],'worker contract differs from registered plan')
    contract=read_json(verify_ref(request['contract_ref'],ROOT))
    for reference in contract['implementation_refs']:verify_ref(reference,ROOT)
    require(canonical_hash(runtime_identity())==request['runtime_hash'],'frozen core code changed')
    work=Path(request['work_root']).resolve();require(work.is_relative_to((OUT/'_work').resolve()),'worker output leaves owned work directory')
    work.mkdir(parents=True,exist_ok=True)
    started=time.perf_counter();record=request['record'];runtime=read_json(verify_ref(request['runtime_ref'],ROOT))
    require(request['cohorts']==contract['cohorts'],'worker changed cohort selection')
    gate=read_json(verify_ref(contract['execution_admission_ref'],ROOT))
    policies=read_json(verify_ref(gate['policy_manifest_ref'],ROOT))['records']
    require(record in policies,'worker policy was not execution-admitted')
    symbols=record['execution_policy']['symbol_order']
    quotes=pd.read_parquet(verify_ref(runtime['sources']['quotes'],ROOT));quotes=quotes[quotes.source_admitted&quotes.ts_code.isin(symbols)].copy()
    quotes.trade_date=pd.to_datetime(quotes.trade_date)
    events=[e for e in read_json(verify_ref(runtime['sources']['events'],ROOT)) if e['symbol'] in symbols]
    sessions=pd.DatetimeIndex(pd.to_datetime(runtime['dates']))
    sources={k:v['sha256'] for k,v in runtime['sources'].items()}
    computation={'runtime':request['runtime_hash'],**request['computation_files']}
    package_identity={'policy_hash':record['policy_hash'],'cohorts':request['cohorts'],'sources':sources,
        'computation_files':computation,'initial_cash':100000.,'variants':['normal','cost','delay']}
    require(canonical_hash(package_identity)==request['package_key'],'package identity differs from dispatch')
    summaries=[]
    for cohort in request['cohorts']:
        weights,decisions=cohort_targets(record,cohort,sessions,ROOT)
        scope=work/cohort['window_id'];store=RunStore(scope)
        adapter=HistoricalWeightAccount(quotes,events,weights.index,record['execution_policy'],sources)
        details={'decisions':decisions,'receipt':pd.DataFrame({'formation_date':decisions,'policy_hash':record['policy_hash'],
            'initialization':'100000CNY empty; last known target then original decision schedule'})}
        returns=pd.DataFrame(index=weights.index[1:]);accounts={};rows={}
        for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
            identity=account_identity(adapter,weights,details,cost=cost,delay=delay,withdrawal=False,computation_files=computation)
            daily,reference=execute_account(adapter,store,store,canonical_hash(identity),identity,weights,details,cost=cost,delay=delay,withdrawal=False)
            tables,_=store.load_account(reference['account_id'],identity,required=True)
            series=daily['daily_equity'].set_index('trade_date').daily_return.iloc[1:]
            require(series.index.equals(returns.index) and len(series)==cohort['expected_return_sessions'],'cohort return sample changed')
            returns[variant]=series
            attrs,pnl=attribute(tables)
            row={**metrics(series),'total_fees_cny':float(tables['fills'].cost.sum()),
                'turnover_cny':float(tables['fills'].fill_notional.abs().sum()),
                'mean_gross':float((tables['daily_account'].market_value/tables['daily_account'].reported_nav).mean()),
                'filled_orders':int(tables['fills'].fill_quantity.ne(0).sum()),'attempted_orders':len(tables['fills']),
                'held_symbols':sorted(tables['positions'].query('position_after > 0').ts_code.unique().tolist()),
                'audit':reference['audit']}
            rows[variant]=row;accounts[variant]=reference
            if variant=='normal':
                write_json(scope/'asset-attribution.json',attrs)
                pnl.rename_axis('trade_date').reset_index().to_parquet(scope/'asset-daily-pnl.parquet',index=False)
                years=pd.to_datetime(pnl.index).year
                write_json(scope/'calendar-year-attribution.json',{str(y):{s:float(v) for s,v in pnl[years==y].sum().items()} for y in sorted(set(years))})
        returns.rename_axis('trade_date').reset_index().to_parquet(scope/'returns.parquet',index=False)
        write_json(scope/'accounts.json',accounts);write_json(scope/'metrics.json',rows)
        summaries.append({'cohort':cohort,'metrics':rows,'returns_file':cohort['window_id']+'/returns.parquet',
            'attribution_file':cohort['window_id']+'/asset-attribution.json'})
        print(record['definition_id']+' '+cohort['window_id']+' audited',flush=True)
    summary={'policy_hash':record['policy_hash'],'package_key':request['package_key'],'initial_cash':100000.,
        'accounts':len(request['cohorts'])*3,'cohorts':summaries,'record':record,
        'identity':package_identity,'execution_seconds':time.perf_counter()-started,'status':'completed_and_audited',
        'sample_status':'post-selection historical capital diagnostic; no prospective evidence or replacement eligibility'}
    write_json(work/'summary.json',summary)
    package_ref=pack(work,Path(request['package_path']),package_identity)
    write_json(Path(request['result_path']),{'package_ref':package_ref,'summary':summary,'seconds':time.perf_counter()-started,
        'work_bytes':sum(p.stat().st_size for p in work.rglob('*') if p.is_file())})
    print(json.dumps({'policy_hash':record['policy_hash'],'accounts':summary['accounts'],'seconds':time.perf_counter()-started}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--request',required=True);args=parser.parse_args();main(args.request)
