"""Blind projections must stay locked even if private receipts already exist."""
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

from quant_research_observatory.app import DashboardService, create_app
from quant_research_observatory.benchmarks import BenchmarkStore
from quant_research_observatory.blind_benchmarks import GROUPS, LABELS, MANIFEST, ledger_returns, live_nav, live_series, overlay, pool_levels
from quant_research_observatory.blind_research import MVP, governance, read_account, strategy_rows
from quant_research_observatory.data import ObservatoryData
from quant_research.core.evaluation import metrics


ROOT = '/api/blind-research/batches'
WORKSPACE = Path(__file__).resolve().parents[1]
AUDIT = json.loads((WORKSPACE / 'reports/blind-oracle-m3b-mvp-20261210/audit-export.json').read_bytes())
FIRST = AUDIT['campaign']['finalists'][0]


def test_leaderboard_groups_full_definitions_without_mixing_batch_evidence():
    definition = '2b8f822d' + 'a' * 56

    def entry(batch, digest, annual_return, verdict):
        return dict(batch_id=batch, id='trial-' + batch, definition=digest, nomination=verdict,
                    windows=[dict(vault='V1', status='done', metrics=dict(annual_return=annual_return))])

    original = entry('r107a', definition, .21, 'ineligible')
    repeat = entry('r108a', definition, .29, 'unobserved')
    same_prefix = entry('r108b', '2b8f822d' + 'b' * 56, .21, 'ineligible')
    rows = strategy_rows([original, repeat, same_prefix])
    assert rows == [dict(original, other_appearances=[repeat]), dict(same_prefix, other_appearances=[])]
    missing = dict(original, windows=[])
    assert strategy_rows([missing, repeat]) == [dict(repeat, other_appearances=[missing])]


class LedgerFixture:
    def __init__(self, root, phase):
        self.archive_root = root
        self.state = {**deepcopy(AUDIT['campaign']), 'phase': phase}
        self.reads = []

    @contextmanager
    def connection(self):
        yield self

    @contextmanager
    def cursor(self):
        yield self

    def execute(self, sql, args=()):
        self.reads.append(sql)
        if sql.startswith(('SET TRANSACTION', 'START TRANSACTION')):
            return
        if sql.startswith('SELECT cid,body'):
            self.rows = [(MVP, json.dumps(self.state))]
        elif 'blind_campaign WHERE' in sql:
            self.rows = [(json.dumps(self.state),)] if args == (MVP,) else []
        elif 'blind_trial WHERE' in sql:
            # Include hidden rows to exercise the response allowlist independently of SQL.
            self.rows = [(json.dumps(r),) for r in AUDIT['trials']]
        else:
            pytest.fail('unexpected source read: ' + sql)

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return next(iter(self.rows), None)


@pytest.mark.parametrize('phase', ['sealed', 'open', 'unknown'])
def test_locked_routes_never_leak_private_dates_receipts_market_or_shortlist(tmp_path, phase):
    store = LedgerFixture(tmp_path, phase)
    store.state['config']['tags']['market'] = 'private-market'
    store.state['config']['vaults'][1]['view'] = '2018-01-02'
    store.state['contamination'] = ['private disclosure 2018-01-02']
    store.state['qualification_exclusions'] = {'private-digest': {
        'reason': 'private exclusion 2018-01-02', 'evidence_ref': 'private-receipt'}}
    svc = DashboardService(reader=SimpleNamespace(store=store), benchmarks=BenchmarkStore(store))
    svc.blind_research.installation = ('qr_bt_eng_fixture_', tmp_path)
    with TestClient(create_app(svc, start=False)) as client:
        for path in (ROOT, f'{ROOT}/{MVP}'):
            response = client.get(path)
            assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
            assert not any(s in response.text for s in ('receipt', 'market', '2018-01-02', 'p_holm', 'proposer_log',
                                                         'finalists', 'V3-Early', 'original', 'private disclosure'))
        body = response.json()
        assert body['technical_exclusion_count'] == 1
        assert body['technical_exclusion_reasons'] == ['技术资格不满足；验真后展示原因与证据']
        assert all('qualification' not in t for t in body['trials'])
        assert body['shortlisted'] == [] and len(body['trials']) == 18
        assert {t['vault'] for t in body['trials']} == {'V1', 'V2'}
        store.reads.clear()
        lanes_url = '/api/blind-research/lanes'
        for path in [lanes_url, lanes_url+'/aer_etf']:
            response = client.get(path)
            assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
            lane = response.json().get('lanes', [response.json()])[0]
            assert (lane['shortlisted_count'], lane['best_verified']) == (0, None)
            assert lane.get('leaderboard', []) == []
            assert lane['batches'][0]['technical_exclusion_count'] == 1
            assert all(secret not in response.text for secret in (
                'private-market', '2018-01-02', 'receipt', 'vaults', 'signal_code', 'private disclosure',
                'private-digest', 'private exclusion', FIRST))
        assert not any('blind_trial' in sql for sql in store.reads)
        assert client.get(lanes_url+'/missing').status_code == 404
        for tid in (FIRST, 'unknown-candidate'):
            store.reads.clear()
            res = client.get(f'{ROOT}/{MVP}/candidates/{tid}/curves')
            assert res.status_code == 200 and res.json() == {'locked': True}
            assert all('blind_trial' not in sql for sql in store.reads)
        assert client.get(ROOT+'/missing').status_code == 404
        assert client.post(ROOT).status_code == 405


@pytest.mark.parametrize(('phase','count','holm','status'), [
    ('open', 0, {}, '探索/锁定中'), ('sealed', 1, {}, '存在越界披露'),
    ('unsealed', 0, {'a': 1.}, '仅研究留档'), ('unsealed', 0, {}, '仅研究留档'),
    ('unsealed', 0, {'a': .01}, '待实盘口径对照'), ('unsealed', 1, {'a': .01}, '存在越界披露'),
])
def test_governance_uses_only_official_family(phase, count, holm, status):
    state = deepcopy(AUDIT['campaign'])
    state.update(phase=phase, contamination=['x']*count, holm=holm)
    state['counts']['V3'] = 1
    assert governance(MVP, state)['promotion_status'] == status


def test_alignment_crops_endpoints_and_refuses_interior_calendar_holes():
    days = pd.date_range('2020-01-01', periods=5).strftime('%Y-%m-%d')
    candidate = pd.Series([1, 1.1, 1.2, 1.3, 1.4], index=days)
    live = pd.Series([300, 315, 330], index=days[1:4])
    result = overlay(live, candidate, anchor=True)
    assert result['dates'] == list(days[1:4])
    assert result['nav'] == pytest.approx([1.1, 1.155, 1.21])
    assert result['metrics']['total_return'] == pytest.approx(.10)
    assert result['candidate_metrics']['total_return'] == pytest.approx(1.3/1.1 - 1.)
    assert days[1] in result['note']
    assert overlay(live, candidate) is None
    assert overlay(live.drop(days[2]), candidate, anchor=True) is None


def test_unsealed_trials_preserve_failures_multiple_views_and_diagnostic(monkeypatch, tmp_path):
    store = LedgerFixture(tmp_path, 'unsealed')
    svc = DashboardService(reader=SimpleNamespace(store=store), benchmarks=BenchmarkStore(store))
    service = svc.blind_research
    records = deepcopy(AUDIT['trials'])
    early = next(r for r in records if r.get('finalist') == FIRST and r['vault'] == 'V3-Early')
    records.append({**early, 'id':'another-early', 'view':'other-half'})
    failed = next(r for r in records if r['vault'] == 'V1' and r['id'] != FIRST)
    failed.update(status='failed', error='EVALUATION_FAILED')
    failed.pop('feedback')
    failed.pop('receipt')
    monkeypatch.setattr(service, '_snapshot', lambda *a, **kw: (store.state, records))
    def unavailable(receipt):
        raise ValueError('broken object')
    monkeypatch.setattr(service, '_accounts', unavailable)
    with TestClient(create_app(svc, start=False)) as client:
        b = client.get(f'{ROOT}/{MVP}').json()
        assert any(t['id'] == failed['id'] and t['status'] == 'failed' for t in b['trials'])
        windows = b['shortlisted'][0]['windows']
        official = [w for w in windows if w['vault'] == 'V3-Early' and not w['diagnostic']]
        assert {w['view'] for w in official} == {'original','other-half'}
        assert all(w['status'] == 'failed' and 'metrics' not in w for w in official)
        assert [w['p_holm'] for w in official] == [1., None]
        diagnostic, = [w for w in windows if w['diagnostic']]
        assert 'error' in diagnostic and 'p_holm' not in diagnostic


def test_mainboard_keeps_available_market_series_without_etf_pool(monkeypatch, tmp_path):
    from quant_research_observatory import blind_benchmarks
    candidate = pd.Series([1., 1.1], index=['2020-01-02','2020-01-03'])
    benchmarks = SimpleNamespace(for_dates=lambda days: {'nav': [
        {'date': day, 'csi300': value} for day, value in zip(days, [1.,1.03])]})
    def missing():
        raise FileNotFoundError()
    monkeypatch.setattr(blind_benchmarks, 'frozen_market', missing)
    result = blind_benchmarks.market_series('trend_mainboard', candidate, tmp_path, benchmarks)
    assert set(result) == {'csi300_etf'}
    assert result['csi300_etf']['metrics']['total_return'] == pytest.approx(.03)


def test_readback_checks_exact_cas_and_fallback_bytes(tmp_path):
    run, comp = '1'*32, '2'*64
    account = {'computation_id': comp, 'evidence': []}
    frame = pd.DataFrame(dict(trade_date=['2020-01-02','2020-01-03'], daily_return=[0., .01],
                              cash_cny=[100., 40.4], nav_cny=[100.,101.]))
    buf = BytesIO()
    frame.to_parquet(buf, index=False)
    raw = buf.getvalue()
    digest = sha256(raw).hexdigest()
    ref = dict(sha256=digest, bytes=len(raw), path=comp+'/daily_equity.parquet')
    account['evidence'].append(ref)
    cas = tmp_path/'quant_research/objects/sha256'/digest[:2]/digest[2:4]/digest
    audited = tmp_path/'runs/engineering'/run/'audited'/ref['path']
    for path in (audited, cas):
        path.parent.mkdir(parents=True)
        path.write_bytes(raw)
        assert read_account(tmp_path, run, account).exposure.tolist() == pytest.approx([0., .6])
        path.write_bytes(raw[:-1] + bytes([raw[-1]^1]))
        with pytest.raises(ValueError, match='摘要'):
            read_account(tmp_path, run, account)
    cas.write_bytes(raw)
    ref['bytes'] += 1
    with pytest.raises(ValueError, match='摘要'):
        read_account(tmp_path, run, account)


@pytest.mark.skipif(not os.getenv('BT_ARCHIVE_ROOT'), reason='requires engineering NAS')
def test_real_m3b_receipts_and_both_benchmark_groups():
    svc = DashboardService(reader=ObservatoryData())
    with TestClient(create_app(svc, start=False)) as client:
        assert MVP in [b['id'] for b in client.get(ROOT).json()['batches']]
        detail = client.get(f'{ROOT}/{MVP}').json()
        assert (detail['phase'], detail['c5'], detail['contamination_count']) == ('unsealed', 505, 0)
        assert detail['promotion_status'] == '仅研究留档' and set(detail['holm'].values()) == {1.}
        assert detail['counts'] == {'V1':13, 'V2':5, 'V3':6}
        assert len(detail['shortlisted']) == 3 and len(detail['trials']) == 18
        assert len([t for t in detail['trials'] if t.get('feedback', {}).get('threshold') == 'fail']) == 2
        assert detail['proposer_log'] and client.get(f'{ROOT}/{MVP}/candidates/missing/curves').status_code == 404
        assert detail['shortlisted'][0]['id'] == FIRST
        payload = client.get(f'{ROOT}/{MVP}/candidates/{FIRST}/curves').json()
        windows = {(w['vault'], w['diagnostic']):w for w in payload['windows']}
        assert payload['benchmark_groups'] == GROUPS
        assert {'liquidity_base', 'treasury_etf', 'aer255_live_base'} <= set(payload['default_benchmarks'])
        initial = windows['V1', False]
        assert set(initial['series']) == {'strategy', *LABELS}
        assert initial['annual_excess'].keys() == set(map(str, range(2018,2025)))
        strategy = initial['series']['strategy']
        assert strategy['metrics']['cash_ratio'] == pytest.approx(.437671354)
        live = initial['series']['aer255_live_base']
        i = strategy['dates'].index(live['dates'][0])
        assert live['dates'][0] == '2020-01-02' and live['nav'][0] == strategy['nav'][i]
        recent = windows['V3-Recent', False]['series']
        assert recent['aer255_live_base']['dates'][-1] == '2026-11-17'
        bank = recent['live_bank_income']
        assert bank['provenance']['trial_id'] == 'blind-live-bank-recent-20261210'
        assert bank['metrics']['sessions'] == 467 and bank['nav'][0] != 1.
        assert recent['strategy']['metrics']['total_return'] == pytest.approx(.1059, abs=.0001)
        early = windows['V3-Early', False]
        assert early['status'] == 'failed' and early['p_holm'] == 1. and 'series' not in early
        diag = windows['V3-Early', True]['series']
        assert 'aer255_live_base' not in diag and diag['strategy']['metrics']['sessions'] == 732
        assert diag['strategy']['metrics']['total_return'] == pytest.approx(.378181524)
        live_full = metrics(live_nav(svc.reader.store.archive_root).pct_change().fillna(0.))
        assert live_full['annual_return'] == pytest.approx(.07164944)
        assert live_full['max_drawdown'] == pytest.approx(-.15259030)


def test_observatory_blind_ui_uses_institutional_terminology_only():
    import re
    banned = re.compile(r'战役|决赛者|封榜|拆封|黑箱|神谕')
    root = WORKSPACE / 'src/quant_research_observatory'
    hits = []
    for path in root.rglob('*'):
        if path.is_file() and path.suffix in {'.py', '.js', '.html', '.css'}:
            text = path.read_text(encoding='utf-8')
            for lineno, line in enumerate(text.splitlines(), 1):
                if banned.search(line):
                    hits.append(f'{path.relative_to(root)}:{lineno}: {line.strip()}')
    assert hits == []


def test_generic_unsealed_batch_resolves_proposer_log(tmp_path):
    from quant_research_observatory.blind_research import BlindResearch
    log_dir = tmp_path / 'reports/blind-oracle-r104-20261210'
    log_dir.mkdir(parents=True)
    log_file = log_dir / 'r104d-aer17-offense-proposer-log.md'
    log_file.write_text('# sample log', encoding='utf-8')
    br = BlindResearch(SimpleNamespace(archive_root=tmp_path), None, tmp_path)
    assert br._report_file('r104d-aer17-offense', 'proposer-log.md') == '# sample log'
    assert br._report_file('../escape', 'proposer-log.md') is None


def test_live_entries_reject_changed_bytes_sizes_and_interior_gaps(tmp_path):
    days = pd.date_range('2025-01-02', periods=5).strftime('%Y-%m-%d')
    candidate = pd.Series([1., 1.05, 1.04, 1.06, 1.08], index=days)
    def write(name, dates):
        path = tmp_path/name
        pd.DataFrame({'trade_date': dates, 'daily_return': [.01]*len(dates)}).to_parquet(path)
        raw = path.read_bytes()
        return dict(path=name, start=dates[0], end=dates[-1], sessions=len(dates),
                    bytes=len(raw), daily_equity_sha256=sha256(raw).hexdigest(),
                    computation_id='id', scope='engineering', source='four-lane-rust',
                    trial_id=name, run_id='run', artifact_sha256='sha', coverage_note='test')
    partial = write('partial', days[1:])
    exact = write('exact', days)
    for entries in ([exact, partial], [partial, exact]):
        line = live_series(candidate, tmp_path, entries)
        assert line['provenance']['trial_id'] == 'exact' and line['nav'][0] == pytest.approx(1.01)
    assert live_series(candidate, tmp_path, [write('gap', days.delete(2))]) is None
    assert live_series(candidate, tmp_path, [dict(exact, bytes=exact['bytes']-1)]) is None
    path = tmp_path/'exact'
    raw = path.read_bytes()
    path.write_bytes(bytes([raw[0]^1]) + raw[1:])
    assert live_series(candidate, tmp_path, [exact]) is None
    overlap = live_series(candidate, tmp_path, [exact, partial])
    assert overlap['candidate_metrics']['total_return'] == pytest.approx(1.08/1.05-1)


@pytest.mark.skipif(not os.getenv('BT_ARCHIVE_ROOT'), reason='requires engineering NAS')
def test_manifest_and_live_market_comparisons_on_both_trend_adapters():
    from quant_research_observatory.blind_benchmarks import market_series
    manifest = json.loads(MANIFEST.read_bytes())
    archive = Path(os.environ['BT_ARCHIVE_ROOT'])
    assert set(manifest['accounts']) == set(GROUPS['live']) == {
        'aer255_live_base','live_aer_top1','live_aer228_gold_bond','live_t43_opening','live_fire_i9a3','live_bank_income'}
    for entries in manifest['accounts'].values():
        for entry in entries:
            m = metrics(ledger_returns(archive, entry))
            assert [entry['cagr'], entry['max_dd'], entry['sharpe']] == pytest.approx(
                [m['annual_return'], m['max_drawdown'], m['sharpe']])
    svc = DashboardService(reader=ObservatoryData())
    days = ['2025-01-02', '2025-01-03', '2025-01-06']
    for adapter in ('trend_etf', 'trend_mainboard'):
        data = market_series(adapter, pd.Series([1.,1.02,1.01], index=days), archive, svc.benchmarks)
        assert set(data) == set(LABELS) - {'pool_equal_weight', 'liquidity_base'}
    with TestClient(create_app(svc, start=False)) as client:
        url = '/api/blind-research/lanes'
        catalog = {l['id']: l for l in client.get(url).json()['lanes']}
        lane = client.get(url+'/aer_etf').json()
        board = lane['leaderboard']
        assert len(board) == catalog['aer_etf']['shortlisted_count']
        assert {r['batch_id'] for r in board} >= {MVP, 'r104d-aer17-offense'}
        returns = [next(w['metrics']['annual_return'] for w in r['windows'] if w['vault']=='V1') for r in board]
        assert returns == sorted(returns, reverse=True)
        assert all(r['batch_phase'] == 'unsealed' for r in board)
        assert lane['best_verified']['v1']['annual_return'] == returns[0]


def test_pool_marks_only_disclosed_suspensions():
    days = pd.Index(['2020-01-02','2020-01-03','2020-01-06'])
    prices = pd.DataFrame({'a':[10., None, 11.], 'b':[20., 22., 22.]}, index=days)
    halts = pd.DataFrame(False, index=days, columns=prices.columns)
    assert pool_levels(prices, halts, days).empty
    halts.at[days[1], 'a'] = True
    assert pool_levels(prices, halts, days).tolist() == pytest.approx([1., 1.05, 1.10])
    assert pool_levels(prices.drop(days[1]), halts, days).empty


def test_exclusions_are_qualification_not_rewritten_trial_results(monkeypatch, tmp_path):
    store = LedgerFixture(tmp_path, 'unsealed')
    svc = DashboardService(reader=SimpleNamespace(store=store), benchmarks=BenchmarkStore(store))
    svc.blind_research.installation = ('qr_bt_eng_fixture_', tmp_path)
    excluded = next(r for r in AUDIT['trials'] if r['vault'] == 'V1' and r['id'] not in store.state['finalists'])
    evidence = dict(reason='Whole-panel reduction', evidence_ref='fixture://technical-review')
    store.state['qualification_exclusions'] = {excluded['definition']: evidence}
    before = deepcopy(store.state)
    monkeypatch.setattr(svc.blind_research, '_accounts', lambda *a: (_ for _ in ()).throw(ValueError('offline')))
    with TestClient(create_app(svc, start=False)) as client:
        detail = client.get(f'{ROOT}/{MVP}').json()
        trial = next(r for r in detail['trials'] if r['id'] == excluded['id'])
        assert trial['status'] == excluded['status'] and trial['feedback'] == excluded['feedback']
        assert trial['qualification'] == dict(status='excluded', **evidence)
        assert [c['id'] for c in detail['shortlisted']] == store.state['finalists']
        assert detail['technical_exclusion_count'] == 1 and detail['technical_exclusion_reasons'] == [evidence['reason']]
        assert detail['counts'] == before['counts']
        assert store.state == before


def test_r107_editorial_notes_cannot_override_central_status_metrics_or_lock(tmp_path):
    from quant_research_observatory.blind_research import BlindResearch
    root = tmp_path / 'reports/blind-oracle-r107-20261211'
    root.mkdir(parents=True)
    notes = json.loads((WORKSPACE / 'reports/blind-oracle-r107-20261211/website-summary.json').read_bytes())
    notes['paths'][0].update(status='fake complete', annual_return=9.9)
    (root / 'website-summary.json').write_text(json.dumps(notes), encoding='utf8')
    report = root / notes['paths'][0]['reports'][0]['path']
    report.parent.mkdir()
    report.write_text('private original report', encoding='utf8')
    (root / 'pit').mkdir()
    (root / 'pit/evidence-ref.json').write_text('{"admitted":false}', encoding='utf8')
    service = BlindResearch(None, None, tmp_path)
    batch = dict(id=notes['paths'][0]['campaign'], phase='sealed', promotion_status='探索/锁定中')
    assert service._round_summary([], []) is None
    locked = service._round_summary([batch], [])
    a, b, c, pit = locked['paths']
    assert a['status'] == '探索/锁定中' and not a['reports'] and not a['comparisons']
    assert 'private original report' not in json.dumps(locked)
    assert c['status'] == '待完成' and 'batch' not in c
    assert pit['status'] == '数据缺口 · 未准入'
    batch.update(phase='unsealed', promotion_status='仅研究留档')
    candidate = dict(id='trial', definition='digest', batch_id=batch['id'], windows=[
        dict(vault='V1', status='done', metrics={'annual_return': .24})])
    opened = service._round_summary([batch], [candidate])['paths'][0]
    assert opened['status'] == '仅研究留档'
    assert opened['comparisons'][0]['v1']['annual_return'] == .24
    assert opened['reports'][0]['text'] == 'private original report'
    assert '9.9' not in json.dumps(opened)
