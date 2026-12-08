import hashlib
import json
from pathlib import Path

import pytest

from quant_research_observatory.data import ObservatoryData, cohort_name, comparable_group, project_index, summarize


LANE = 'bank_fire_cashflow'


def fixture_index():
    task = {'record_key': LANE + '/run', 'revision': 'rev', 'lane': LANE, 'run_id': 'run',
            'scope': 'historical_supplement', 'started_at': '2026-01-01', 'mandate_sha256': 'a' * 64,
            'flow_identity': {k: 'a' * 64 for k in ('runner.py','continuity/session.py','adapters/storage.py')},
            'period_windows': [
                {'cohort': 'cash_start_2020', 'start': '2020-01-02', 'end': '2020-12-31'},
                {'cohort': 'cash_start_2021', 'start': '2021-01-02', 'end': '2021-12-31'}]}
    member = {'lane': LANE, 'candidate_id': 'cid', 'aliases': ['ORIGINAL', 'RETRY'],
              'formula_keys': ['formula'], 'definition_records': [], 'manifest_ref': {'sha256': 'a' * 64}}
    comparisons = [{'record_key': task['record_key'], 'candidate_id': 'cid', 'comparison_id': 'c' + str(i),
                    'item_id': 'ORIGINAL', 'name': 'Original', 'formula_key': 'formula',
                    'trial_id': 'trial', 'plan_hash': 'b' * 64, 'provider_id': 'c' * 64,
                    'mandate_sha256': 'a' * 64, 'candidate_normal_id': 'd' * 64,
                    'start': str(year) + '-01-02', 'end': str(year) + '-12-31'}
                   for i, year in enumerate([2020, 2021])]
    deliveries = [{'record_key': task['record_key'], 'comparison_id': 'c0', 'status': 'completed',
                   'result_ref': {'sha256': 'b' * 64}},
                  {'record_key': task['record_key'], 'comparison_id': 'c1', 'status': 'blocked'},
                  {'record_key': task['record_key'], 'comparison_id': 'c1', 'status': 'completed',
                   'item_id': 'c1:economic-review',
                   'economic_review_ref': {'sha256': 'c' * 64}}]
    return project_index([task], comparisons + [comparisons[0]], deliveries, [member, member])


def test_cohorts_retries_and_duplicate_members_do_not_add_strategies():
    snapshot = fixture_index()
    assert len(snapshot['strategies']) == 1
    assert len(snapshot['comparisons']) == 2
    strategy = snapshot['strategies'][0]
    assert strategy['item_ids'] == ['ORIGINAL', 'RETRY']
    assert {p['cohort'] for p in strategy['periods']} == {'cash_start_2020', 'cash_start_2021'}
    assert strategy['metrics']['annual_return'] is None
    assert strategy['qualified'] is None
    # A completed review of a blocked experiment cannot turn it into success.
    assert snapshot['comparisons'][1]['status'] == 'blocked'
    assert snapshot['comparisons'][1]['economic_review'] is True


def test_rank_groups_never_merge_dates_capital_or_base():
    row = {'lane': LANE, 'start': '2020-01-02', 'end': '2026-09-30',
           'initial_cash': 1_000_000, 'base_account_id': 'base'}
    assert comparable_group(row) != comparable_group({**row, 'end': '2025-12-31'})
    assert comparable_group(row) != comparable_group({**row, 'initial_cash': 100_000})
    assert comparable_group(row) != comparable_group({**row, 'base_account_id': 'other'})


def test_calendar_year_and_cross_year_slices_require_exact_frozen_plan():
    assert cohort_name('2020-06-01', '2020-12-31') == 'custom_2020-06-01_2020-12-31'
    assert cohort_name('2020-01-02', '2026-09-30') == 'custom_2020-01-02_2026-09-30'
    windows = [{'cohort': 'continuous', 'start': '2020-01-02', 'end': '2026-09-30'}]
    assert cohort_name('2020-01-02', '2026-09-30', windows) == 'continuous'
    assert cohort_name('2020-01-02', '2026-09-29', windows).startswith('custom_')


def test_full_periods_requires_eight_reviewed_windows_at_same_capital():
    snapshot = fixture_index()
    windows = [{'cohort': 'cash_start_' + str(year), 'start': str(year) + '-01-02',
                'end': str(year) + '-12-31'} for year in range(2020, 2027)]
    windows.append({'cohort': 'continuous', 'start': '2020-01-02', 'end': '2026-12-31'})
    snapshot['tasks'][0]['period_windows'] = windows
    template = snapshot['comparisons'][0]
    snapshot['comparisons'] = [{**template, **window, 'status': 'completed',
                                'economic_review': True, 'initial_cash': 1_000_000}
                               for window in windows]
    summarize(snapshot)
    assert snapshot['strategies'][0]['full_period_coverage'] is True
    snapshot['comparisons'][0]['initial_cash'] = 100_000
    summarize(snapshot)
    assert snapshot['strategies'][0]['full_period_coverage'] is False
    snapshot['comparisons'][0]['initial_cash'] = 1_000_000
    snapshot['comparisons'][0]['economic_review'] = False
    summarize(snapshot)
    assert snapshot['strategies'][0]['full_period_coverage'] is False


def test_review_of_a_failed_attempt_cannot_complete_an_unreviewed_success():
    snapshot = fixture_index()
    original = snapshot['comparisons'][0]
    original['economic_review'] = False
    snapshot['comparisons'].append({**original, 'status': 'failed', 'economic_review': True})
    summarize(snapshot)
    period = next(p for p in snapshot['strategies'][0]['periods'] if p['cohort'] == original['cohort'])
    assert period['status'] == 'completed'
    assert period['economic_review'] is False


def write_ref(tmp_path, name, value):
    path = tmp_path / name
    raw = json.dumps(value).encode()
    path.write_bytes(raw)
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest()}


def result_fixture(tmp_path, *, base_cash=1_000_000):
    identity = {'initial_cash': 1_000_000, 'account_window': {'start': '2020-01-02', 'end': '2020-12-31'},
                'cost': 1, 'delay': 1, 'withdrawal': False, 'engine': 'SignalFire', 'sources': {'market': 'frozen'}}
    result = {'delivery_comparison_id': 'cmp', 'accounts': {
        'candidate': {'account_id': 'candidate', 'identity': identity, 'audit': {'status': 'passed'}}}, 'base_accounts': {
        'base:candidate': {'account_id': 'base', 'identity': {**identity, 'initial_cash': base_cash}, 'audit': {'status': 'passed'}}},
        'account_metrics': {'candidate': {'annual_return': -.03, 'max_drawdown': -.10}},
        'base_comparisons': {'base:candidate': {'control': {'annual_return': -.05}}},
        'native_qualification': {'eligible': False}, 'status': 'completed'}
    ref = write_ref(tmp_path, 'result.json', result)
    row = {'lane': LANE, 'comparison_id': 'cmp', 'candidate_role': 'candidate', 'result_ref': ref,
           'start': '2020-01-02', 'end': '2020-12-31', 'initial_cash': 1_000_000}
    return row


def test_actual_same_cohort_base_and_negative_metrics_are_preserved(tmp_path):
    repo = ObservatoryData(store=object())
    result = repo._result_projection(result_fixture(tmp_path))
    assert result['comparability'] == 'same_cohort_base'
    assert result['metrics']['annual_return'] == -.03
    assert result['metrics']['max_drawdown'] == -.10
    assert result['metrics']['annual_volatility'] is None
    assert result['metrics']['excess_base'] == pytest.approx(.02)
    assert result['qualified'] is False


def test_mismatched_base_capital_is_not_comparable(tmp_path):
    result = ObservatoryData(store=object())._result_projection(result_fixture(tmp_path, base_cash=100_000))
    assert result['comparability'] == 'unverified_base_identity'
    assert result['base_metrics']['annual_return'] is None
    assert result['metrics']['excess_base'] is None


def test_aer_colon_normal_base_pair_metrics_are_not_lost(tmp_path):
    row = result_fixture(tmp_path)
    raw = json.loads(Path(row['result_ref']['path']).read_text())
    raw['accounts']['candidate:normal'] = raw['accounts'].pop('candidate')
    raw['base_accounts']['base:candidate:normal'] = raw['base_accounts'].pop('base:candidate')
    raw['account_metrics'] = {}
    raw['base_comparisons']['base:candidate:normal'] = raw['base_comparisons'].pop('base:candidate')
    raw['base_comparisons']['base:candidate:normal']['candidate'] = {'annual_return': .0730978300853431}
    row['result_ref'] = write_ref(tmp_path, 'aer.json', raw)
    row['candidate_role'] = 'candidate:normal'
    result = ObservatoryData(store=object())._result_projection(row)
    assert result['metrics']['annual_return'] == .0730978300853431
    assert result['base_metrics']['annual_return'] == -.05


def test_blocked_implementation_failure_is_not_a_source_gap(tmp_path):
    row = result_fixture(tmp_path)
    raw = {'delivery_comparison_id': row['comparison_id'], 'status': 'blocked',
           'reason': 'EvidenceError: implementation: required new-rule participation failed; account preserved'}
    row['result_ref'] = write_ref(tmp_path, 'failure.json', raw)
    result = ObservatoryData(store=object())._result_projection(row)
    assert result['status'] == 'failed'
    assert result['failure_kind'] == 'implementation'
    assert result['result_status'] == 'blocked'
    assert result['metrics']['annual_return'] is None
    raw['reason'] = 'Unknown blocking condition'
    row['result_ref'] = write_ref(tmp_path, 'unknown.json', raw)
    result = ObservatoryData(store=object())._result_projection(row)
    assert result['status'] == 'blocked'
    assert result['failure_kind'] is None


def test_revision_token_reads_only_heads_and_latest_event_signatures():
    from contextlib import contextmanager
    class Cursor:
        def __init__(self):
            self.calls = []
            self.revision = 'event-one'
        def __enter__(self): return self
        def __exit__(self, *args): return None
        def execute(self, sql, values=()):
            self.calls.append((sql, values))
            if sql.startswith('SELECT record_key'):
                self.description = [('record_key',), ('revision',)]
                self.rows = [('lane/task', 'task-revision')]
            elif sql.startswith('SELECT e.stream_key'):
                self.description = [('stream_key',), ('seq',), ('sha256',)]
                self.rows = [('lane:' + LANE, 1, self.revision)]
        def fetchall(self): return self.rows
    class Connection:
        def __init__(self, cursor): self.cursor_object = cursor
        def cursor(self): return self.cursor_object
    class Store:
        prefix = 'qr_'
        cursor = Cursor()
        @contextmanager
        def connection(self): yield Connection(self.cursor)
    store = Store()
    repo = ObservatoryData(store)
    first = repo.revision_token()
    assert first == repo.revision_token()
    store.cursor.revision = 'event-two'
    assert first != repo.revision_token()
    assert all('body' not in sql and 'JSON_' not in sql and 'qr_record' not in sql
               for sql, _ in store.cursor.calls)
    selects = [sql for sql, _ in store.cursor.calls if sql.startswith('SELECT')]
    assert len(selects) == 6
    assert all('MAX(seq)' in sql for sql in selects[1::2])


def test_obsolete_or_changed_local_reference_resolves_exact_sha(tmp_path):
    ref = write_ref(tmp_path, 'archive.json', {'original': True})
    original_path = ref['path']
    class Store:
        def resolve(self, sha):
            assert sha == ref['sha256']
            return Path(original_path)
    repo = ObservatoryData(store=Store())
    assert repo._json({**ref, 'path': str(tmp_path / 'removed-worktree.json')}) == {'original': True}
    changed = tmp_path / 'changed.json'
    changed.write_text('{"original":false}', encoding='utf8')
    assert repo._json({**ref, 'path': str(changed)}) == {'original': True}


def test_manifest_only_yields_nav_reference_without_loading_account_tables(tmp_path):
    manifest = write_ref(tmp_path, 'manifest.json', {'tables': {
        'daily_equity': {'file': 'daily_equity.parquet', 'sha256': 'f' * 64}}})
    class Store:
        def resolve(self, sha):
            assert sha == manifest['sha256']
            return Path(manifest['path'])
    repo = ObservatoryData(store=Store())
    descriptor = repo._account_ref({'account_root': str(tmp_path / 'removed')},
        {'account_id': 'account', 'manifest_sha256': manifest['sha256']})
    assert descriptor['nav_ref']['sha256'] == 'f' * 64
    assert descriptor['nav_ref']['path'].endswith('daily_equity.parquet')

def test_moved_original_is_verified_when_absent_from_the_catalog(tmp_path, monkeypatch):
    from hashlib import sha256
    from types import SimpleNamespace
    from quant_research_observatory import data

    old, current = tmp_path / "retired", tmp_path / "current"
    current.mkdir()
    path = current / "result.json"
    path.write_bytes(b'{"value":3}')
    monkeypatch.setattr(data, "_OLD_ARCHIVE_ROOT", old)
    monkeypatch.setattr(data, "_MOVED_ARCHIVE_ROOT", current)
    def missing(digest):
        raise ValueError("unregistered object")
    reader = data.ObservatoryData(SimpleNamespace(archive_root=current, resolve=missing), cache_frozen_reads=True)
    ref = {"path": str(old / path.name), "sha256": sha256(path.read_bytes()).hexdigest()}
    assert reader._json(ref) == {"value": 3}
    import pytest
    with pytest.raises(ValueError, match="unregistered"):
        reader._json({**ref, "sha256": "0" * 64})
