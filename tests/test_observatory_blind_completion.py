"""Completion and accepted continuous reviews remain read-only, separate projections."""
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pandas as pd
import pytest

from quant_research.core.evaluation import metrics
from quant_research_observatory.app import DashboardService, create_app
from quant_research_observatory.blind_nomination import (
    ACCEPTANCE, CAMPAIGN, DEFINITIONS, REVIEW_BYTES, REVIEW_SHA, _archived_json, nomination_review, read_review,
    R107_REF, R108_REF, r107_nomination_review, r108_nomination_review, continuous_window,
)
from quant_research_observatory.blind_research import BlindResearch, read_account, series
from quant_research_observatory.data import ObservatoryData


WORKSPACE = Path(__file__).resolve().parents[1]
ROOT = '/api/blind-research'


@pytest.mark.parametrize('batch', ['r108a-aer17-persistence', 'r108b-aer17-volume-breakout',
                                  'r108d-aer17-exit-recovery'])
def test_r108_blind_curves_keep_original_v2_and_followup_windows(tmp_path, monkeypatch, batch):
    br = BlindResearch(None, None, tmp_path)
    br.installation = ('fixture_', tmp_path)
    candidate = dict(id='candidate', definition='digest', vault='V1', status='done', receipt='original')
    rows = [candidate] + [dict(id=v, vault=v, definition='digest', finalist='candidate',
                              status='done', receipt=v) for v in ['V2', 'V3-Early', 'V3-Recent']]
    state = dict(phase='unsealed', finalists=['candidate'], config=dict(adapter='aer_etf', tags={'asset_class':'etf'}))
    monkeypatch.setattr(br, '_snapshot', lambda *a, **kw: (state, rows))
    monkeypatch.setattr(br, '_nomination', lambda *a: None)
    monkeypatch.setattr(br, '_window_account', lambda *a: (_ for _ in ()).throw(ValueError('offline')))
    assert [w['vault'] for w in br.curves(batch, 'candidate')['windows']] == ['V1', 'V2', 'V3-Early', 'V3-Recent']
    state['phase'] = 'sealed'
    assert br.curves(batch, 'candidate') == {'locked': True}


def test_r108_explicit_window_uses_cross_run_base_and_checks_calendar(tmp_path, monkeypatch):
    br = BlindResearch(None, None, tmp_path)
    frame = pd.DataFrame({'daily_return':[0., .1]}, index=['2018-01-02', '2018-01-03'])
    monkeypatch.setattr(br, '_review_account', lambda ref: frame)
    monkeypatch.setattr(br, '_accounts', lambda *a: pytest.fail('Base is from a separate verified run'))
    window = dict(vault='V1', account_refs={'candidate':'candidate', 'base':'base'},
                  start='2018-01-02', end='2018-01-03', sessions=2)
    assert br._window_account(window) == (frame, frame)
    br._check_window(window, frame)
    with pytest.raises(ValueError):
        br._check_window(dict(window, sessions=3), frame)


class FinishedLedger:
    def __init__(self, root):
        self.archive_root, self.reads = root, []
        self.state = dict(phase='open', counts={'V1': 2, 'V2': 2, 'V3': 0}, finalists=[], contamination=[],
                          config=dict(adapter='aer_etf', budgets={'V1': 2, 'V2': 2}, c5_baseline=0, features=[],
                                      tags={'asset_class': 'etf'}))
        self.trials = [dict(id=str(i), vault=vault, definition='definition', status=status,
                            feedback={'threshold': 'fail'} if vault == 'V2' and status == 'done' else {},
                            receipt='PRIVATE_RECEIPT', spec={'private_date': 'PRIVATE_DATE'})
                       for i, (vault, status) in enumerate([('V1', 'done'), ('V1', 'done'), ('V2', 'done'),
                                                           ('V2', 'failed'), ('V0', 'failed')])]

    @contextmanager
    def connection(self):
        yield self

    @contextmanager
    def cursor(self):
        yield self

    def execute(self, sql, args=()):
        self.reads.append(sql)
        assert sql.startswith(('SELECT', 'SET TRANSACTION', 'START TRANSACTION'))
        if sql.startswith('SELECT cid,body'):
            self.result = [('finished', json.dumps(self.state))]
        elif 'COUNT(*)' in sql:
            counts = Counter((r['vault'], r['status'], r.get('feedback', {}).get('threshold')) for r in self.trials)
            self.result = [(*key, count) for key, count in counts.items()]
        elif 'blind_campaign WHERE' in sql:
            self.result = [(json.dumps(self.state),)]
        elif 'blind_trial WHERE' in sql:
            self.result = [(json.dumps(r),) for r in self.trials]

    def fetchall(self):
        return self.result

    def fetchone(self):
        return self.result[0]


def test_exhausted_completion_is_consistent_across_routes_and_keeps_ledger_locked(tmp_path):
    store = FinishedLedger(tmp_path)
    before = deepcopy((store.state, store.trials))
    svc = DashboardService(reader=SimpleNamespace(store=store))
    svc.blind_research.installation = ('qr_bt_eng_fixture_', tmp_path)
    with TestClient(create_app(svc, start=False)) as client:
        for path in (ROOT+'/batches', ROOT+'/batches/finished', ROOT+'/lanes', ROOT+'/lanes/aer_etf'):
            response = client.get(path)
            assert response.status_code == 200
            assert response.headers['cache-control'] == 'no-store'
            assert 'PRIVATE_' not in response.text and 'private_date' not in response.text
            if '/lanes' in path:
                assert 'definition"' not in response.text
            body = response.json()
            if '/lanes' in path:
                lane = body.get('lanes', [body])[0]
                assert lane['completed_no_finalists_count'] == 1 and lane['open_count'] == 0
                assert lane['shortlisted_count'] == 0 and lane.get('leaderboard', []) == []
                batch = lane['batches'][0]
            else:
                batch = body.get('batches', [body])[0]
            assert batch['phase'] == 'open' and batch['display_phase'] == 'completed_no_finalists'
            assert batch['promotion_status'] == '已完成，无入围策略'
        assert client.get(ROOT+'/batches/finished/candidates/0/curves').json() == {'locked': True}
    assert before == (store.state, store.trials)
    aggregates = [q for q in store.reads if 'COUNT(*)' in q]
    assert aggregates and all('SELECT body' not in q and 'receipt' not in q and 'spec' not in q for q in aggregates)


@pytest.mark.parametrize('condition', ['pending_v0', 'pending_v1', 'pending_v2', 'running', 'v2_pass',
                                      'v2_unknown', 'missing_row', 'budget_left', 'finalist', 'v3', 'sealed'])
def test_completion_requires_terminal_consistent_trials_without_a_successful_v2(tmp_path, condition):
    store = FinishedLedger(tmp_path)
    if condition.startswith('pending_'):
        next(r for r in store.trials if r['vault'] == condition[-2:].upper())['status'] = 'pending'
    elif condition == 'running':
        store.trials[-1]['status'] = 'running'
    elif condition.startswith('v2_'):
        store.trials[2]['feedback'] = {'threshold': 'pass'} if condition == 'v2_pass' else {}
    elif condition == 'missing_row':
        store.trials.pop(0)
    elif condition == 'budget_left':
        store.state['config']['budgets']['V1'] += 1
    elif condition == 'finalist':
        store.state['finalists'] = ['private-finalist']
    elif condition == 'v3':
        store.trials.append(dict(vault='V3-Early', status='done'))
    else:
        store.state['phase'] = 'sealed'
    br = BlindResearch(store, None, tmp_path)
    br.installation = ('qr_bt_eng_fixture_', tmp_path)
    result = br.batches()['batches'][0]
    assert result['display_phase'] == result['phase'] == store.state['phase']


def test_archive_review_checks_both_actual_bytes_and_length(tmp_path):
    raw = b'{"accepted": true}'
    digest = sha256(raw).hexdigest()
    path = tmp_path/'quant_research/objects/sha256'/digest[:2]/digest[2:4]/digest
    path.parent.mkdir(parents=True)
    path.write_bytes(raw)
    ref = dict(sha256=digest, bytes=len(raw))
    assert _archived_json(tmp_path, ref) == {'accepted': True}
    with pytest.raises(ValueError, match='摘要'):
        _archived_json(tmp_path, dict(ref, bytes=len(raw)+1))
    path.write_bytes(raw.replace(b'true', b'null'))
    with pytest.raises(ValueError, match='摘要'):
        _archived_json(tmp_path, ref)


def test_review_cannot_attach_to_changed_definition_or_unaccepted_review(tmp_path):
    tid = next(iter(DEFINITIONS))
    with pytest.raises(ValueError, match='候选定义'):
        nomination_review(tmp_path, tmp_path, {'id': tid, 'definition': 'changed'})
    file = tmp_path/ACCEPTANCE
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps(dict(review_sha256='changed', byte_exact=True)))
    with pytest.raises(ValueError, match='验收记录'):
        read_review(tmp_path, tmp_path)


@pytest.mark.parametrize('has_tax', [False, True])
def test_continuous_exposure_separates_receivables_from_holdings_and_cash(tmp_path, has_tax):
    frame = pd.DataFrame(dict(trade_date=['2020-01-02', '2020-01-03'], daily_return=[0., 0.],
                              cash_cny=[10., 10.], nav_cny=[100., 100.], receivable_cny=[0., 20.]))
    if has_tax:
        frame['market_value_cny'] = [90., 72.]
        frame['dividend_tax_payable_cny'] = [0., 2.]
    buf = BytesIO()
    frame.to_parquet(buf, index=False)
    raw = buf.getvalue()
    digest, comp = sha256(raw).hexdigest(), 'a'*64
    path = tmp_path/'quant_research/objects/sha256'/digest[:2]/digest[2:4]/digest
    path.parent.mkdir(parents=True)
    path.write_bytes(raw)
    account = dict(computation_id=comp, evidence=[dict(path=comp+'/daily_equity.parquet', sha256=digest, bytes=len(raw))])
    actual = read_account(tmp_path, 'run', account, actual_exposure=True)
    assert actual.exposure.tolist() == pytest.approx([.9, .72 if has_tax else .7])
    assert series(actual)['metrics']['average_exposure'] == pytest.approx(.81 if has_tax else .8)
    assert series(actual)['metrics']['cash_ratio'] == pytest.approx(.1)
    assert read_account(tmp_path, 'run', account).exposure.tolist() == pytest.approx([.9, .9])


def test_archive_failure_is_visible_without_inventing_a_continuous_account(tmp_path, monkeypatch):
    tid, definition = next(iter(DEFINITIONS.items()))
    candidate = dict(id=tid, definition=definition, spec={}, vault='V1', status='done')
    state = dict(phase='unsealed', finalists=[tid], config={'adapter': 'aer_etf', 'tags': {'asset_class': 'etf'}})
    br = BlindResearch(SimpleNamespace(archive_root=tmp_path), None, tmp_path)
    br.installation = ('qr_bt_eng_fixture_', tmp_path)
    monkeypatch.setattr(br, '_snapshot', lambda *a, **kw: (state, [candidate]))
    board = br._shortlist(CAMPAIGN, state, [candidate])
    curve = br.curves(CAMPAIGN, tid)
    assert board[0]['nomination'] == curve['nomination']
    assert curve['nomination']['status'] == 'unavailable'
    assert [w['vault'] for w in curve['windows']] == ['V1']
    assert 'metrics' not in curve['windows'][0]


def test_r108_projection_requires_archived_bytes_and_locked_definition(tmp_path):
    batch, tid, definition = 'r108a-aer17-persistence', 'a'*32, 'b'*64
    projection = dict(schema='qr-r108-nomination-projection-v1', campaign_ids=[batch],
                      finalists=[dict(batch_id=batch, trial_id=tid, definition_sha256=definition,
                                      nomination=dict(status='unobserved', title='复核', summary=''))])
    raw = json.dumps(projection).encode()
    digest = sha256(raw).hexdigest()
    path = tmp_path/'quant_research/objects/sha256'/digest[:2]/digest[2:4]/digest
    path.parent.mkdir(parents=True)
    path.write_bytes(raw)
    sidecar = tmp_path/R108_REF
    sidecar.parent.mkdir(parents=True)
    sidecar.write_text(json.dumps(dict(sha256=digest, bytes=len(raw))))
    candidate = dict(id=tid, definition=definition)
    assert r108_nomination_review(tmp_path, tmp_path, batch, candidate)['status'] == 'unavailable'
    with pytest.raises(ValueError, match='候选定义'):
        r108_nomination_review(tmp_path, tmp_path, batch, dict(candidate, definition='changed'))
    path.write_bytes(b'corrupt')
    br = BlindResearch(SimpleNamespace(archive_root=tmp_path), None, tmp_path)
    br.installation = ('qr_bt_eng_fixture_', tmp_path)
    assert br._nomination(batch, candidate)['status'] == 'unavailable'


@pytest.mark.skipif(not os.getenv('BT_ARCHIVE_ROOT'), reason='requires engineering NAS')
def test_real_r105d_review_accounts_and_all_endpoint_projections():
    svc = DashboardService(reader=ObservatoryData())
    br = svc.blind_research
    review = read_review(br.installation[1], WORKSPACE)
    state, rows = br._snapshot(CAMPAIGN)
    originals = {r['id']: r for r in rows}
    with TestClient(create_app(svc, start=False)) as client:
        batch = client.get(ROOT+'/batches/'+CAMPAIGN).json()
        lane = client.get(ROOT+'/lanes/aer_etf').json()
        for tid in DEFINITIONS:
            item = next(r for r in batch['shortlisted'] if r['id'] == tid)
            leader = next(r for r in lane['leaderboard'] if r['id'] == tid and r['batch_id'] == CAMPAIGN)
            response = client.get(f'{ROOT}/batches/{CAMPAIGN}/candidates/{tid}/curves')
            assert response.status_code == 200
            curve = response.json()
            n = item['nomination']
            assert n == leader['nomination'] == curve['nomination']
            assert (n['status'], n['qualified'], n['start'], n['end'], n['sessions']) == (
                'ineligible', False, '2020-01-02', '2026-12-07', 1679)
            assert n['source']['review_sha256'] == REVIEW_SHA and n['source']['review_bytes'] == REVIEW_BYTES
            assert [c['id'] for c in n['health_checks']] == [f'C{i}' for i in range(1, 11)]
            assert {c['id'] for c in n['health_checks'] if c['status'] == 'unobserved'} == {'C5', 'C6', 'C7'}
            assert len(json.dumps(n, ensure_ascii=False)) < 15000
            assert not any(s in json.dumps(n) for s in ('readback_directory', 'scratch', 'central_at_freeze', 'job_events'))
            for scenario in n['scenarios']:
                account = review['accounts'][tid[:8]]['candidate/'+scenario['id']]
                assert scenario['ending_nav_cny'] == account['final_nav_cny']
                assert scenario['metrics']['total_return'] == account['total_return']
            for comparison in n['comparisons']:
                source = review['candidates'][tid[:8]]['pairs'][comparison['id']]
                assert comparison['sessions'] == source['sessions']
                assert comparison['c3']['bootstrap_se'] == source['C3']['bootstrap_se']
                if comparison['kind'] == 'live':
                    assert not comparison['qualified'] and not comparison['full_window']
                    assert comparison['end'] == ('2026-09-30' if comparison['id'] == 'top1' else '2026-11-17')
            central = next(c for c in n['comparisons'] if c['id'] == 'aer255_central')
            assert central['scenarios'][1]['status'] == 'unobserved' and central['scenarios'][1]['control'] is None
            full, = [w for w in curve['windows'] if w['vault'] == 'Continuous']
            assert full['diagnostic'] and 'p_value' not in full and 'p_holm' not in full
            strategy = full['series']['strategy']
            assert len(strategy['dates']) == 1679 and strategy['dates'][0] == n['start'] and strategy['dates'][-1] == n['end']
            assert strategy['metrics']['total_return'] == pytest.approx(n['scenarios'][0]['metrics']['total_return'])
            assert strategy['metrics']['average_exposure'] == pytest.approx(n['scenarios'][0]['average_exposure'])
            normal_frame, _ = br._accounts(full['receipt'])
            assert metrics(normal_frame.daily_return)['max_drawdown'] == n['scenarios'][0]['metrics']['max_drawdown']
            for window in curve['windows']:
                if window['vault'] == 'Continuous':
                    continue
                assert window['p_value'] == originals[window['id']].get('p_value')
                assert window['p_holm'] == state.get('holm', {}).get(window['id'])
        third = next(r for r in batch['shortlisted'] if r['id'] not in DEFINITIONS)
        assert 'nomination' not in third and all(w['vault'] != 'Continuous' for w in third['windows'])
        all_batches = client.get(ROOT+'/batches').json()['batches']
        completed = {b['id'] for b in all_batches if b['display_phase'] == 'completed_no_finalists'}
        assert completed >= {'r104a-main-mom', 'r104b-main-rev', 'r105b-main-rev-regime',
                             'r106a-main-steady-cash', 'r106b-main-compression-cash', 'r106c-etf1878-momentum-cash'}


def test_r109_round_shows_mainboard_candidates_and_rejects_swapped_lock(tmp_path):
    from quant_research_observatory.blind_nomination import R109_REF, R109_ROUTES, R109_SCHEMA, read_r109_projection

    mainboard = 'r109c-mainboard-reopening'
    candidates = [dict(batch_id=batch, trial_id=trial, definition_sha256=sha256((batch + trial).encode()).hexdigest())
                  for batch in R109_ROUTES for trial in ('first', 'second', 'third')]
    raw = json.dumps(dict(schema=R109_SCHEMA, campaign_ids=list(R109_ROUTES), finalists=candidates)).encode()
    digest = sha256(raw).hexdigest()
    packed = tmp_path / 'quant_research/objects/sha256' / digest[:2] / digest[2:4] / digest
    packed.parent.mkdir(parents=True)
    packed.write_bytes(raw)
    routes = {batch: dict(summary='已核验', v1_cagr={'first': -.3, 'second': -.4, 'third': -.5},
                          locked=[[c['trial_id'], c['definition_sha256']] for c in candidates if c['batch_id'] == batch])
              for batch in R109_ROUTES}
    pointer = tmp_path / R109_REF
    pointer.parent.mkdir(parents=True)
    ref = dict(sha256=digest, bytes=len(raw), routes=routes)
    pointer.write_text(json.dumps(ref))
    br = BlindResearch(SimpleNamespace(archive_root=tmp_path), None, tmp_path)
    br.installation = ('qr_bt_eng_fixture_', tmp_path)
    assert len(br._r109_paths('aer_etf')) == 4
    path, = br._r109_paths('trend_mainboard')
    assert path['id'] == 'R109-C'
    assert [c['v1']['annual_return'] for c in path['comparisons']] == [-.3, -.4, -.5]
    routes[mainboard]['locked'].reverse()
    pointer.write_text(json.dumps(ref))
    with pytest.raises(ValueError, match='冻结顺序'):
        read_r109_projection(tmp_path, tmp_path)


def test_r108_combination_uses_locked_projection_and_parent_receipt(tmp_path, monkeypatch):
    from quant_research_observatory.blind_nomination import R108_COMBINATION

    run, artifact = 'c' * 32, 'd' * 64
    receipt = dict(run_id=run, artifact_sha256=artifact)
    def account(role):
        return dict(role=role, scenario='normal', cohort='continuous', computation_id=role,
                    scope='engineering', formation_authenticated=True, tables=[], **receipt)
    def side(role):
        return dict(account_role=role, receipt=receipt, metrics={'annual_return': .1})
    nomination = dict(status='observed', qualified=None, title='Continuous', summary='待核验',
                      source=dict(environment='engineering', **receipt), start='2020-01-02',
                      end='2026-12-07', sessions=1679, initial_cash=50000,
                      exposure_class='contaminated_retest',
                      scenarios=[dict(id='normal', candidate=side('candidate'))],
                      comparisons=[dict(id='research_base', label='Base', kind='research_base', summary='',
                                        scenarios=[dict(id='normal', control=side('base'))]),
                                   dict(id='parent', label='Parent', kind='parent', summary='',
                                        scenarios=[dict(id='normal', control=side('p00'))])],
                      account_refs=[account('candidate'), account('base'), account('p00')])
    definitions = {
        'C02': 'ffd9ccd788c25f21bc35af6db51af429c18ac91be4b4b2cae7eeb6c118020b7e',
        'C03': '86088055359f3c18f276cdc26207ad7f77e53d72ca8625f07ba58c1488325c42',
        'C04': '60d943b5b5f7d092919994cb5eeb5ba87f02ff46a36cf98d6e7653f6d969549a',
    }
    entries = [dict(batch_id=R108_COMBINATION, trial_id=tid, definition_sha256=digest,
                    nomination=nomination, v1=dict(receipt, window=dict(start='2018-01-02',
                        end='2024-12-31', sessions=1699))) for tid, digest in definitions.items()]
    projection = dict(schema='qr-r108-nomination-projection-v1', campaign_ids=[R108_COMBINATION], finalists=entries)
    raw = json.dumps(projection).encode()
    digest = sha256(raw).hexdigest()
    path = tmp_path/'quant_research/objects/sha256'/digest[:2]/digest[2:4]/digest
    path.parent.mkdir(parents=True)
    path.write_bytes(raw)
    sidecar = tmp_path/R108_REF
    sidecar.parent.mkdir(parents=True)
    sidecar.write_text(json.dumps(dict(sha256=digest, bytes=len(raw))))
    result = r108_nomination_review(tmp_path, tmp_path, R108_COMBINATION,
                                    dict(id='C02', definition=definitions['C02']))
    assert continuous_window(result)['account_refs']['parent']['role'] == 'p00'
    br = BlindResearch(SimpleNamespace(archive_root=tmp_path), None, tmp_path)
    br.installation = ('qr_bt_eng_fixture_', tmp_path)
    monkeypatch.setattr(br, '_snapshot', lambda *a, **kw: pytest.fail('C is not a blind campaign'))
    monkeypatch.setattr(br, '_window_account', lambda *a: (_ for _ in ()).throw(ValueError('offline')))
    curves = br.curves(R108_COMBINATION, 'C02')
    assert [item['vault'] for item in curves['windows']] == ['V1', 'Continuous']
    assert all(item.get('error') for item in curves['windows'])


@pytest.mark.parametrize('batch', ['r107a-aer17-selection', 'r107c-allocation-close-only'])
def test_r107_projection_binds_archived_bytes_candidate_and_account_roles(tmp_path, batch, monkeypatch):
    tid, digest = 'a'*32, 'b'*64
    candidate = dict(id=tid, definition=digest)
    source = dict(run_id='c'*32, artifact_sha256='d'*64, environment='engineering')
    receipt = {k: source[k] for k in ('run_id', 'artifact_sha256')}
    def account(role):
        return dict(role=role, scenario='normal', cohort='continuous', computation_id=role,
                    scope='engineering', formation_authenticated=True, tables=[], **receipt)
    def side(role):
        return dict(account_role=role, receipt=receipt, metrics={'annual_return': .1})
    nomination = dict(status='ineligible', title='Continuous review', source=source, summary='deeper_drawdown',
                      start='2020-01-02', end='2020-01-03', sessions=2,
                      scenarios=[dict(id='normal', candidate=side('candidate'))],
                      comparisons=[dict(id='research_base', label='research_base', summary='deeper_drawdown', kind='research_base', scenarios=[dict(id='normal', control=side('base'))])],
                      account_refs=[account('candidate'), account('base')])
    projection = dict(schema='qr-r107-nomination-projection-v1', campaign_ids=[batch],
                      finalists=[dict(batch_id=batch, trial_id=tid, definition_sha256=digest, nomination=nomination)])
    def write():
        raw = json.dumps(projection).encode()
        sha = sha256(raw).hexdigest()
        path = tmp_path/'quant_research/objects/sha256'/sha[:2]/sha[2:4]/sha
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        sidecar = tmp_path/R107_REF
        sidecar.parent.mkdir(parents=True, exist_ok=True)
        sidecar.write_text(json.dumps(dict(sha256=sha, bytes=len(raw))))
    write()
    reviewed = r107_nomination_review(tmp_path, tmp_path, batch, candidate)
    assert reviewed['summary'] == '最大回撤更深'
    assert reviewed['comparisons'][0]['label'] == '研究 Base'
    window = continuous_window(reviewed)
    assert window['account_refs']['candidate']['role'] == 'candidate'
    assert window['account_refs']['base']['role'] == 'base'
    assert window['receipt'] == source['run_id'] + '/' + source['artifact_sha256']
    if batch == 'r107c-allocation-close-only':
        br = BlindResearch(SimpleNamespace(archive_root=tmp_path), None, tmp_path)
        br.installation = ('qr_bt_eng_fixture_', tmp_path)
        monkeypatch.setattr(br, '_snapshot', lambda *a, **kw: pytest.fail('allocation is not a blind campaign'))
        monkeypatch.setattr(br, '_window_account', lambda *a: (_ for _ in ()).throw(ValueError('offline')))
        result = br.curves(batch, tid)
        assert len(result['windows']) == 1 and result['windows'][0]['vault'] == 'Continuous'
        assert 'p_value' not in result['windows'][0] and not result['locked']
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            br.curves(batch, 'unknown')
        assert exc.value.status_code == 404
    with pytest.raises(ValueError, match='候选定义'):
        r107_nomination_review(tmp_path, tmp_path, batch, candidate | {'definition': 'changed'})
    nomination['status'] = 'unobserved'
    write()
    assert r107_nomination_review(tmp_path, tmp_path, batch, candidate)['status'] == 'unavailable'
    br = BlindResearch(SimpleNamespace(archive_root=tmp_path), None, tmp_path)
    br.installation = ('qr_bt_eng_fixture_', tmp_path)
    n = br._nomination(batch, candidate)
    assert br._windows(batch, candidate, [], {}, n) == []
    (tmp_path/R107_REF).unlink()
    assert br._nomination(batch, candidate)['status'] == 'unavailable'


def test_r107_account_identity_and_calendar_are_checked_before_curve(monkeypatch, tmp_path):
    br = BlindResearch(None, None, tmp_path)
    br.installation = ('qr_bt_eng_fixture_', tmp_path)
    account = dict(role='candidate', scenario='normal', cohort='continuous', computation_id='c'*64,
                   evidence=[dict(path='c'*64+'/daily_equity.parquet', sha256='d'*64, bytes=12),
                             dict(path='research/admission.json', sha256='e'*64, bytes=50),
                             dict(path='audit.json', sha256='f'*64, bytes=30)])
    ref = dict(role='candidate', scenario='normal', cohort='continuous', computation_id='c'*64,
               run_id='a'*32, artifact_sha256='b'*64, scope='engineering', formation_authenticated=True,
               tables=[dict(name='daily_equity', sha256='d'*64, bytes=12)])
    monkeypatch.setattr(br, '_manifest', lambda receipt: {'accounts': [account]})
    frame = pd.DataFrame({'daily_return': [0., .1]}, index=['2020-01-02', '2020-01-03'])
    monkeypatch.setattr('quant_research_observatory.blind_research.read_account', lambda *a, **kw: frame)
    assert br._review_account(ref) is frame
    for change in ({'role': 'parent'}, {'cohort': 'other'}, {'computation_id': 'e'*64},
                   {'tables': []},
                   {'tables': [dict(name='daily_equity', sha256='e'*64, bytes=12)]},
                   {'tables': [dict(name='daily_equity', sha256='d'*64, bytes=13)]}):
        with pytest.raises(ValueError):
            br._review_account(ref | change)
    monkeypatch.setattr(br, '_review_account', lambda ref: frame if ref == 'candidate' else frame.iloc[:1])
    with pytest.raises(ValueError, match='交易日不匹配'):
        br._window_account(dict(vault='Continuous', account_refs={'candidate':'candidate', 'base':'base'}))
