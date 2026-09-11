"""Read back source60-64 evidence and append one administrative review."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-treasury-auction-review-v1'
DEVELOPMENT=ROOT/'artifacts/aer-treasury-auction-development-v1'
KEY='adaptive_etf_rotation/treasury-auction-v24'


def targets_review(store):
    design=read_json(DEVELOPMENT/'design.json');providers=design['providers']
    for role,provider in providers.items():
        for obj in [provider['entrypoint']]+provider.get('dependencies',[]):
            assert file_hash(Path(obj['path']))==obj['sha256']
            store.resolve(obj['sha256'])
    config=providers['information']['config']
    for key in ['risk_returns_ref','observed_ref','auction_queries_ref']:
        obj=config[key];assert file_hash(Path(obj['path']))==obj['sha256'];store.resolve(obj['sha256'])
    def panel(path,index='trade_date'):
        data=pd.read_parquet(path);data[index]=pd.to_datetime(data[index]);return data.set_index(index)
    b=panel(DEVELOPMENT/'targets-deployed.parquet')
    targets={role:panel(DEVELOPMENT/f'targets-{role}.parquet') for role in ['information','fixed_weekday']}
    returns=panel(config['risk_returns_ref']['path']).reindex(columns=b.columns)
    observed=panel(config['observed_ref']['path']).reindex(columns=b.columns)
    queries=pd.DataFrame(read_json(config['auction_queries_ref']['path']))
    queries.formation_date=pd.to_datetime(queries.formation_date);queries=queries.set_index('formation_date')
    receipt=panel(DEVELOPMENT/'receipt-information.parquet','formation_date')
    assert len(b)==609 and not read_json(DEVELOPMENT/'accounts.json')
    result=read_json(DEVELOPMENT/'result.json')
    assert result['stop_stage']=='target_activity' and result['development_accounts']==0 and not result['gates']
    assert not read_json(DEVELOPMENT/'development-metrics.json') and not (DEVELOPMENT/'run').exists()
    checks=[]
    for date,row in b.iterrows():
        q=queries.loc[date];risk=returns.loc[:date].tail(63);seen=observed.loc[:date].tail(63)
        eligible=(bool(q['known']) and len(risk)==63 and np.isfinite(risk.to_numpy()).all()
            and seen.index.equals(risk.index) and not seen['511260.SH'].isna().any() and bool(seen['511260.SH'].all()))
        assert bool(receipt.loc[date,'warmup_base_fallback'])==(not eligible)
        flags={'information':bool(q['event_ids']) if eligible else False,
            'fixed_weekday':pd.Timestamp(q['event_date']).weekday() in [2,4] if eligible else False}
        for role in targets:
            expected=row.copy()
            if flags[role]:expected['511260.SH']*=.5
            # Actual run has no further risk scaling; independently verify this
            # concrete simplification and its Base upper bound on frozen data.
            if eligible:
                cov=risk.cov().to_numpy();variance=lambda w:float(w.to_numpy()@cov@w.to_numpy())
                assert variance(expected)<=variance(row)+1e-12
                assert receipt.loc[date,role+'_risk_scale']==1.
            pd.testing.assert_series_equal(targets[role].loc[date],expected,rtol=1e-12,atol=1e-12)
            assert bool(receipt.loc[date,role+'_reduction'])==flags[role]
        checks.append({'formation_date':str(date.date()),'source_known':bool(q['known']),'eligible':bool(eligible),**flags})
    threshold=design['mandate']['criteria']['minimum_weight_gap'];activity={}
    for role,other in [('deployed',b),('fixed_weekday',targets['fixed_weekday'])]:
        active=targets['information']-other;sample=active.iloc[::20];changed=[]
        previous=np.zeros(len(b.columns))
        for date,row in sample.iterrows():
            values=row.to_numpy();flag=bool(np.abs(values-previous).sum()>threshold and np.abs(values).sum()>threshold)
            changed.append({'formation_date':str(date.date()),'l1_gap':float(np.abs(values).sum()),'qualifying_intervention':flag});previous=values
        activity[role]={'interventions':sum(x['qualifying_intervention'] for x in changed),
            'target_active_days':int(active.abs().sum(axis=1).gt(threshold).sum()),'sampled_formations':changed}
        for key in ['interventions','target_active_days']:assert activity[role][key]==result['target_activity'][role][key]
    summary={'development_days':609,'base_bond_positive_days':int(b['511260.SH'].gt(0).sum()),
        'source_unknown_days':int((~receipt.source_known).sum()),'fallback_days':int(receipt.warmup_base_fallback.sum()),
        'eligible_information_event_flags':int(receipt.information_reduction.sum()),
        'eligible_fixed_weekday_flags':int(receipt.fixed_weekday_reduction.sum()),
        'mean_bond_target':{role:float(frame['511260.SH'].mean()) for role,frame in {'deployed':b,**targets}.items()},
        'target_formula_and_risk_checks_equal':True,'additional_risk_scaling_triggered':False,
        'activity':activity,'accounts_executed':0,'candidate_returns':None,
        'scope':'Read-only audit of frozen targets, source availability and original sampled gate; no candidate account, alternate gate, return or forward test.'}
    write_json(OUT/'target-formula-readback.json',checks);write_json(OUT/'target-review.json',summary)
    return summary


def main():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status();h=ledger.handoff(compact=True)
    assert not OUT.exists() and h['new_trials']==64 and h['lease'] is None and not h['pending_trials']
    assert before['sha256']==read_json(ROOT/'reports/aer-treasury-auction-development.json')['handoff']['ledger_sha256']
    assert h['budget_remaining']['trials']==0 and h['work_counts']['plan_classes']=={'engineering':50,'research':14,'legacy_unclassified':0}
    with store.connection() as con,con.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s',('history_review',KEY))
        assert cursor.fetchone() is None
    OUT.mkdir();write_json(OUT/'lane-before.json',before)
    bundles=[]
    for name in ['aer-treasury-earlier-preparation-v1','aer-treasury-calendar-source-v6',
        'aer-treasury-clock-preparation-v1','aer-treasury-clock-startup-v1','aer-treasury-calendar-source-v7',
        'aer-treasury-announced-input-v1','aer-treasury-announced-input-v2','aer-history-v24','aer-treasury-auction-development-v1']:
        root=ROOT/'artifacts'/name;p=root/'artifact_bundle.json';sha=file_hash(p)
        manifest=read_json(store.resolve(sha));assert manifest==read_json(p)
        for rel,obj in manifest['files'].items():
            assert file_hash(root/rel)==obj['sha256']
            assert store.resolve(obj['sha256']).stat().st_size==obj['byte_size']
        bundles.append({'path':str(p),'sha256':sha,'verified_members':len(manifest['files'])})
    source=read_json(ROOT/'artifacts/aer-treasury-announced-input-v2/validation.json')
    assert source['conditional_input_ready'] and source['ordinary_coupon_rows']==441 and not source['parse_errors']
    target=targets_review(store)
    validation={'bundles':bundles,'source_conditionally_ready':True,'original_vintage_qualified':False,'actual_issuance_qualified':False,
        'ordinary_coupon_rows':441,'quarters':21,'target_review':target,'targeted_tests_passed':13,
        'temporary_fixture_directories_created':False,'prior_completed_results_unchanged':True}
    write_json(OUT/'validation.json',validation)
    files=['reports/aer-treasury-auction-review.md','reports/aer-treasury-calendar-earlier.json',
        'reports/aer-treasury-calendar-clock.json','reports/aer-treasury-announced-input.json',
        'reports/aer-treasury-announced-input-repair.json','reports/aer-treasury-auction-development.json',
        'tools/aer_treasury_calendar_earlier.py','tools/aer_treasury_calendar_clock.py','tools/aer_treasury_calendar_input.py',
        'tools/aer_treasury_input_check.py','tools/aer_treasury_input_repair.py','tools/aer_treasury_html.py',
        'tools/aer_treasury_auction_provider.py','tools/aer_treasury_auction_development.py','tools/aer_treasury_auction_review.py',
        'tests/test_aer_treasury_html.py','tests/test_aer_treasury_calendar_input.py','tests/test_aer_treasury_auction_provider.py',
        'docs/adaptive-etf-treasury-input-contract.md','docs/adaptive-etf-treasury-auction-development.md',
        'docs/adaptive-etf-data-ready-continuation.md','docs/agent-handoff.md','docs/development-plan.md','AGENTS.md']
    for name in files:
        destination=OUT/'project'/name;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,destination)
    assert ledger.status()==before
    bundle=store.freeze_tree(OUT)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert file_hash(OUT/rel)==obj['sha256'] and store.resolve(obj['sha256']).stat().st_size==obj['byte_size']
    summary={'schema':1,'lane':'adaptive_etf_rotation','category':'administrative_source_and_development_review',
        'finding':'Source60-63 establish conditional original ordinary-coupon input;A204 fails unchanged target activity gate at2/3sampledinterventions,zeroaccountsandN/Areturns.',
        'source_bundles':bundles,'review_bundle':bundle,'source_conditionally_ready':True,'source_original_vintage_qualified':False,
        'actual_issuance_qualified':False,'ordinary_coupon_rows':441,'quarters':21,'development_accounts':0,'candidate_returns':None,
        'new_economic_directions':1,'prior_ledger_sha256':before['sha256'],'remaining_plan_capacity':0,
        'remaining_engineering_plan_capacity':0,'next_economic_round':205,'deployment_allowed':False}
    revision=store.seed('history_review',KEY,summary)
    ledger.decide({'mode':'broad_search','reason':'60—63号完成441行普通附息公告条件输入；A204按原目标门槛仅2/3次采样干预，0账户、收益N/A。来源首发/实际发行边界及原失败保留。',
        'next_action':'不重跑60—64或调整A204比例/提前天数/星期/抽样相位。按既有持续研究授权寻找独立且先已准入的数据机制；64项计划已用尽，新试验前须依据具体证据在同账本登记有界容量。同lane中心查询串行。',
        'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle]})
    after=ledger.status();a=deepcopy(before['state']);b=deepcopy(after['state'])
    for k in ['mode','next_reason','next_action','resume_condition','notifications']:a.pop(k,None);b.pop(k,None)
    assert a==b,'Administrative review changed research history or resources'
    assert store.get('history_review',KEY)==(summary,revision)
    summary.update(history_review_revision=revision,ledger_sha256=after['sha256'],
        prior_trials_budgets_versions_exposures_confirmations_unchanged=True,handoff=ledger.handoff(compact=True))
    p=ROOT/'reports/aer-treasury-auction-review.json';write_json(p,summary)
    obj=store.stage_object(p);store.register_objects([obj]);assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'review_bundle':bundle,'verified_bundle_count':len(bundles),
        'verified_source_members':sum(x['verified_members'] for x in bundles),
        'ledger_sha256':after['sha256'],'remaining':summary['handoff']['budget_remaining']},ensure_ascii=False))


if __name__=='__main__':main()
