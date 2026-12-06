"""Exact kernels, content reuse, and read-operation boundaries exposed by real workloads."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_components as actual
import trend_components_oracle as oracle
from quant_research_signal_runtime import trend_deployed as runtime
from quant_research.adapters.storage import collection_reuse, content_cache


@pytest.mark.parametrize('period,multiplier', [(3, 1.), (10, 3.5), (25, 2.)])
def test_supertrend_original_oracle_exact(period, multiplier):
    rng = np.random.default_rng(20261115)
    for count in (1, period-1, period, period+1, 80, 360):
        close = 100+np.cumsum(rng.normal(size=count))
        for kind in ('random', 'ties', 'missing'):
            values = close.copy() if kind != 'ties' else np.ones(count)*100
            if kind == 'missing' and count > 10:
                values[5:8] = np.nan
            args = values+1, values-1, values, period, multiplier
            np.testing.assert_array_equal(actual._supertrend(*args), oracle._supertrend(*args))


@pytest.mark.parametrize('period,multiplier', [(10,3.5),(3,1.),(25,2.)])
def test_full_history_comparable_carrier_reuses_the_same_exact_kernel(monkeypatch,period,multiplier):
    from quant_research_signals import trend_comparable
    close=100+np.sin(np.arange(500)/9)*15
    frame=pd.DataFrame({'high':close+1,'low':close-1,'close':close},index=pd.bdate_range('2020-01-01',periods=500))
    component={'params':{'supertrend_period':period,'supertrend_multiplier':multiplier},
               'runtime_config':{'anti_whipsaw':{'confirm_bars_sell':2,'min_hold_bars':3}}}
    accelerated=trend_comparable._supertrend_events(frame,component)
    monkeypatch.setattr(trend_comparable,'_supertrend',oracle._supertrend)
    expected=trend_comparable._supertrend_events(frame,component)
    pd.testing.assert_series_equal(accelerated,expected,check_exact=True)


def test_reuse_binds_content_parameters_date_implementation_and_not_portfolio(monkeypatch):
    dates = pd.bdate_range('2025-01-01', periods=50)
    close = 10+np.sin(np.arange(50)/3)
    frame = pd.DataFrame({'high':close+1, 'low':close-1, 'close':close}, index=dates)
    prepared = runtime.PreparedTrendMarket(('A',), {'A':frame}, 'frozen-source-one')
    component = {'component_id':'test', 'strategy':'supertrend',
                 'params':{'supertrend_period':10, 'supertrend_multiplier':3.5}}
    config = {'production':{'manifest':{'family_mix_config':{'components':[component]}}},
              'scoring':{'momentum_weights':{'20d':1.}}}
    monkeypatch.setattr(runtime, 'effective_config', lambda x:x)
    monkeypatch.setattr(runtime, 'complete_decision', lambda day, portfolio, **kw:
                        (deepcopy(kw['component_signals']), deepcopy(portfolio)))
    day = str(dates[-1].date())
    def run(market=prepared, cfg=config, date=day, portfolio=None, **kw):
        return runtime.decision(date, portfolio or {'cash':100}, quotes=market,
                                symbols=['A'], config=cfg, **kw)
    expected = run()
    with collection_reuse() as scope:
        cache = scope['signal']
        assert run() == expected and (cache.hits,cache.misses) == (0,1)
        assert run(portfolio={'cash':50}) == (expected[0],{'cash':50})
        assert (cache.hits,cache.misses) == (1,1)
        market_cache = scope['market']
        assert (market_cache.hits, market_cache.misses) == (1,1)
        scoring = deepcopy(config)
        scoring['scoring']['momentum_weights'] = {'10d': 1.}
        run(cfg=scoring)
        assert market_cache.misses == 2 and cache.misses == 1
        changed = deepcopy(config)
        changed['production']['manifest']['family_mix_config']['components'][0]['params']['supertrend_period'] = 3
        run(cfg=changed); run(date=str(dates[-2].date())); run(market=replace(prepared,scan_identity='new-source'))
        prepared.frames['A'].iloc[-1,2] += .25
        assert run() == run(scan_component=actual.scan_component)
        assert cache.misses == 5
        hits = cache.hits
        assert run(scan_component=lambda *args:42)[0] == {'test':{'A':42}}
        assert cache.hits == hits
    assert content_cache('signal') is None and not cache.entries


def test_batch_reviews_authenticate_once_and_do_not_reuse_next_operation(tmp_path, monkeypatch):
    from quant_research.continuity import session, delivery
    calls = {'status':0, 'inspect':[], 'build':[]}
    def status():
        calls['status'] += 1
        return {'state':{'revision':calls['status']}}
    ledger = SimpleNamespace(workspace=tmp_path,status=status)
    monkeypatch.setattr(session,'readonly_session_reads',__import__('contextlib').nullcontext)
    monkeypatch.setattr(session,'load_session',lambda ledger,**kw: (
        {'run_id':'read-only-review-fixture', 'lane':'adaptive_etf_rotation',
         'comparisons':[{'comparison_id':str(i)} for i in range(8)]}, tmp_path/'session.json', None))
    def inspect(spec,body,state,workspace,**kw):
        calls['inspect'].append(state['revision'])
        return {'revision':state['revision']},None,None
    monkeypatch.setattr(delivery,'inspect_comparison',inspect)
    monkeypatch.setattr(delivery,'build_review',lambda spec,**kw:kw['observed'])
    reviews = [dict(comparison_id=str(i),report_ref={},analysis={},evidence_refs=[],output='unused') for i in range(8)]
    assert session.economic_reviews(ledger,reviews=reviews) == [{'revision':1}]*8
    assert calls['status'] == 1 and calls['inspect'] == [1]*8
    assert session.economic_reviews(ledger,reviews=[]) == [] and calls['status']==1
    assert session.economic_review(ledger,**reviews[0]) == {'revision':2}
    with pytest.raises(Exception,match='exactly one'):
        session.economic_reviews(ledger,reviews=[{**reviews[0],'comparison_id':'missing'}])


def test_machine_diagnostics_preserve_overlap_missing_observations_and_cache_counts(tmp_path):
    import json
    from quant_research.adapters.research_efficiency import summarize
    path=tmp_path/'timing.jsonl'
    def row(stage,start,end,**extra):
        return {'event':'finished','phase':stage,'lane':'any_lane','run_id':'r','status':'completed',
                'started_at':f'2026-01-01T00:00:{start:02d}+00:00',
                'finished_at':f'2026-01-01T00:00:{end:02d}+00:00','wall_seconds':end-start,**extra}
    events=[row('batch_dispatch',0,40,counters={'content_reuse':{'signal':{'hits':10,'misses':5}}}),
            row('account',1,8),row('account_replay_and_audit',2,5),row('account_replay_and_audit',3,6),
            row('batch_collect',35,50)]
    path.write_text('\n'.join(json.dumps(r) for r in events))
    summary=summarize([path]); actual=summary['performance_diagnostics'][0]
    assert actual['machine_operation_seconds']==50 and actual['dispatch_seconds']==40
    assert actual['replay_seconds']==4 and actual['replay_fraction_of_dispatch']==.1
    assert actual['investigate']=='outside_account_replay'
    assert actual['reuse'][0]['signal']=={'hits':10,'misses':5}
    assert summary['overview'][0]['task_wall_seconds'] is None
    path.write_text(json.dumps(row('account_replay_and_audit',2,5)))
    assert summarize([path])['performance_diagnostics'][0]['replay_fraction_of_dispatch'] is None
    path.write_text(json.dumps(row('account_replay_and_audit',2,5,wall_seconds=None)))
    diagnostic=summarize([path])['performance_diagnostics'][0]
    assert diagnostic['top_stages'][0]['inclusive_work_seconds'] is None


def test_public_operation_observes_success_failure_and_scope_without_authority_read(tmp_path):
    from quant_research.adapters.storage import observe_machine_operation, read_json
    from quant_research.adapters.research_efficiency import summarize
    root=tmp_path/'artifacts/research-sessions/task';root.mkdir(parents=True)
    ledger=SimpleNamespace(workspace=tmp_path,central_lane='any_lane',
                           status=lambda:pytest.fail('observation must not read authority'))
    @collection_reuse()
    @observe_machine_operation('batch_dispatch')
    def run(ledger,*,run_id,fail=False):
        cache=content_cache('signal'); cache.get('content');cache.put('content',1,256);cache.get('content')
        if fail:raise ValueError('original failure')
        return {'dispatched_cohorts':2}
    assert run(ledger,run_id='task')=={'dispatched_cohorts':2}
    with pytest.raises(ValueError,match='original failure'):run(ledger,run_id='task',fail=True)
    summary=summarize([root/'machine.jsonl'])
    assert len(summary['attempts'])==2 and summary['overview'][0]['failed_spans']==1
    assert summary['attempts'][0]['counters']['content_reuse']['signal']['hits']==1
    assert content_cache('signal') is None
