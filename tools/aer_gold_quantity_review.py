"""Read back A205 evidence, independently check targets and append its review."""
from bisect import bisect_right
from copy import deepcopy
from pathlib import Path
import argparse
import ast
import json
import shutil
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import norm
from aer_development_evaluation import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash

ROOT=Path(__file__).resolve().parents[1]
INPUT=ROOT/'artifacts/aer-gold-quantity-development-v1'
OUT=ROOT/'artifacts/aer-gold-quantity-review-v1'
TRIAL='AER-GOLD-QUANTITY-DEVELOPMENT-74'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-data-ready-continuation.md',
    'docs/adaptive-etf-gold-quantity-development.md','tools/aer_gold_quantity_provider.py','tools/aer_gold_quantity_development.py',
    'tools/aer_gold_quantity_review.py','tests/test_aer_gold_quantity.py','reports/aer-gold-quantity-development.json',
    'reports/aer-gold-quantity-review.md']


def project_copy(destination,names):
    checks=[]
    for name in names:
        path=ROOT/name;text=path.read_text(encoding='utf-8');assert '\ufffd' not in text and '\x00' not in text
        if path.suffix=='.py':ast.parse(text,filename=name)
        if path.suffix=='.json':json.loads(text)
        target=destination/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
        checks.append({'path':name,'sha256':file_hash(path),'utf8_healthy':True})
    return checks


def independent_targets(store,manifest):
    def local_input(folder,name):
        old=read_json(store.resolve(file_hash(ROOT/'artifacts'/folder/'artifact_bundle.json')))
        return pd.read_parquet(store.resolve(old['files'][name]['sha256']))
    def recorded(name):return pd.read_parquet(store.resolve(manifest[name]['sha256']))
    base=recorded('targets-deployed.parquet').set_index('trade_date')
    risk=local_input('aer-ready-base-v3','legacy-return-library.parquet').set_index('trade_date')[base.columns]
    seen=local_input('aer-day-night-data-v1','observed_components.parquet').set_index('trade_date')[base.columns]
    quantities=local_input('aer-gold-monthly-completion-v1','release_based_gold_quantities.parquet').sort_values('available_at')
    clocks=quantities.available_at.tolist();assert clocks==sorted(clocks)
    targets={r:recorded('targets-'+r+'.parquet').set_index('trade_date') for r in ['information','fixed_gold']}
    receipts={r:recorded('receipt-'+r+'.parquet').set_index('formation_date') for r in targets}
    assert len(base)==609
    last_choice=None;max_error=0.;active_months=set();read_dates=[];eligible_days=0
    for ordinal,date in enumerate(base.index):
        cutoff=date+pd.Timedelta(hours=23,minutes=59);index=bisect_right(clocks,cutoff)-1
        history=risk.loc[:date].iloc[-63:];observed=seen.loc[:date].iloc[-63:]
        latest=quantities.iloc[index] if index>=0 else None
        eligible=(len(history)==63 and np.isfinite(history.to_numpy()).all()
            and observed.index.equals(history.index) and not observed.isna().any().any()
            and observed[['518880.SH','511260.SH']].all().all() and index>=0
            and clocks[index]>=cutoff-pd.Timedelta(days=62))
        b=base.loc[date].to_numpy(float)
        if eligible:
            q=latest[['quantity_10000_oz','previous_quantity_10000_oz','quantity_change_10000_oz']].to_numpy(float)
            eligible=np.isfinite(q).all() and abs(q[0]-q[1]-q[2])<1e-9
        if not eligible:last_choice=None
        else:
            eligible_days+=1
            read=(last_choice is None or clocks[last_choice]<cutoff-pd.Timedelta(days=62) or ordinal%20==0)
            if read:last_choice=index;read_dates.append(str(date.date()))
            selected=quantities.iloc[last_choice];active_months.add(selected.month)
            covariance=np.cov(history.to_numpy(),rowvar=False,ddof=1);base_variance=float(b@covariance@b)
        for role in targets:
            rec=receipts[role].loc[date]
            assert bool(rec.warmup_base_fallback)==(not eligible)
            if not eligible:
                expected=b;assert not rec.rebalance
            else:
                assert bool(rec.rebalance)==read and rec.latest_observation_month==selected.month
                assert rec.latest_available_at==selected.available_at and rec.latest_available_at<=cutoff
                assert rec.quantity_change_10000_oz==selected.quantity_change_10000_oz
                fraction=float(selected.quantity_10000_oz>selected.previous_quantity_10000_oz) if role=='information' else .5
                expected=b*.8
                expected[base.columns.get_loc('518880.SH')]+=.2*b.sum()*fraction
                expected[base.columns.get_loc('511260.SH')]+=.2*b.sum()*(1-fraction)
                variance=float(expected@covariance@expected)
                scale=min(1.,np.sqrt(max(0.,base_variance)/variance)) if variance>1e-28 else 0.
                expected*=scale
            error=float(np.max(np.abs(expected-targets[role].loc[date].to_numpy(float))));max_error=max(max_error,error)
            assert error<1e-12
    return {'formation_dates':len(base),'roles_checked':2,'eligible_days':eligible_days,'source_months_consumed':sorted(active_months),
        'information_read_dates':read_dates,'maximum_target_difference':max_error,
        'method':'Independent bisect publication selection and numpy sample covariance; exact frozen formula, no account replay.',
        'future_information_used':False},receipts


def main():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    before=ledger.status();handoff=ledger.handoff(compact=True)
    assert before['sha256']==read_json(ROOT/'reports/aer-gold-quantity-development.json')['handoff']['ledger_sha256']
    assert handoff['new_trials']==74 and handoff['lease'] is None and not handoff['pending_trials'] and not OUT.exists()
    manifests={};verified=[]
    for name in ['aer-history-v27','aer-gold-quantity-preparation-v1','aer-gold-quantity-development-v1']:
        parent=ROOT/'artifacts'/name;manifest=read_json(store.resolve(file_hash(parent/'artifact_bundle.json')))
        for member,obj in manifest['files'].items():
            assert file_hash(parent/member)==obj['sha256'] and store.resolve(obj['sha256']).read_bytes()==(parent/member).read_bytes()
        manifests[name]=manifest;verified.append({'bundle':name,'ref':ref(parent/'artifact_bundle.json'),'members':len(manifest['files']),'nas_bytes_readback_passed':True})
    manifest=manifests['aer-gold-quantity-development-v1']['files']
    target_checks,receipts=independent_targets(store,manifest)
    result=read_json(ROOT/'reports/aer-gold-quantity-development.json');accounts=read_json(INPUT/'accounts.json')
    audits=read_json(INPUT/'native-audits.json');design=read_json(INPUT/'design.json')
    assert design['plan']['required_instruments']=={r:['518880.SH','511260.SH'] for r in ['information','fixed_gold']}
    tables={};validations=[];participation={};cash={}
    for role,account in accounts.items():
        account_id=account['account_id'];prefix='run/accounts/'+account_id+'/'
        obj=manifest[prefix+'manifest.json'];assert obj['sha256']==account['manifest_sha256']
        am=read_json(store.resolve(obj['sha256']))
        assert am['identity']==account['identity'] and canonical_hash(am['identity'])==account_id
        assert len(am['tables'])==7 and audits[role]['status']=='passed'
        table={}
        for name,spec in am['tables'].items():
            assert spec['sha256']==manifest[prefix+spec['file']]['sha256']
            frame=pd.read_parquet(store.resolve(spec['sha256']))
            assert len(frame)==spec['rows'] and frame.columns.tolist()==spec['columns'];table[name]=frame
        tables[role]=table;daily=table['daily_equity'].set_index('trade_date')
        held=table['holding_ledger'].groupby('trade_date').market_value_cny.sum().reindex(daily.index,fill_value=0.)
        accounting_error=float((held+daily.cash_cny+daily.receivable_cny-daily.nav_cny).abs().max());assert accounting_error<1e-7
        observed=metrics(daily.daily_return.to_numpy())
        metric_error=max(abs(float(v)-float(result['development_metrics'][role][k])) for k,v in observed.items());assert metric_error<1e-12
        wealth_error=abs(50000.*float((1.+daily.daily_return).prod())-float(daily.nav_cny.iloc[-1]));assert wealth_error<1e-7
        cash[role]=float(daily.cash_weight.mean())
        validations.append({'role':role,'account_id':account_id,'nas_tables_read':7,'identity_verified':True,
            'metric_max_difference':metric_error,'accounting_max_error_cny':accounting_error,'compounded_nav_error_cny':wealth_error,
            'opening_tradability_certified':audits[role]['capacity']['opening_tradability_certified']})
        if role.startswith('deployed:'):continue
        name=role.split(':')[0];receipt=receipts[name]
        active=(~receipt.warmup_base_fallback).shift(1,fill_value=False).reindex(daily.index,fill_value=False)
        active_dates=active.index[active];rows=[]
        for code in design['plan']['required_instruments'][name]:
            holdings=table['holding_ledger'];orders=table['order_ledger']
            selected=holdings.loc[holdings.trade_date.isin(active_dates)&holdings.ts_code.eq(code)&holdings.shares.gt(0)&holdings.market_value_cny.gt(0)]
            buys=orders.loc[orders.trade_date.isin(active_dates)&orders.ts_code.eq(code)&orders.filled_shares.gt(0)]
            assert len(selected)>0 and len(buys)>0,'Required instrument only implemented during Base fallback'
            rows.append({'instrument':code,'holding_days_on_mechanism_execution_dates':int(selected.trade_date.nunique()),
                'buy_fills_on_mechanism_execution_dates':len(buys),'passed':True})
        participation[role]={'mechanism_execution_dates':int(active.sum()),'instruments':rows,
            'scope':'T+1 actual whole-portfolio holdings; no separable hypothetical basket or new account replay.'}
    prior=ROOT/'artifacts/aer-ready-base-v3';prior_refs=read_json(prior/'accounts.json')
    prior_manifest=read_json(store.resolve(file_hash(prior/'artifact_bundle.json')));parity=[]
    for variant in ['normal','cost']:
        old_id=prior_refs['2021-07-01_2023-12-29:'+variant]['account_id']
        old_obj=prior_manifest['files']['run/accounts/'+old_id+'/daily_equity.parquet']
        a=pd.read_parquet(store.resolve(old_obj['sha256']));b=tables['deployed:'+variant]['daily_equity']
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
        block_means=[float((a-b).iloc[i:i+20].mean()*252) for i in range(0,len(a)-19,20)]
        se=float(np.std(block_means,ddof=1)/np.sqrt(len(block_means)))
        mde=float((norm.ppf(1-.05/4)+norm.ppf(.8))*se);p=float(norm.cdf(.01/se-norm.ppf(1-.05/4)))
        frozen=gate['evidence']['power_planning']
        assert len(block_means)==frozen['block_count']==30
        assert abs(mde-frozen['mde_at_80pct_power'])<1e-12 and abs(p-frozen['power_for_1pp'])<1e-12
        assert gate['passed'] is False
        power.append({'comparison':key,'power':p,'mde':mde,'independent_block_readback_passed':True})
    assert len(validations)==6 and not result['result']['full_candidate_replay_allowed']
    old=read_json(ROOT/'artifacts/aer-gold-quantity-preparation-v1/lane-before.json')['state']
    for key,value in old['trials'].items():assert before['state']['trials'][key]==value
    for key in ['confirmations']:assert before['state'][key]==old[key]
    for key,delta in [('trials',1),('attempts',1),('data_calls',0)]:assert before['state']['used'][key]-old['used'][key]==delta
    financial={'bundle_readback':verified,'native_account_validation':validations,'base_parity':parity,
        'independent_target_checks':target_checks,'mechanism_period_participation':participation,'mean_cash_weights':cash,
        'power_readback':power,'prior73_trials_exactly_preserved':True,'full_candidate_return':None,'deployment_qualified':False,
        'new_account_replays':0,'tests':{'provider':3,'file_temporary_directories_created':False}}
    OUT.mkdir();write_json(OUT/'financial-readback.json',financial);write_json(OUT/'lane-before.json',before)
    write_json(OUT/'project-checks.json',project_copy(OUT/'project',PROJECT))
    assert ledger.status()==before
    bundle=store.freeze_tree(OUT);frozen=read_json(store.resolve(bundle['sha256']))
    for rel,obj in frozen['files'].items():assert store.resolve(obj['sha256']).read_bytes()==(OUT/rel).read_bytes()
    reflection=deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update({'trial_id':TRIAL,
        'observed':'All4 power/MDE comparisons fail. Versus Base only10 effective interventions per cost versus12 required. Normal annual information0.638%,Base0.624%,fixedgold1.103%;information trails fixedgold in normal and stressed costs.',
        'explanation':'Actual required gold/bond holdings exist outside Base fallback, but published quantity timing gives no incremental advantage over fixed gold. Lower equity/duration exposure and more cash explain risk reduction; this is not a deployment replacement.',
        'asset_attribution':{'ref':ref(INPUT/'development-review.json'),'interpretation':'Normal gold PnL information934/fixed973 CNY;5112601579/Base2650/fixed2099. Relative fixedgold loss mainly comes from lower bond PnL, with no compensating gold gain.'},
        'regime_attribution':{'ref':ref(INPUT/'development-review.json'),'interpretation':'Information ordinary partial2021-7.24%,2022-0.45%,2023+9.97%;fixedgold-6.93%,-0.034%,+10.37%. Fixedgold exceeds information in each year;2023 information also trails Base12.22%.'},
        'bad_windows':{'ref':ref(INPUT/'development-review.json'),'interpretation':'Worst20-day ordinary active sum-1.531% versusBase Jun7-Jul4,2022;-.966% versusfixedgold Feb10-Mar9,2022. Descriptive path attribution only.'},
        'concentration':{'ref':ref(OUT/'financial-readback.json'),'interpretation':'Normal information mean gold5.79%,bond49.24%,China13.71%;fixedgold7.85%,55.00%,13.71%;Base bond66.89%,China16.98%. Cash and beta differ despite the exante cap.'},
        'control_findings':{'ref':ref(OUT/'financial-readback.json'),'interpretation':'Bothroles/costs buy and hold both required carriers on mechanism execution dates. Fixed control deletes quantity sign without common-risk contamination, and beats information under both costs. Independent609-date target/clock and42-table readback passed.'},
        'information_clock':'Retained monthly stocks known by23:59,latest-month difference,20session reads,62day freshness,individualBase63cov cap,T+1. Stock difference is not net buying. Immutable first vintage and opening depth remain unqualified.',
        'failure_boundary':'Stop exact A205 development;no full-window candidate return,signflip,capital increase,tenor/sleeve/frequency retuning or future confirmation. Source68-73 failures and original budget deductions remain.',
        'next_action':'Search a materially different source-ready mechanism after precise central history review; any new plan/attempt/request needs bounded same-ledger revision under the existing continuous authorization.',
        'learning_refs':[bundle]})
    ledger.reflect(reflection);after=ledger.status()['state']
    for key in ['used','exposures','confirmations','rounds','versions','active_version']:assert before['state'][key]==after[key]
    for key,trial in before['state']['trials'].items():
        excluded={'reflection','reflections'} if key==TRIAL else set()
        assert {k:v for k,v in trial.items() if k not in excluded}=={k:v for k,v in after['trials'][key].items() if k not in excluded}
    summary={'evidence_ref':bundle,'financial_readback':financial,'state_preservation_checked':True,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-gold-quantity-review.json';write_json(path,summary)
    obj=store.stage_object(path);store.register_objects([obj]);assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'evidence_ref':bundle,'members_verified':sum(x['members'] for x in verified),
        'native_accounts':len(validations),'tables':42,'independent_targets':target_checks,'participation':participation,
        'mean_cash_weights':cash,'handoff':summary['handoff']},ensure_ascii=False))


def final_checks():
    out=ROOT/'artifacts/aer-gold-quantity-final-checks-v1';assert not out.exists()
    names=PROJECT+['reports/aer-gold-quantity-review.json']
    status=subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True)
    assert sorted(line[3:] for line in status.splitlines())==sorted(names)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);handoff=ledger.handoff(compact=True)
    assert handoff['ledger_sha256']==read_json(ROOT/'reports/aer-gold-quantity-review.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    out.mkdir();checks=project_copy(out/'project',names)
    write_json(out/'validation.json',{'files':checks,'git_diff_check':'passed','handoff':handoff,'temporary_directories_created':False})
    store=CentralStore();bundle=store.freeze_tree(out)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():assert store.resolve(obj['sha256']).read_bytes()==(out/rel).read_bytes()
    print(json.dumps({'final_checks_bundle':bundle,'project_files':len(checks)},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--final-checks',action='store_true');args=parser.parse_args()
    (final_checks if args.final_checks else main)()
