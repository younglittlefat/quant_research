"""Recover real evidence and recompute native accounting/statistical diagnostics."""
from pathlib import Path
import json,subprocess,time
import numpy as np
import pandas as pd
from scipy.stats import norm
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.evaluation import metrics
from closeout import account_pnl
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-research-closeout-v1'
SOURCES=['aer-repaired-accounts-v1','aer-funding_duration-development-v1','aer-liquidity-repair-v1']
def ref(p):return {'path':str(p.resolve()),'sha256':file_hash(p)}
def active_risk(a,b):
    def contributions(t):
        e=t['daily_equity'].set_index('trade_date');p=account_pnl(t)
        c=p.pivot_table(index='trade_date',columns='ts_code',values='pnl_contribution_cny',aggfunc='sum').reindex(e.index).fillna(0.)
        c=c.div(e.nav_cny.shift().fillna(50000.),axis=0)
        assert np.allclose(c.sum(axis=1),e.daily_return,atol=1e-10,rtol=0)
        return c
    aa=contributions(a);bb=contributions(b);cols=aa.columns.union(bb.columns)
    c=aa.reindex(columns=cols,fill_value=0.)-bb.reindex(columns=cols,fill_value=0.);active=c.sum(axis=1)
    v=active.var(ddof=1);risk={code:float(c[code].cov(active)/v) for code in cols};assert abs(sum(risk.values())-1)<1e-9
    rolling=active.rolling(20).sum().dropna();worst=rolling.idxmin();i=active.index.get_loc(worst);window=c.iloc[i-19:i+1]
    return {'scope':'Ex-post development diagnostics only, not full candidate return evaluation or OOS.',
      'active_variance_contributors':sorted([{'code':k,'fraction':v} for k,v in risk.items()],key=lambda x:-x['fraction']),
      'worst_20_session_active_sum':{'start':str(window.index[0].date()),'end':str(worst.date()),'sum_of_daily_return_differences':float(window.sum().sum()),'asset_components':window.sum().sort_values().to_dict()},
      'warning':'Active return sums and covariance fractions describe differing risk paths; they are not independent effect estimates or investable counterfactual returns.'}
def main():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=l.status()['state'];trial='AER-RESEARCH-RECOVERY-22'
    assert not OUT.exists() and trial not in s['trials'] and s['lease'] is None
    l.reflect({'trial_id':'AER-LIQUIDITY-REPAIR-21','observed':'Six repaired development accounts,28/31effective events.5/20bps power2.256%/2.220% againstBase and3.447%/3.503% againstno-information. Base two variants all seven tables identical; full returnsN/A.',
      'explanation':'After proven suspension handling, matched-risk active returns are still too noisy to identify1pp annual improvement at80% power.',
      'failure_boundary':'Original A196-02 common-risk development sample insufficient; source repair passed locally, not all historical execution or first-vintage qualification.',
      'memory_application':'No parameter changes or quota credit. Preserve trial17incomplete account and18/19source download failures and charged budgets.',
      'next_action':'Final NAS recovery, fixed statistical/accounting readback, detailed development risk attribution and exact budget/handoff closure.'})
    OUT.mkdir();design={'sources':SOURCES,'scope':'Recover42nativeaccounts/294tables, recalculate source-repaired Base metrics, independently close asset PnL, recalculate four power contrasts per funding parent, inspect known suspension exposure of prior diagnostics.',
      'non_research':'No new candidate formula, full candidate replay or confirmation. Last acceptance plan is charged to original globalbudget.'}
    write_json(OUT/'design.json',design)
    l.plan({'trial_id':trial,'direction_id':s['current_direction'],'kind':'diagnostic','window':{'start':'2021-07-01','end':'2026-09-10'},
      'expected':'NAS hashes, accounting identities and development power match the actual completed evidence; cross-workspace process sees same state and budget.',
      'falsifier':'Any archive/table/metric/power mismatch or different state/budget must be resolved before delivery.',
      'resources':{'seconds':300.,'data_calls':0,'storage_bytes':134217728},'diagnostic_question':design['scope'],
      'memory_application':'All failed source/ledger/account trials stay recorded; no quota reset, weaker Base or negative alpha labels for insufficiency.',
      'diagnostic_code_ref':ref(Path(__file__)),'data_refs':[ref(OUT/'design.json'),*[ref(ROOT/'artifacts'/p/'artifact_bundle.json') for p in SOURCES],ref(ROOT/'artifacts/aer-suspension-recovery-v1/artifact_bundle.json')]})
    token=l.claim(trial,owner='primary-agent',lease_seconds=600)['token'];start=time.perf_counter();central=CentralStore()
    try:
      verified=[];power=[];deep={}
      for name in SOURCES:
        dest=OUT/'restored'/name;central.restore_tree(file_hash(ROOT/'artifacts'/name/'artifact_bundle.json'),dest);store=RunStore(dest/'run');data={}
        refs=read_json(dest/'accounts.json')
        for key,r in refs.items():
          t,manifest=store.load_account(r['account_id'],required=True);data[key]=t;account_pnl(t)
          if name==SOURCES[0]:
            expected=read_json(dest/'statistics.json')[key];actual=metrics(t['daily_equity'].daily_return)
            assert all(actual[k]==expected[k] for k in actual)
          verified.append({'source':name,'account':key,'id':r['account_id'],'tables':len(manifest['tables']),'accounting_parity':True})
        if name!=SOURCES[0]:
          expected=read_json(dest/'result.json')['gates']
          for key,g in expected.items():
            role,variant=key.split(':');a=data['information:'+variant];b=data[key]
            d=a['daily_equity'].daily_return-b['daily_equity'].daily_return;n=len(d)//20
            blocks=d.iloc[:n*20].to_numpy().reshape(n,20).mean(axis=1)*252;se=float(blocks.std(ddof=1)/np.sqrt(n));z=norm.ppf(1-.05/4)
            actual={'annualized_standard_error':se,'power_for_1pp':float(norm.cdf(.01/se-z)),'mde_at_80pct_power':float((z+norm.ppf(.8))*se)}
            assert all(v==g['evidence']['power_planning'][k] for k,v in actual.items());power.append({'source':name,'contrast':key,'exact_parity':True,**actual})
            if variant=='normal':deep[name+':'+role]=active_risk(a,b)
      suspended=pd.to_datetime(['2023-03-31','2023-05-31','2023-06-01','2023-09-06','2023-10-12','2023-10-13']);prior=[]
      for name in ['aer-a12-decomposition-v1','aer-funding_duration-development-v1']:
        folder=ROOT/'artifacts'/name;store=RunStore(folder/'run')
        for key,r in read_json(folder/'accounts.json').items():
          t,_=store.load_account(r['account_id'],required=True);o=t['order_ledger'];h=t['holding_ledger']
          selected=o[o.ts_code.eq('159948.SZ')&o.trade_date.isin(suspended)];held=h[h.ts_code.eq('159948.SZ')&h.trade_date.isin(suspended)]
          prior.append({'source':name,'role':key,'filled_suspended_orders':int(selected.filled_shares.ne(0).sum()),'held_rows_on_suspensions':int(held.shares.ne(0).sum())})
      # Every object in the repaired physical input archive is fetched and hash-verified.
      source_bundle=read_json(ROOT/'artifacts/aer-repaired-input-v1/artifact_bundle.json')
      for r in source_bundle['files'].values():central.resolve(r['sha256'])
      write_json(OUT/'legacy-latest.json',central.legacy_search(query='',lane='adaptive_etf_rotation',limit=3))
      before=l.status();code="from pathlib import Path;import json;from quant_research.continuity.central_ledger import MySQLResearchLedger;l=MySQLResearchLedger('adaptive_etf_rotation',workspace=Path('D:/git/backtesting'));s=l.status();print(json.dumps({'head':s['sha256'],'used':s['state']['used'],'lease':s['state']['lease']['trial_id'],'next':s['state']['next_action']}))"
      child=subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),'-X','utf8','-B','-c',code],cwd=ROOT,capture_output=True,text=True,encoding='utf8',check=True);fresh=json.loads(child.stdout)
      assert fresh['head']==before['sha256'] and fresh['used']==before['state']['used'] and fresh['lease']==trial and fresh['next']==before['state']['next_action']
      result={'status':'research_evidence_recovery_verified','accounts':len(verified),'tables':sum(x['tables'] for x in verified),'verified':verified,'power_parity':power,'prior_suspension_exposure':prior,'source_objects_verified':len(source_bundle['files']),'fresh_process':fresh,
        'goal_achieved':False,'deployment_eligible':False,'next_action':'Record inconclusive convergence and original24plan budget exhaustion. Preserve data/source/confirmation blockers and resume only with an explicit authorized budget continuation in this ledger.'}
      write_json(OUT/'development-risk-review.json',deep);write_json(OUT/'result.json',result);bundle=central.freeze_tree(OUT)
      l.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-start+120.,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={'observed':f'{len(verified)}nativeaccounts/{result["tables"]}tables,8powercontrasts and fresh process state parity verified.',
          'explanation':'Formal evidence survives NAS recovery; independent accounting and evaluator calculations agree. Source corrections and insufficient power are preserved as distinct findings.',
          'memory_application':'No deployment candidate; no confirmation used; old incomplete quotas and new failures remain.','next_action':result['next_action']})
      print(json.dumps({'status':result['status'],'accounts':len(verified),'tables':result['tables'],'seconds':time.perf_counter()-start,'remaining':l.handoff()['budget_remaining']}))
    except Exception as exc:l.fail(token,kind='accounting',reason=type(exc).__name__+': '+str(exc));raise
if __name__=='__main__':main()
