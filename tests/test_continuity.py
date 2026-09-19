from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.execution import compute, evaluate, request_for, complete_evaluation, run_trial
from quant_research.continuity.ledger import ResearchLedger
from quant_research.continuity.learning import sync_learning
from quant_research.core.experiment import EvidenceError


PROVIDER = Path(__file__).resolve().parents[1]/'examples/continuous_provider.py'


def setup_case(root, *, start='2024-01-02', periods=100, qualification=True, min_sessions=30, unlimited=False):
    root.mkdir(parents=True, exist_ok=True)
    days = pd.bdate_range(start, periods=periods)
    x = np.arange(periods)
    frame = pd.DataFrame({'BASE':10*np.cumprod(1+.0002+.01*np.sin(x)),
        'ALPHA':10*np.cumprod(1+.001+.002*np.sin(x)),
        'RISK':10*np.cumprod(1+.003+.06*np.sin(x))}, index=days)
    frame.to_csv(root/'prices.csv')
    provider = {'entrypoint':{'path':str(PROVIDER),'sha256':file_hash(PROVIDER)},
                'function':'prepare', 'dependencies':[], 'config':{'instrument':'BASE'}}
    mandate = {'lane':'trend_following', 'objective':'engineering rehearsal only', 'purpose':'engineering_fixture',
        'target':'research_champion','benchmarks':{'research_champion':provider},
        'constraints':{'assets':['ETF'], 'holding_sessions':[1,100], 'max_gross':1., 'tushare_points':8000},
        'execution':{'initial_cash':50000.,'cost_multiple':1.,'stress_cost_multiple':4.,
            'delay_sessions':1,'stress_delay_sessions':2,'description':'synthetic ETF whole lots'},
        'criteria':{'min_annual_return_gap':.01,'min_sharpe_gap':.1,'max_volatility_increment':0.,
            'max_drawdown_increment':0.,'min_stress_return_gap':0.},
        'statistics':{'block_sessions':5,'bootstrap_draws':200,'min_sessions':min_sessions,'max_confirmations':2,'alpha':.05},
        'budget':{'trials':20,'attempts':30,'seconds':1000,'data_calls':10,'storage_bytes':100000000},
        'history_note':'Known published history imported; unrecorded old attempts unknown'}
    if unlimited: mandate['budget'] = dict.fromkeys(mandate['budget'])
    if qualification: mandate['qualification'] = {**deepcopy(provider),'function':'qualify','config':{}}
    ledger = ResearchLedger(root/'lane.sqlite', workspace=root); ledger.create(mandate)
    ledger.direction(direction())
    ledger.decide({'mode':'focused','direction_id':'D1','reason':'test first falsifier','next_action':'register'})
    return ledger, mandate, {'start':str(days[0].date()),'end':str(days[-1].date())}


def direction(key='D1'):
    return {'direction_id':key,'mechanism':'independent synthetic mechanism '+key,'difference':'new mechanism with a falsifier',
        'scope':{'assets':['ETF'],'holding_sessions':20,'max_gross':1.,'tushare_points':5000},
        'data_status':'available','first_falsifier':'same risk and cost comparison','priority_reason':'cheap distinguishing test',
        'memory_query':'volatility','memory_application':'retain failed-window boundary; test a different fixture mechanism'}


def trial(ledger, dates, key='T1', instrument='ALPHA', kind='replay'):
    state = ledger.status()['state']; m = ledger.mandate(state)
    result = {'trial_id':key,'direction_id':'D1','kind':kind,'window':dates,
        'expected':'lower-risk excess return','falsifier':'no excess after costs','memory_application':'fixture scoped only',
        'resources':{'seconds':30,'data_calls':0,'storage_bytes':10000000},
        'data_refs':[{'path':'prices.csv','sha256':file_hash(ledger.workspace/'prices.csv')}],
        'candidate':{**deepcopy(m['benchmarks']['research_champion']),'config':{'instrument':instrument}},
        'experiment':{'item_id':key,'lane':'trend_following','round_number':state['last_round']+1,
            'mechanism':'fixture mechanism '+key,'hypothesis':'fixture candidate reduces risk','falsifier':'cost removes excess',
            'formula':'fixture '+instrument+' '+key,'formula_key':'trend_following:fixture:'+key,'sources':['fixture'],
            'timing':'prior decision next open','universe':'synthetic ETF','comparison':'frozen research champion',
            'historical_delta':'new synthetic fixture','holding_sessions':20,'minimum_effect':.01,
            'max_volatility_increment':0.,'max_drawdown_increment':0.,'evidence_stage':'confirmatory' if kind=='confirmation' else 'exploratory'}}
    if kind == 'diagnostic':
        result.pop('candidate'); result.pop('experiment')
    return result


def reflection(key='T1'):
    return {'trial_id':key,'observed':'read fixed comparisons','explanation':'economic interpretation of fixture',
        'next_action':'converge or expand','memory_application':'preserve prior failure scope','failure_boundary':'only this fixture'}


def replay_local(ledger, t):
    ledger.plan(t); lease = ledger.claim(t['trial_id'],owner='tester')
    request = request_for(ledger.status()['state'],t['trial_id'],ledger.workspace)
    root = ledger.path.parent/'runs'/t['trial_id']; compute(request,root,ledger.workspace)
    receipt = complete_evaluation(ledger,lease['token'],root,usage={'seconds':1,'data_calls':0,'storage_bytes':1000},reflection=reflection(t['trial_id']))
    return request, root, receipt['state']['trials'][t['trial_id']]['outcome']


def test_negative_convergence_expands_and_restart_keeps_memory(tmp_path):
    ledger,_,dates=setup_case(tmp_path)
    _,_,outcome=replay_local(ledger,trial(ledger,dates,instrument='RISK'))
    assert outcome['status']=='not_better'
    ledger.converge({'direction_id':'D1','verdict':'negative','reason':'risk explains apparent win',
        'failure_boundary':'fixture high-risk sleeve','reopen_condition':'new economic exposure','next_action':'broad hypotheses'})
    restarted=ResearchLedger(ledger.path,workspace=tmp_path)
    assert restarted.handoff()['mode']=='broad_search'
    restarted.direction(direction('D2'))
    assert restarted.handoff()['directions']['D2']['local_lessons'][0]['outcome']['status']=='not_better'
    assert restarted.handoff()['new_trials']==1
    assert restarted.handoff()['next_round']==44


def test_scope_and_fixed_runtime_are_enforced(tmp_path,monkeypatch):
    ledger,_,dates=setup_case(tmp_path)
    bad=direction('D2');bad['scope']['assets']=['futures']
    with pytest.raises(EvidenceError,match='assets'):ledger.direction(bad)
    bad=direction('D2');bad['scope']['tushare_points']=9000
    with pytest.raises(EvidenceError,match='permission'):ledger.direction(bad)
    t=trial(ledger,dates);ledger.plan(t)
    monkeypatch.setattr('quant_research.continuity.ledger.runtime_identity',lambda:{'changed':'yes'})
    with pytest.raises(EvidenceError,match='runtime changed'):ledger.claim('T1',owner='agent')


def test_insufficient_diagnostic_can_expand_without_negative_label_or_budget_reset(tmp_path):
    ledger,_,dates=setup_case(tmp_path)
    t=trial(ledger,dates,kind='diagnostic');t['diagnostic_question']='adequate effective sample?'
    ledger.plan(t);token=ledger.claim('T1',owner='tester')['token']
    evidence=tmp_path/'gate.json';write_json(evidence,{'status':'insufficient_effective_sample','power':.02})
    ledger.finish(token,outcome={'finding':read_json(evidence),'evidence_refs':[{'path':str(evidence),'sha256':file_hash(evidence)}]},
        usage={'seconds':2,'data_calls':0,'storage_bytes':100},reflection=reflection())
    payload={'direction_id':'D1','verdict':'negative','reason':'insufficient power','failure_boundary':'development only',
        'reopen_condition':'independent qualified sample','next_action':'new economic mechanism'}
    with pytest.raises(EvidenceError,match='not negative strategy evidence'):ledger.converge(payload)
    before=ledger.status()['state']
    ledger.converge({**payload,'verdict':'inconclusive'})
    restored=ResearchLedger(ledger.path,workspace=tmp_path)
    assert restored.status()['state']['used']==before['used']
    assert restored.status()['state']['last_round']==before['last_round']
    assert restored.handoff()['directions']['D1']['status']=='converged_inconclusive'
    restored.direction(direction('D2'))
    restored.decide({'mode':'focused','direction_id':'D2','reason':'new mechanism','next_action':'register'})
    assert restored.status()['state']['trials']['T1']['outcome']['finding']['status']=='insufficient_effective_sample'


def test_lease_fencing_budget_and_transaction_rollback(tmp_path,monkeypatch):
    ledger,_,dates=setup_case(tmp_path);ledger.plan(trial(ledger,dates))
    first=ledger.claim('T1',owner='one')
    with pytest.raises(EvidenceError,match='another owner'):ledger.claim('T1',owner='two')
    now=datetime.now(timezone.utc)+timedelta(minutes=3)
    monkeypatch.setattr('quant_research.continuity.ledger.utcnow',lambda:now)
    second=ledger.claim('T1',owner='two')
    assert first['token']!=second['token']
    with pytest.raises(EvidenceError,match='stale'):ledger.heartbeat(first['token'])
    assert ledger.status()['state']['used']['trials']==1
    assert ledger.status()['state']['used']['attempts']==2
    assert ledger.status()['state']['used']['seconds']==60
    before=ledger.status()['sha256']
    with pytest.raises(RuntimeError):
        with ledger._transaction() as con:
            con.execute("INSERT INTO events VALUES (999,'bad','bad')")
            raise RuntimeError('crash before commit')
    assert ledger.status()['sha256']==before


def test_forged_metrics_changed_books_and_absent_qualification_fail(tmp_path):
    ledger,_,dates=setup_case(tmp_path,qualification=False)
    request,root,result=replay_local(ledger,trial(ledger,dates))
    assert result['status']=='blocked_qualification'
    write_json(root/'evaluation.json',{'status':'review_ready','annual_return_gap':1000})
    assert evaluate(request,root,tmp_path)['status']=='blocked_qualification'
    ref=read_json(root/'accounts.json')['accounts']['candidate:normal']
    path=root/'accounts'/ref['account_id']/'daily_equity.parquet';path.write_bytes(b'corrupt')
    with pytest.raises(EvidenceError,match='corrupted'):evaluate(request,root,tmp_path)


def test_positive_candidate_future_confirmation_no_peeking_and_global_limit(tmp_path,monkeypatch):
    ledger,_,dates=setup_case(tmp_path)
    _,_,outcome=replay_local(ledger,trial(ledger,dates))
    assert outcome['status']=='promising'
    ledger.converge({'direction_id':'D1','verdict':'positive','candidate_trial':'T1','reason':'fixed exploratory gate passed',
        'failure_boundary':'fixture only','reopen_condition':'new data','next_action':'freeze confirmation'})
    t=trial(ledger,dates,key='C1',kind='confirmation')
    parent=ledger.status()['state']['trials']['T1']
    t['experiment']={**parent['experiment'],'item_id':'C1','round_number':44,'evidence_stage':'confirmatory'}
    contract=tmp_path/'data-contract.json';write_json(contract,{'columns':['BASE','ALPHA','RISK'],'source':'fixture'})
    t['data_refs']=[];t['data_contract_ref']={'path':str(contract),'sha256':file_hash(contract)}
    with pytest.raises(EvidenceError,match='future window'):ledger.plan(t)
    future_start=pd.bdate_range(datetime.now(timezone.utc).date()+timedelta(days=2),periods=1)[0]
    t['window']={'start':str(future_start.date()),'end':str((future_start+pd.offsets.BDay(99)).date())}
    ledger.plan(t)
    with pytest.raises(EvidenceError,match='not ended'):ledger.claim('C1',owner='agent')
    assert ledger.handoff()['confirmations_used']==1
    ledger.expose({'window':t['window'],'reason':'external inspection reported','evidence_refs':[t['data_contract_ref']]})
    monkeypatch.setattr('quant_research.continuity.ledger.utcnow',lambda:datetime.combine(pd.Timestamp(t['window']['end']).date()+timedelta(days=1),datetime.min.time(),timezone.utc))
    with pytest.raises(EvidenceError,match='paused'):ledger.claim('C1',owner='agent')


def test_learning_prior_prediction_and_subprocess_execution(tmp_path):
    ledger,_,dates=setup_case(tmp_path)
    t=trial(ledger,dates);t['prediction_criteria']=[{'metric':'annual_return_gap','operator':'>=','threshold':10.}]
    ledger.plan(t);sync_learning(ledger,'T1')
    result=run_trial(ledger,'T1')
    assert result['outcome']['status']=='promising'
    assert 'directions' not in result['handoff'] and 'last_outcomes' not in result['handoff']
    assert result['handoff']['ledger_sha256'] == ledger.status()['sha256']
    assert ledger.handoff()['last_outcomes'][0]['reflection']['pending']
    with pytest.raises(EvidenceError,match='reflection'):ledger.plan(trial(ledger,dates,key='T2',instrument='RISK'))
    learned=sync_learning(ledger,'T1')
    assert learned['claims'][0]['status']=='refuted'
    assert sync_learning(ledger,'T1')==learned
    ledger.reflect(reflection())
    cli=subprocess.run([sys.executable,'-m','quant_research.cli','research','handoff','--ledger',str(ledger.path),
        '--workspace',str(tmp_path)],capture_output=True,text=True,encoding='utf-8',check=True)
    assert json.loads(cli.stdout)['new_trials']==1


def test_revisions_preserve_trials_rounds_and_legacy_history(tmp_path):
    ledger,mandate,dates=setup_case(tmp_path);t=trial(ledger,dates);ledger.plan(t)
    ledger.abandon({'trial_id':'T1','reason':'diagnostic takes priority','next_action':'revise scope'})
    auth=tmp_path/'authorization.txt';auth.write_text('fixture reviewed revision',encoding='utf-8')
    new=deepcopy(mandate);new['objective']='revised bounded task'
    ledger.revise({'mandate':new,'reason':'reviewed task change','authorization_ref':{'path':str(auth),'sha256':file_hash(auth)}})
    h=ledger.handoff();assert h['new_trials']==1 and h['next_round']==44 and h['known_legacy_trials']==15
    assert not h['history_complete']
    with pytest.raises(EvidenceError,match='already exists'):ledger.create(new)


def test_budget_failure_is_not_negative_evidence(tmp_path):
    ledger,_,dates=setup_case(tmp_path);t=trial(ledger,dates);t['resources']['seconds']=1001
    with pytest.raises(EvidenceError,match='budget exhausted'):ledger.plan(t)
    assert ledger.handoff()['mode']=='paused'
    ledger.decide({'mode':'focused','direction_id':'D1','reason':'reduce requested resources','next_action':'bounded run'})
    t['resources']['seconds']=.001;ledger.plan(t)
    run_trial(ledger,'T1')
    s=ledger.status()['state']
    assert s['trials']['T1']['status']=='blocked' and s['mode']=='paused'
    assert s['trials']['T1']['outcome']['status']=='infrastructure_failure'


def test_confirmation_complete_is_fixture_only_and_once(tmp_path,monkeypatch):
    ledger,_,dates=setup_case(tmp_path)
    replay_local(ledger,trial(ledger,dates))
    ledger.converge({'direction_id':'D1','verdict':'positive','candidate_trial':'T1','reason':'qualified exploratory fixture',
        'failure_boundary':'fixture only','reopen_condition':'new mechanism','next_action':'confirm'})
    parent=ledger.status()['state']['trials']['T1']
    future=pd.bdate_range(datetime.now(timezone.utc).date()+timedelta(days=2),periods=100)
    contract=tmp_path/'source-contract.json';write_json(contract,{'source':'synthetic','columns':['BASE','ALPHA','RISK']})
    t=trial(ledger,{'start':str(future[0].date()),'end':str(future[-1].date())},key='C1',kind='confirmation')
    t['data_refs']=[];t['data_contract_ref']={'path':str(contract),'sha256':file_hash(contract)}
    t['experiment']={**parent['experiment'],'item_id':'C1','round_number':44,'evidence_stage':'confirmatory'}
    ledger.plan(t)
    assert ledger.handoff()['mode']=='waiting_observation'
    monkeypatch.setattr('quant_research.continuity.ledger.utcnow',lambda:datetime.combine(future[-1].date()+timedelta(days=1),datetime.min.time(),timezone.utc))
    frame=pd.read_csv(tmp_path/'prices.csv',index_col=0);frame.index=future;frame.to_csv(tmp_path/'future.csv')
    sealing={'trial_id':'C1','data_refs':[{'path':'future.csv','sha256':file_hash(tmp_path/'future.csv')}]}
    ledger.seal_data(sealing)
    with pytest.raises(EvidenceError,match='exactly once'):ledger.seal_data(sealing)
    lease=ledger.claim('C1',owner='fixture-clock');request=request_for(ledger.status()['state'],'C1',tmp_path)
    root=tmp_path/'confirm';compute(request,root,tmp_path)
    receipt=complete_evaluation(ledger,lease['token'],root,usage={'seconds':1,'data_calls':0,'storage_bytes':1000},reflection=reflection('C1'))
    assert receipt['state']['mode']=='fixture_passed'
    assert not receipt['state']['trials']['C1']['outcome']['deployment_allowed']
    with pytest.raises(EvidenceError,match='terminal'):ledger.claim('C1',owner='again')


def test_recover_after_real_process_crash_and_ledger_integrity(tmp_path):
    ledger,_,_=setup_case(tmp_path)
    before=ledger.status()['sha256']
    script="import sqlite3,os,sys; c=sqlite3.connect(sys.argv[1]); c.execute('BEGIN IMMEDIATE'); c.execute(\"INSERT INTO events VALUES (999,'partial','bad')\"); os._exit(9)"
    child=subprocess.run([sys.executable,'-c',script,str(ledger.path)])
    assert child.returncode==9 and ledger.status()['sha256']==before
    with sqlite3.connect(ledger.path) as con:
        con.execute("UPDATE events SET body=replace(body,'engineering rehearsal only','tampered') WHERE seq=1")
    with pytest.raises(EvidenceError,match='chain changed'):ledger.status()


def test_source_failure_cannot_be_closed_as_strategy_loss(tmp_path):
    ledger,_,dates=setup_case(tmp_path);ledger.plan(trial(ledger,dates));lease=ledger.claim('T1',owner='tester')
    ledger.fail(lease['token'],kind='data',reason='missing first-publication history')
    ledger.reflect(reflection())
    with pytest.raises(EvidenceError,match='not negative strategy'):
        ledger.converge({'direction_id':'D1','verdict':'negative','reason':'data absent','failure_boundary':'unknown',
            'reopen_condition':'backfill','next_action':'broad search'})


def test_wrong_base_changed_provider_and_renamed_local_trial_rejected(tmp_path):
    ledger,_,dates=setup_case(tmp_path)
    request,root,_=replay_local(ledger,trial(ledger,dates))
    bundle=read_json(root/'accounts.json');bundle['accounts']['research_champion:normal']=bundle['accounts']['candidate:normal']
    write_json(root/'accounts.json',bundle)
    with pytest.raises(EvidenceError,match='frozen strategy/Base'):evaluate(request,root,tmp_path)
    second=trial(ledger,dates,key='T2',instrument='RISK')
    second['experiment']['formula_key']='trend_following:fixture:T1'
    with pytest.raises(EvidenceError,match='local formula already'):ledger.plan(second)
    changed=deepcopy(request);changed['mandate']['benchmarks']['research_champion']['entrypoint']['sha256']='0'*64
    with pytest.raises(EvidenceError,match='frozen mandate changed'):evaluate(changed,root,tmp_path)


def test_insufficient_sample_is_inconclusive_and_not_negative(tmp_path):
    ledger,_,dates=setup_case(tmp_path,min_sessions=150)
    _,_,outcome=replay_local(ledger,trial(ledger,dates))
    assert outcome['status']=='inconclusive'
    with pytest.raises(EvidenceError,match='not negative strategy'):
        ledger.converge({'direction_id':'D1','verdict':'negative','reason':'too little data','failure_boundary':'unknown',
            'reopen_condition':'more data','next_action':'wait'})


def test_explicit_infrastructure_repair_keeps_economic_round(tmp_path):
    ledger,_,dates=setup_case(tmp_path);original=trial(ledger,dates);ledger.plan(original)
    lease=ledger.claim('T1',owner='tester');ledger.fail(lease['token'],kind='implementation',reason='provider bug')
    ledger.reflect(reflection())
    ledger.decide({'mode':'focused','direction_id':'D1','reason':'repair implementation','next_action':'register repaired attempt'})
    repaired={**deepcopy(original),'trial_id':'fixed','experiment':{**original['experiment'],'item_id':'fixed'},
        'repair_of':'T1','repair_reason':'verified provider correction','repair_refs':original['data_refs']}
    ledger.plan(repaired)
    assert ledger.status()['state']['last_round']==43
    assert ledger.status()['state']['used']['trials']==2


def test_external_history_updates_round_and_blocks_hidden_repeat(tmp_path):
    ledger,_,dates=setup_case(tmp_path)
    payload={'last_round':50,'reason':'legacy research advanced','evidence_refs':[{'path':'prices.csv','sha256':file_hash(tmp_path/'prices.csv')}],
        'attempts':[{'attempt_id':'external-1','observed_at':datetime.now(timezone.utc).isoformat(),
            'formula_key':'external:key','formula':'external formula','window':dates,'outcome':'reported negative',
            'usage':{'seconds':1,'data_calls':0,'storage_bytes':0}}]}
    ledger.import_history(payload)
    assert ledger.handoff()['next_round']==51 and ledger.status()['state']['used']['trials']==1
    t=trial(ledger,dates);t['experiment']['formula']='external formula'
    with pytest.raises(EvidenceError,match='external formula already'):ledger.plan(t)
    with pytest.raises(EvidenceError,match='already recorded'):ledger.import_history(payload)


@pytest.mark.parametrize('unlimited', [False, True])
def test_abandoned_confirmations_consume_global_budget(tmp_path, unlimited):
    ledger,_,dates=setup_case(tmp_path, unlimited=unlimited);replay_local(ledger,trial(ledger,dates))
    parent=ledger.status()['state']['trials']['T1']
    contract=tmp_path/'contract.json';write_json(contract,{'source':'fixture future input'})
    for i in range(3):
        ledger.converge({'direction_id':'D1','verdict':'positive','candidate_trial':'T1','reason':'fixed exploratory candidate',
            'failure_boundary':'fixture only','reopen_condition':'future evidence','next_action':'register confirmation'})
        start=datetime.now(timezone.utc).date()+timedelta(days=30+200*i)
        t=trial(ledger,{'start':str(start),'end':str(start+timedelta(days=100))},key='C'+str(i),kind='confirmation')
        t['data_refs']=[];t['data_contract_ref']={'path':str(contract),'sha256':file_hash(contract)}
        t['experiment']={**parent['experiment'],'item_id':t['trial_id'],'round_number':ledger.handoff()['next_round'],'evidence_stage':'confirmatory'}
        if i < 2:
            ledger.plan(t);ledger.abandon({'trial_id':t['trial_id'],'reason':'fixture abandoned without observing','next_action':'new fixed window'})
        else:
            with pytest.raises(EvidenceError,match='budget exhausted'):ledger.plan(t)
    assert ledger.handoff()['confirmations_used']==2 and ledger.handoff()['mode']=='paused'
