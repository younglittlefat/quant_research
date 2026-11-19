"""Timing projections must conserve real wall time and never authorize account reuse."""
from copy import deepcopy
from types import SimpleNamespace
import json

from quant_research.adapters.research_efficiency import summarize, previous_hotspot
from quant_research.adapters.storage import file_hash
from quant_research_signal_runtime import batch_performance, workflow, aer_deployed


def test_clock_overlap_unfinished_failed_and_after_finish(tmp_path):
    def at(n):
        return f'2026-11-19T00:00:{n:02d}+00:00'
    def finished(stage, a, b, **fields):
        return dict(event='finished', phase=stage, started_at=at(a), finished_at=at(b), **fields)
    rows = [dict(event='task_started', at=at(1)), dict(event='task_finished', at=at(31)),
            finished('public_closeout_command',0,23), finished('evidence_collect',3,9),
            finished('prearchive_verify',7,11,status='failed'), finished('user_wait',21,26),
            finished('undefined_manual_label',25,29), finished('closeout_finalize',31,34),
            dict(event='started', phase='account', started_at=at(28), span_id='interrupted')]
    path=tmp_path/'clock.jsonl'
    path.write_text('\n'.join(json.dumps(dict(r,lane='trend',run_id='r')) for r in rows))
    s=summarize([path]); row=s['overview'][0]; w=row['wall_breakdown']
    assert w['seconds']==30 and w['by_category_seconds']=={'machine':22, 'user_wait':3,'unclassified':5}
    assert sum(w['exclusive_machine_stages'].values())==22
    assert w['exclusive_machine_stages']['overlapping_machine_stages']==2
    assert row['observed_elapsed_seconds']==30 and row['post_clock_machine_seconds']==3
    assert w['failed_or_rework_overlap_seconds']==4
    assert s['incomplete'][0]['reason']=='unclosed_span'
    assert summarize([path])['overview']==s['overview']


def test_forecast_and_two_real_candidate_observations(tmp_path):
    mandate={'execution':dict(cost_multiple=1,stress_cost_multiple=2,delay_sessions=1,stress_delay_sessions=2)}
    manifest={'items':{},'windows':{},'target':'deployed','source_release':{'commit':'ABC'}}
    cfg={'items':{},'account_cache':'shared-cache'}
    for i in range(5):
        item=f'C{i}'
        cohorts={f'year-{j}':{} for j in range(8)}
        decl={'cohorts':cohorts,'scope':{'initial_cash':100000},
              'deployed_base':{'schema':'trend_deployed_base_v1','manifest_ref':{'sha256':'base'}}}
        cfg['items'][item]={'provider_input':decl,'provider_module':'quant_research_signal_runtime.trend_provider'}
        manifest['items'][item]={'providers':{c:{'candidate':{},'deployed':{}} for c in cohorts}}
        manifest['windows'].update({c: {'window':c} for c in cohorts})
    w=batch_performance.workload(cfg,manifest,mandate)
    assert (w['base_role_visits'],w['estimated_unique_base_accounts'],w['native_role_visits'])==(120,24,240)
    assert w['release_commit']=='ABC'
    amended=deepcopy(cfg)
    amended['items']['C4']['provider_input']['scope']['initial_cash']=200000
    assert batch_performance.workload(amended,manifest,mandate)['estimated_unique_base_accounts']==48
    timer=batch_performance.journal({'run_id':'r','lane':'trend'},tmp_path)
    timer.event('batch_expectation',plan_sha256='p',workload=w)
    def visit(item, aid, origin, checkpoint=False):
        result={'status':'completed','accounts':{'deployed:normal':{'account_id':aid,'cache_origin':origin}}}
        batch_performance.observe_candidate(timer,'p','deployed',(item,'year-0'),[result],
                                            {'role_preparation':2.,'campaign_and_worker_finish':5.},checkpoint,3)
    visit('C0','account','computed'); visit('C1','account','shared')
    good=batch_performance.report(timer)
    assert good['first_two']==['C0','C1'] and not good['warnings']
    assert good['candidates']['C1']['account_days']==3
    visit('C1','account','computed',True)
    assert not batch_performance.report(timer)['warnings']
    visit('C1','account','computed');visit('C2','another','computed')
    assert [w['reason'] for w in batch_performance.report(timer)['warnings']]==['shared_base_recomputed','base_address_changed']
    assert summarize([timer.path])['candidate_checkpoints'][0]==batch_performance.report(timer)


def test_previous_round_uses_verified_receipt(tmp_path):
    p=tmp_path/'receipt.json'
    wall={'exclusive_machine_stages':{'batch_dispatch':2.5},'largest_machine_stage':'batch_dispatch'}
    p.write_text(json.dumps({'final_timing':{'overview':[{'run_id':'old','lane':'a','wall_breakdown':wall}]}}))
    previous={'lane':'a','run_id':'old','closeout_ref':{'path':str(p),'sha256':file_hash(p)}}
    assert previous_hotspot(previous,'a',tmp_path)['stage_seconds']==2.5
    assert previous_hotspot(previous,'b',tmp_path) is None
    p.write_text('{}')
    assert previous_hotspot(previous,'a',tmp_path)['status']=='previous_timing_unavailable'


def test_base_stream_action_measures_original_entry_and_reuse(tmp_path,monkeypatch):
    from quant_research_signal_runtime.batch_inputs import operations
    lane='adaptive_etf_rotation'
    ledger=SimpleNamespace(workspace=tmp_path,central_lane=lane)
    root=tmp_path/'artifacts/research-sessions/task';root.mkdir(parents=True)
    monkeypatch.setattr(workflow,'task',lambda *_:{'status':'active','lane':lane})
    ref={'path':'base','sha256':'a'*64}
    calls=[]
    def create(**kwargs):
        calls.append(kwargs);return ref
    monkeypatch.setattr(aer_deployed,'freeze_base',create)
    monkeypatch.setattr(aer_deployed,'load_base',lambda ref,workspace:calls.append(ref))
    p=tmp_path/'inputs.json'
    def run(config,**kwargs):
        p.write_text(json.dumps(config));return operations()['batch-base-stream'](
            ledger,run_id='task',input_ref={'path':str(p),'sha256':file_hash(p)},**kwargs)
    spec=dict(dates=['2026-01-01'],calendar_ref={},source_ref={},validation_ref={})
    assert run(spec,destination=str(tmp_path/'out'))['stream_mode']=='cold'
    assert calls[0]['dates']==spec['dates']
    assert run({'native_base_ref':ref})['stream_mode']=='validated_reuse'
    assert calls[1]==ref
    s=summarize([root/'machine.jsonl'])
    assert [r['counters']['stream_mode'] for r in s['attempts']]==['cold','validated_reuse']
