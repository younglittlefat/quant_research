"""Independent NAS/account review of the frozen A207 development result."""
from bisect import bisect_right
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.stats import norm

from aer_development_evaluation import ref
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash

ROOT=Path(__file__).resolve().parents[1]
INPUT=ROOT/'artifacts/aer-drought-development-v1'
SOURCE=ROOT/'artifacts/aer-drought-vintage-v1'
OUT=ROOT/'artifacts/aer-drought-development-review-v1'
TRIAL='AER-DROUGHT-DEVELOPMENT-88'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md',
    'docs/adaptive-etf-drought-development.md','tools/aer_drought_provider.py','tools/aer_drought_development.py',
    'tests/test_aer_drought.py','reports/aer-drought-development.json','reports/aer-drought-development-review.md',
    'tools/aer_drought_development_review.py']

def independent_targets(store,manifest,source_manifest):
    def source_frame(name): return pd.read_parquet(store.resolve(source_manifest['files'][name]['sha256']))
    def recorded(name): return pd.read_parquet(store.resolve(manifest[name]['sha256']))
    base=recorded('targets-deployed.parquet').set_index('trade_date')
    risk=source_frame('market/ready/legacy-return-library.parquet').set_index('trade_date')[base.columns]
    seen=source_frame('market/observed/observed_components.parquet').set_index('trade_date')[base.columns]
    releases=source_frame('release-original-fields.parquet').sort_values('available_at')
    clocks=releases.available_at.tolist(); assert clocks==sorted(set(clocks)) and len(clocks)==289
    daily=source_frame('daily-original-fields.parquet')
    catalogue=read_json(store.resolve(source_manifest['files']['field-catalogue.json']['sha256']))
    fields=[r['field'] for r in catalogue]; assert len(fields)==24 and len(daily)==1222
    for r in daily.itertuples():
        i=bisect_right(clocks,r.cutoff)-1; latest=releases.iloc[i]
        assert i>=0 and latest.source_sha256==r.source_sha256 and latest.available_at==r.available_at
        assert 0<=r.age_days<=21
        for field in fields: assert getattr(r,field)==latest[field]
    targets={r:recorded('targets-'+r+'.parquet').set_index('trade_date') for r in ['information','fixed_soymeal']}
    receipts={r:recorded('receipt-'+r+'.parquet').set_index('formation_date') for r in targets}
    assert len(base)==609
    previous=None; max_error=0.; eligible_days=0; sources=set(); refreshes=[]; expansions=0
    for date in base.index:
        cutoff=date+pd.Timedelta(hours=23,minutes=59); i=bisect_right(clocks,cutoff)-1
        history=risk.loc[:date].iloc[-63:]; observed=seen.loc[:date].iloc[-63:]
        latest=releases.iloc[i] if i>=0 else None; prior=releases.iloc[i-1] if i>=1 else None
        x=None if latest is None else latest.conus_cumulative_d1
        y=None if prior is None else prior.conus_cumulative_d1
        eligible=(len(history)==63 and np.isfinite(history.to_numpy()).all() and observed.index.equals(history.index)
            and not observed.isna().any().any() and observed[['159985.SZ','511260.SH']].all().all() and i>=1
            and clocks[i]>=cutoff-pd.Timedelta(days=21) and np.isfinite([x,y]).all() and 0<=x<=100 and 0<=y<=100
            and latest.map_date-prior.map_date==pd.Timedelta(days=7))
        b=base.loc[date].to_numpy(float)
        if not eligible: previous=None
        else:
            eligible_days+=1; changed=previous!=latest.source_sha256; previous=latest.source_sha256
            sources.add(latest.release_date); expansions+=int(x>y)
            if changed: refreshes.append(str(date.date()))
            covariance=np.cov(history.to_numpy(),rowvar=False,ddof=1); base_variance=float(b@covariance@b)
        for role in targets:
            r=receipts[role].loc[date]; assert bool(r.warmup_base_fallback)==(not eligible)
            if not eligible: expected=b; assert not r.source_changed
            else:
                assert bool(r.source_changed)==changed
                for prefix,chosen in [('source',latest),('prior',prior)]:
                    assert getattr(r,prefix+'_available_at')==chosen.available_at<=cutoff
                    assert getattr(r,prefix+'_map_date')==chosen.map_date
                    assert getattr(r,prefix+'_release_date')==chosen.release_date
                    assert getattr(r,'source_sha256' if prefix=='source' else 'prior_source_sha256')==chosen.source_sha256
                assert r.drought_current_pct==x and r.drought_prior_pct==y and r.drought_change_pp==x-y
                assert r.soymeal_fraction==float(x>y)
                assert r.source_age_days==(cutoff-clocks[i]).total_seconds()/86400
                p=float(x>y) if role=='information' else .5
                expected=.8*b
                expected[base.columns.get_loc('159985.SZ')]+=.2*b.sum()*p
                expected[base.columns.get_loc('511260.SH')]+=.2*b.sum()*(1.-p)
                variance=float(expected@covariance@expected)
                expected*=min(1.,np.sqrt(max(0.,base_variance)/variance)) if variance>1e-28 else 0.
            error=float(np.max(np.abs(expected-targets[role].loc[date].to_numpy(float))))
            max_error=max(max_error,error); assert error<1e-12
    return {'formation_dates':609,'roles_checked':2,'eligible_days':eligible_days,'expansion_state_days':expansions,
        'source_releases_consumed':len(sources),'information_read_dates':refreshes,'maximum_target_difference':max_error,
        'source_daily_cells_verified':1222*24,'method':'NAS original fields, independent bisect selection and numpy covariance. No account rerun.'},receipts

def main():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); handoff=ledger.handoff(compact=True)
    assert before['sha256']==read_json(ROOT/'reports/aer-drought-development.json')['handoff']['ledger_sha256']
    assert handoff['new_trials']==88 and handoff['next_round']==208 and handoff['lease'] is None
    assert not handoff['pending_trials'] and not OUT.exists()
    manifests={}; verified=[]
    for name in ['aer-history-v33','aer-drought-development-preparation-v1','aer-drought-development-v1']:
        parent=ROOT/'artifacts'/name; m=read_json(store.resolve(file_hash(parent/'artifact_bundle.json')))
        for rel,obj in m['files'].items(): assert store.resolve(obj['sha256']).read_bytes()==(parent/rel).read_bytes()
        manifests[name]=m; verified.append({'bundle':name,'ref':ref(parent/'artifact_bundle.json'),'members':len(m['files']),'all_nas_bytes_verified':True})
    source_ref=before['state']['trials']['AER-DROUGHT-VINTAGE-87']['outcome']['evidence_refs'][0]
    source_manifest=read_json(store.resolve(source_ref['sha256']))
    source=read_json(store.resolve(source_manifest['files']['review.json']['sha256']))
    assert source['source_ready_for_development'] and source['conditional_historical_replay_only'] and not source['first_vintage_certified']
    history=ROOT/'artifacts/aer-history-v33'
    for i in range(11):
        r=read_json(history/f'{i:02}-search.json')['result']; scan=r['legacy']['external_scan']
        assert scan['searched_documents']==233 and scan['verified_objects']==209 and len(scan['skipped_documents'])==10
        assert not r['legacy']['results_truncated']
    exact=read_json(history/'exact-review.json')['unique_documents']
    assert len(exact)==5 and sum(r['original_status'].startswith('Actual NAS') for r in exact)==2
    for i,r in enumerate(exact):
        doc=read_json(history/f'exact-{i:02}-metadata.json')
        assert store.legacy_document(doc['run_id'],doc['logical_name'])==doc
        assert file_hash(history/r['saved_file'])==r['saved_file_sha256']
    manifest=manifests['aer-drought-development-v1']['files']
    target_checks,receipts=independent_targets(store,manifest,source_manifest)
    result=read_json(ROOT/'reports/aer-drought-development.json'); accounts=read_json(INPUT/'accounts.json')
    audits=read_json(INPUT/'native-audits.json'); design=read_json(INPUT/'design.json')
    assert result['result']==before['state']['trials'][TRIAL]['outcome']['finding']
    assert design['plan']['required_instruments']=={r:['159985.SZ','511260.SH'] for r in ['information','fixed_soymeal']}
    prep=manifests['aer-drought-development-preparation-v1']['files']
    for code in ['tools/aer_drought_provider.py','tools/aer_drought_development.py','tests/test_aer_drought.py','tools/aer_development_evaluation.py']:
        assert file_hash(ROOT/code)==prep[code]['sha256']
    tables={}; validations=[]; participation={}; cash={}
    for role,account in accounts.items():
        account_id=account['account_id']; prefix='run/accounts/'+account_id+'/'
        obj=manifest[prefix+'manifest.json']; assert obj['sha256']==account['manifest_sha256']
        am=read_json(store.resolve(obj['sha256']))
        assert am['identity']==account['identity'] and canonical_hash(am['identity'])==account_id
        assert len(am['tables'])==7 and audits[role]['status']=='passed'
        table={}
        for name,spec in am['tables'].items():
            assert spec['sha256']==manifest[prefix+spec['file']]['sha256']
            frame=pd.read_parquet(store.resolve(spec['sha256']))
            assert len(frame)==spec['rows'] and frame.columns.tolist()==spec['columns']; table[name]=frame
        tables[role]=table; daily=table['daily_equity'].set_index('trade_date')
        held=table['holding_ledger'].groupby('trade_date').market_value_cny.sum().reindex(daily.index,fill_value=0.)
        error=float((held+daily.cash_cny+daily.receivable_cny-daily.nav_cny).abs().max()); assert error<1e-7
        observed=metrics(daily.daily_return.to_numpy())
        metric_error=max(abs(float(v)-float(result['development_metrics'][role][k])) for k,v in observed.items()); assert metric_error<1e-12
        wealth_error=abs(50000.*float((1.+daily.daily_return).prod())-float(daily.nav_cny.iloc[-1])); assert wealth_error<1e-7
        cash[role]=float(daily.cash_weight.mean())
        validations.append({'role':role,'account_id':account_id,'nas_tables_read':7,'identity_verified':True,
            'metric_max_difference':metric_error,'accounting_max_error_cny':error,'compounded_nav_error_cny':wealth_error,
            'opening_tradability_certified':audits[role]['capacity']['opening_tradability_certified']})
        if role.startswith('deployed:'): continue
        name=role.split(':')[0]; rec=receipts[name]
        active=(~rec.warmup_base_fallback).shift(1,fill_value=False).reindex(daily.index,fill_value=False)
        active_dates=active.index[active]; rows=[]
        for code in design['plan']['required_instruments'][name]:
            holdings=table['holding_ledger']; orders=table['order_ledger']
            selected=holdings.loc[holdings.trade_date.isin(active_dates)&holdings.ts_code.eq(code)&holdings.shares.gt(0)&holdings.market_value_cny.gt(0)]
            buys=orders.loc[orders.trade_date.isin(active_dates)&orders.ts_code.eq(code)&orders.filled_shares.gt(0)]
            assert len(selected)>0 and len(buys)>0,'Required instrument participated only in fallback'
            rows.append({'instrument':code,'holding_days_on_mechanism_execution_dates':int(selected.trade_date.nunique()),
                'buy_fills_on_mechanism_execution_dates':len(buys),'passed':True})
        participation[role]={'mechanism_execution_dates':int(active.sum()),'instruments':rows,
            'scope':'T+1 actual whole-portfolio holdings; no isolated hypothetical basket or new replay.'}
    prior=ROOT/'artifacts/aer-ready-base-v3'; prior_refs=read_json(prior/'accounts.json')
    prior_manifest=read_json(store.resolve(file_hash(prior/'artifact_bundle.json'))); parity=[]
    for variant in ['normal','cost']:
        old_id=prior_refs['2021-07-01_2023-12-29:'+variant]['account_id']
        obj=prior_manifest['files']['run/accounts/'+old_id+'/daily_equity.parquet']
        a=pd.read_parquet(store.resolve(obj['sha256'])); b=tables['deployed:'+variant]['daily_equity']
        current_id=accounts['deployed:'+variant]['account_id']
        assert a.item_id.unique().tolist()==[old_id] and b.item_id.unique().tolist()==[current_id]
        pd.testing.assert_frame_equal(a.drop(columns='item_id'),b.drop(columns='item_id'),check_exact=True)
        parity.append({'variant':variant,'old_account_id':old_id,'current_account_id':current_id,
            'only_excluded_identifier':'item_id','all_other_daily_columns_exactly_equal':True})
    power=[]
    for key,gate in result['result']['gates'].items():
        other,variant=key.split(':')
        a=tables['information:'+variant]['daily_equity'].set_index('trade_date').daily_return
        b=tables[other+':'+variant]['daily_equity'].set_index('trade_date').daily_return
        blocks=[float((a-b).iloc[i:i+20].mean()*252) for i in range(0,len(a)-19,20)]
        se=float(np.std(blocks,ddof=1)/np.sqrt(len(blocks)))
        mde=float((norm.ppf(1-.05/4)+norm.ppf(.8))*se); p=float(norm.cdf(.01/se-norm.ppf(1-.05/4)))
        frozen=gate['evidence']['power_planning']
        assert len(blocks)==frozen['block_count']==30
        assert abs(mde-frozen['mde_at_80pct_power'])<1e-12 and abs(p-frozen['power_for_1pp'])<1e-12
        assert not gate['passed'] and p<.8 and mde>.01
        power.append({'comparison':key,'power':p,'mde':mde,'independent_block_readback_passed':True})
    assert len(validations)==6 and len(power)==4 and not result['result']['full_candidate_replay_allowed']
    old=read_json(ROOT/'artifacts/aer-drought-development-preparation-v1/lane-before.json')['state']
    assert len(old['trials'])==87
    for k,v in old['trials'].items(): assert before['state']['trials'][k]==v
    assert before['state']['confirmations']==old['confirmations']
    assert before['state']['exposures'][:len(old['exposures'])]==old['exposures']
    for k,v in old['rounds'].items(): assert before['state']['rounds'][k]==v
    for k,delta in [('trials',1),('attempts',1),('data_calls',0)]: assert before['state']['used'][k]-old['used'][k]==delta
    assert before['state']['versions'][:-1]==old['versions']
    original=ledger.mandate(old); current=deepcopy(ledger.mandate(before['state']))
    for k in ['trials','attempts']: assert current['budget'][k]-original['budget'][k]==1
    for k in ['seconds','data_calls','storage_bytes']: assert current['budget'][k]==original['budget'][k]
    assert current['plan_allocation']=={'engineering':71,'research':17}
    for k in ['budget','plan_allocation','requirements_ref']: current[k]=original[k]
    assert current==original
    financial={'bundle_readback':verified,'native_account_validation':validations,'base_parity':parity,
        'independent_target_checks':target_checks,'mechanism_period_participation':participation,'mean_cash_weights':cash,
        'power_readback':power,'prior87_trials_exactly_preserved':True,
        'scientific_rules_old_exposure_prefix_and_confirmation_budget_preserved':True,
        'full_candidate_return':None,'deployment_qualified':False,'new_account_replays':0,
        'source87_conditional_scope_preserved':True,'history_original_NAS_gaps':3,
        'tests':{'provider':3,'new_file_temporary_directories':False}}
    OUT.mkdir(); write_json(OUT/'financial-readback.json',financial); write_json(OUT/'lane-before.json',before)
    write_json(OUT/'project-checks.json',project_check(OUT/'project',PROJECT)); assert ledger.status()==before
    bundle=store.freeze_tree(OUT)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes()==(OUT/rel).read_bytes()
    reflection=deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update({'trial_id':TRIAL,
        'observed':'A207 six accounts and both necessary instruments were implemented. Effective interventions13vsBase/21vsfixed-soymeal;all four original power/MDE gates failed. Normal annual information2.390%,Base0.624%,fixed1.380%;stress information-3.021%,Base-5.155%,fixed-3.318%.',
        'explanation':'There is development-period point improvement but insufficient evidence at the frozen1pp/80%standard. Native differences in soymeal,government-bond,cash and costs,plus broad weather geography,prevent an identified causal or deployable effect. Preserve the observation without promotion or retuning.',
        'asset_attribution':{'ref':ref(INPUT/'development-review.json'),'interpretation':'Normal soymeal PnL information2579/fixed1820CNY;government1981/fixed1547. These contributions already include allocated trading costs; do not subtract fees again.'},
        'regime_attribution':{'ref':ref(INPUT/'development-review.json'),'interpretation':'Information normal partial2021-7.121%,2022+3.841%,2023+9.775%;fixed-7.085%,+2.407%,+8.634%. Under stress information trails fixed in partial2021 and2023; do not infer stable yearly superiority.'},
        'bad_windows':{'ref':ref(INPUT/'development-review.json'),'interpretation':'Worst20day normal active sum versusBase-2.376% Dec26,2022-Jan30,2023;versusfixed-1.027% Dec21,2022-Jan18,2023. These are exposed path diagnostics,not independent tests.'},
        'concentration':{'ref':ref(INPUT/'development-review.json'),'interpretation':'Normal information mean soymeal4.21%,government50.57%;fixed6.62%,41.71%;Basegovernment66.89%. Individual exante caps do not match realized beta,duration,cash or costs.'},
        'control_findings':{'ref':ref(OUT/'financial-readback.json'),'interpretation':'Both roles/costs actually buy and hold both required carriers on nonfallback executiondates. Independent609date targets,42NAS tables,exactBase daily parity and four power calculations verified.'},
        'information_clock':'Two already available adjacent original Current CONUS D1-D4 reports, each own conditional next-midnightET boundary by23:59Shanghai,latestage<=21days;63dayrisk;T+1firstprint. No laterLastWeek/API backfill; immutable first vintage remains unproven.',
        'failure_boundary':'Stop the frozen A207 development definition. No full-window candidate returns or sign,grade,season,lookback,capital,sleeve,tenor,frequency tuning;do not promote the fixed control. Source87conditional scope,old86value conflicts and all prior failures remain.',
        'next_action':'Exact central history and complete data readiness must precede a materially different economic mechanism. Register any next bounded plan/attempt in the same ledger under standing authorization; no repeated A207 or lowered scientific threshold.',
        'learning_refs':[bundle]})
    ledger.reflect(reflection); after=ledger.status()['state']
    for k in ['used','exposures','confirmations','rounds','versions','active_version']: assert before['state'][k]==after[k]
    for k,trial in before['state']['trials'].items():
        excluded={'reflection','reflections'} if k==TRIAL else set()
        assert {a:b for a,b in trial.items() if a not in excluded}=={a:b for a,b in after['trials'][k].items() if a not in excluded}
    summary={'evidence_ref':bundle,'financial_readback':financial,'state_preservation_checked':True,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-drought-development-review.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'evidence_ref':bundle,'new_bundle_members_verified':sum(r['members'] for r in verified),
        'native_accounts':6,'tables':42,'independent_targets':target_checks,'participation':participation,
        'mean_cash_weights':cash,'handoff':summary['handoff']},ensure_ascii=False),flush=True)

def final_checks():
    out=ROOT/'artifacts/aer-drought-development-final-checks-v1'; assert not out.exists()
    names=PROJECT+['reports/aer-drought-development-review.json']
    status=subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True)
    assert sorted(s[3:] for s in status.splitlines())==sorted(names)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); handoff=ledger.handoff(compact=True)
    assert handoff['ledger_sha256']==read_json(ROOT/'reports/aer-drought-development-review.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    out.mkdir(); checks=project_check(out/'project',names)
    write_json(out/'validation.json',{'files':checks,'git_diff_check':'passed','handoff':handoff,'new_temporary_fixture_directories':False})
    store=CentralStore(); bundle=store.freeze_tree(out)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes()==(out/rel).read_bytes()
    print(json.dumps({'final_checks_bundle':bundle,'project_files':len(checks)}),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--final-checks',action='store_true'); args=parser.parse_args()
    (final_checks if args.final_checks else main)()
