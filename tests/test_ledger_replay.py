"""Read ownership and full-chain integrity, independent of the backing store."""
from copy import deepcopy
import json
import weakref
import pytest
from quant_research.continuity.ledger import ResearchLedger, _diff, reuse_verified_ledger_reads
from quant_research.core.experiment import canonical_hash, EvidenceError


class RowsLedger(ResearchLedger):
    def __init__(self, rows):
        self.rows = rows

    def _rows(self, connection):
        return iter(self.rows)


def chain():
    states = [
        {'nested': {'rows': [{'value': [1, 2]}], 'remove': {'x': []}}, 'flag': 0},
        {'nested': {'rows': [{'value': [1, 2]}, {'value': [3]}], 'remove': {'x': []}}, 'flag': 0},
        {'nested': {'rows': [{'value': [1, 2, 9]}, {'value': [3]}]}, 'flag': {'now': [4]}},
    ]
    rows = []; previous = None; before = None
    for seq, state in enumerate(states, 1):
        event = {'sequence': seq, 'previous': previous, 'changes': _diff(before, state)}
        digest = canonical_hash(event)
        rows.append((seq, json.dumps(event), digest)); previous = digest; before = state
    return rows, states[-1]


def test_decoded_changes_remain_owned_by_one_read():
    rows, expected = chain(); original_rows = deepcopy(rows)
    ledger = RowsLedger(rows)
    first, head, sequence = ledger._read(None)
    assert first == expected and head == rows[-1][2] and sequence == 3
    first['nested']['rows'][0]['value'].append('external mutation')
    first['flag']['now'].clear()
    second, _, _ = ledger._read(None)
    assert second == expected and rows == original_rows
    assert second['nested']['rows'] is not first['nested']['rows']


@pytest.mark.parametrize('damage', ['body', 'rehash_old_event', 'sequence', 'previous'])
def test_previous_success_does_not_skip_any_chain_validation(damage):
    rows, expected = chain(); ledger = RowsLedger(rows)
    assert ledger._read(None)[0] == expected
    seq, body, digest = rows[0]
    event = json.loads(body)
    if damage in ('body', 'rehash_old_event'):
        event['changes'][0]['value']['flag'] = 99
    elif damage == 'sequence':
        event['sequence'] = 99
    else:
        event['previous'] = 'changed'
    if damage != 'body': digest = canonical_hash(event)
    rows[0] = (seq, json.dumps(event), digest)
    with pytest.raises(EvidenceError, match='ledger (chain|sequence) changed'):
        ledger._read(None)


def test_scoped_reads_fetch_again_and_return_independent_state(monkeypatch):
    rows, expected = chain(); ledger = RowsLedger(rows)
    fetches = []; hashes = []
    import quant_research.continuity.ledger as module
    original_hash = module._event_hash
    original_rows = ledger._rows
    monkeypatch.setattr(ledger, '_rows', lambda con: (fetches.append(con), original_rows(con))[1])
    monkeypatch.setattr(module, '_event_hash', lambda event: (hashes.append(event['sequence']), original_hash(event))[1])
    with reuse_verified_ledger_reads():
        first, _, _ = ledger._read('first transaction')
        first['nested']['rows'][0]['value'].append('external mutation')
        with reuse_verified_ledger_reads():
            second, _, _ = ledger._read('second transaction')
        second['flag']['now'].clear()
        third, _, _ = ledger._read('third transaction')
        assert third == expected
        assert hashes == [1, 2, 3]
    ledger._read('outside scope')
    assert hashes == [1, 2, 3, 1, 2, 3]
    assert fetches == ['first transaction','second transaction','third transaction','outside scope']


@pytest.mark.parametrize('damage', ['body', 'rehash_old_event', 'sequence', 'previous', 'digest', 'missing_middle', 'reorder'])
def test_scoped_read_rejects_fresh_authoritative_corruption(damage):
    rows, expected = chain(); ledger = RowsLedger(rows)
    with reuse_verified_ledger_reads():
        assert ledger._read(None)[0] == expected
        assert ledger._read(None)[0] == expected
        seq, body, digest = rows[0]; event = json.loads(body)
        if damage in ('body','rehash_old_event'):
            event['changes'][0]['value']['flag'] = 99
        elif damage == 'sequence':event['sequence'] = 99
        elif damage == 'previous':event['previous'] = 'changed'
        elif damage == 'digest':digest = 'changed'
        if damage in ('rehash_old_event','sequence','previous'):digest = canonical_hash(event)
        rows[0] = (seq, json.dumps(event), digest)
        if damage == 'missing_middle':rows.pop(1)
        elif damage == 'reorder':rows[0],rows[1] = rows[1],rows[0]
        with pytest.raises(EvidenceError, match='ledger (chain|sequence) changed'):
            ledger._read(None)


def test_scoped_read_observes_valid_append_truncation_and_another_stream():
    rows, expected = chain(); ledger = RowsLedger(rows)
    with reuse_verified_ledger_reads():
        assert ledger._read(None)[0] == expected
        updated = deepcopy(expected);updated['flag'] = 'new central event'
        event = {'sequence':4,'previous':rows[-1][2],'changes':_diff(expected,updated)}
        rows.append((4,json.dumps(event),canonical_hash(event)))
        assert ledger._read(None) == (updated,rows[-1][2],4)
        assert RowsLedger(rows[:1])._read(None)[2] == 1
        assert ledger._read(None)[0] == updated
        rows.pop()
        assert ledger._read(None) == (expected,rows[-1][2],3)
        assert RowsLedger([])._read(None) == (None,None,0)


def test_scope_releases_projection_after_error():
    rows, expected = chain(); ledger = RowsLedger(rows)
    with pytest.raises(RuntimeError):
        with reuse_verified_ledger_reads():
            assert ledger._read(None)[0] == expected
            raise RuntimeError('caller failed')
    # The normal path must decode again, even after a prior successful scope.
    seq, body, digest = rows[0]
    rows[0] = (seq, body+'corrupt', digest)
    with pytest.raises(json.JSONDecodeError):ledger._read(None)


def test_scoped_snapshot_preserves_json_types_order_and_float_bits():
    import struct
    expected={'中文':['a',None,True,False,2**90,1.0,-0.0,0.1], 'second': {'z':1,'a':2}}
    event={'sequence':1,'previous':None,'changes':_diff(None,expected)}
    ledger=RowsLedger([(1,json.dumps(event,ensure_ascii=False),canonical_hash(event))])
    with reuse_verified_ledger_reads():
        cold,_,_=ledger._read(None)
        warm,_,_=ledger._read(None)
    assert cold==warm==expected and list(warm)==list(expected)
    assert list(warm['second'])==['z','a']
    assert [type(x) for x in warm['中文']]==[type(x) for x in expected['中文']]
    for i in [5,6,7]:assert struct.pack('!d',warm['中文'][i])==struct.pack('!d',expected['中文'][i])


def test_scope_rejects_fingerprint_body_disagreement():
    import hashlib
    rows, _ = chain()
    class SignedLedger(RowsLedger):
        def _row_signatures(self, con):
            return [(n,d,hashlib.sha256(b.encode('utf-8')).hexdigest()) for n,b,d in rows[:-1]]
    with reuse_verified_ledger_reads(), pytest.raises(EvidenceError,match='fingerprint differs'):
        SignedLedger(rows)._read(None)


def test_chunked_ledger_encoding_preserves_original_json_bytes_and_hash():
    from quant_research.continuity.ledger import _event_hash, _json_chunks
    value = {'unicode': ['历史', '🧮', '\\', '\n', '\u0000'],
             'numbers': [2**90, 1.0, -0.0, 1e-30, 1e30, 0.1],
             'history': [{'z': list(range(1500)), 'a': '保留'} for _ in range(40)],
             'types': [True, False, None, {}, []]}
    for ordered in (False, True):
        expected = json.dumps(value, sort_keys=ordered, ensure_ascii=False,
                              allow_nan=False, separators=(',', ':')).encode('utf8')
        actual = b''.join(chunk.encode('utf8') for chunk in _json_chunks(value, sort_keys=ordered))
        assert actual == expected
    assert _event_hash(value) == canonical_hash(value)
    for invalid in (float('nan'), float('inf'), -float('inf')):
        with pytest.raises(ValueError):
            _event_hash({'value': invalid})


def test_fingerprinted_cold_read_streams_raw_rows_and_closes_on_corruption():
    import hashlib
    rows, expected = chain()
    references, closed, peaks = [], [], []

    class Body(str):
        pass

    class StreamingLedger(RowsLedger):
        def _row_signatures(self, con):
            return [(n, d, hashlib.sha256(b.encode('utf8')).hexdigest()) for n, b, d in self.rows]

        def _rows(self, con):
            try:
                for n, raw, digest in self.rows:
                    body = Body(raw)
                    references.append(weakref.ref(body))
                    peaks.append(sum(ref() is not None for ref in references))
                    yield n, body, digest
                    del body
            finally:
                closed.append(True)

    ledger = StreamingLedger(rows)
    with reuse_verified_ledger_reads():
        assert ledger._read(None)[0] == expected
        assert max(peaks) <= 2 and closed == [True]
        assert ledger._read(None)[0] == expected
        assert closed == [True]  # Fresh signatures matched; no raw-body fetch.
        n, body, digest = rows[0]
        rows[0] = (n, body+'invalid', digest)
        with pytest.raises(json.JSONDecodeError):
            ledger._read(None)
        assert closed == [True, True]


def test_mysql_event_rows_share_locked_connection_and_release_stream_cursor(tmp_path):
    from types import SimpleNamespace
    from pymysql.cursors import SSCursor
    from quant_research.adapters.central import CentralStore
    events, _ = chain()
    calls = []

    class StreamingCursor:
        def __enter__(self):
            calls.append('enter'); return self
        def __exit__(self, *args):
            calls.append('closed')
        def execute(self, sql, parameters):
            calls.append((sql, parameters))
        def __iter__(self):
            return iter(events)

    def cursor(kind):
        assert kind is SSCursor
        calls.append('same_connection')
        return StreamingCursor()

    locked_cursor = SimpleNamespace(connection=SimpleNamespace(cursor=cursor))
    store = CentralStore(prefix='qr_fixture_', archive_root=tmp_path/'archive')
    result = store.stream_rows(locked_cursor, 'fixture:bounded')
    assert next(result) == events[0]
    assert calls[0] == 'same_connection' and calls[1] == 'enter'
    assert calls[2][1] == ('fixture:bounded',)
    result.close()
    assert calls[-1] == 'closed'


def seeded_ledger(tmp_path):
    ledger = ResearchLedger(tmp_path/'owned-state.sqlite')
    state = {'mode': 'broad_search', 'notifications': [],
             'history': [{'values': list(range(32))} for _ in range(512)]}
    event = {'sequence': 1, 'previous': None, 'changes': _diff(None, state)}
    with ledger._transaction() as con:
        ledger._insert(con, 1, json.dumps(event), canonical_hash(event))
    return ledger, state


def test_change_releases_original_before_receipt_copy_and_preserves_ownership(tmp_path, monkeypatch):
    ledger, expected = seeded_ledger(tmp_path)
    references, peaks, action_states = [], [], []

    class OwnedState(dict):
        def __init__(self, value=()):
            super().__init__(value)
            references.append(weakref.ref(self))
            peaks.append(sum(ref() is not None for ref in references))

        def __deepcopy__(self, memo):
            result = OwnedState()
            memo[id(self)] = result
            result.update(deepcopy(dict(self), memo))
            return result

    read, save = ledger._read, ledger._save

    def owned_read(con):
        state, head, sequence = read(con)
        return OwnedState(state), head, sequence

    def owned_save(con, state, *args, **kwargs):
        assert sum(ref() is not None for ref in references) == 1
        assert kwargs['changes'] == _diff(expected, state)
        return save(con, state, *args, **kwargs)

    def change(state):
        action_states.append(state)
        state['history'][0]['values'].append(99)
        return state['history'][0]

    monkeypatch.setattr(ledger, '_read', owned_read)
    monkeypatch.setattr(ledger, '_save', owned_save)
    receipt = ledger._change('fixture_change', {'source': 'fixture'}, change)
    # The normal write has at most the action state plus either its before image
    # or its independently owned receipt, across the complete lifecycle.
    assert max(peaks) == 2
    assert receipt['state'] is not action_states[0]
    assert receipt['result'] is action_states[0]['history'][0]
    receipt['state']['history'][0]['values'].append('receipt mutation')
    receipt['result']['values'].append('result mutation')
    restored = ledger.status()
    assert restored['sequence'] == receipt['sequence'] == 2
    assert restored['sha256'] == receipt['sha256']
    assert restored['state']['history'][0]['values'] == [*range(32), 99]
    assert 'result mutation' not in receipt['state']['history'][0]['values']
    assert 'receipt mutation' not in receipt['result']['values']


def test_change_budget_pause_restores_original_state_and_commits_chain(tmp_path):
    from quant_research.continuity.contracts import BudgetExhausted
    ledger, expected = seeded_ledger(tmp_path)

    def over_budget(state):
        state['history'][0]['values'].append('uncommitted mutation')
        state['notifications'].append({'unexpected': True})
        raise BudgetExhausted('continuity', 'fixture budget exhausted')

    with pytest.raises(BudgetExhausted, match='fixture budget exhausted'):
        ledger._change('budget_fixture', {}, over_budget)
    restored = ledger.status()
    assert restored['sequence'] == 2
    assert restored['state']['history'] == expected['history']
    assert restored['state']['mode'] == 'paused'
    assert len(restored['state']['notifications']) == 1
    assert restored['state']['notifications'][0]['mode'] == 'paused'
    assert 'review the exhausted budget' in restored['state']['resume_condition']
    with ledger._transaction() as con:
        rows = list(ledger._rows(con))
    event = json.loads(rows[-1][1])
    assert event['previous'] == rows[0][2]
    assert canonical_hash(event) == rows[-1][2]
    assert event['operation'] == 'budget_fixture'


@pytest.mark.parametrize('failure_stage', ['action', 'save'])
def test_change_exception_rolls_back_mutation_and_event_insert(tmp_path, monkeypatch, failure_stage):
    ledger, _ = seeded_ledger(tmp_path)
    before = ledger.status()
    insert = ledger._insert

    def failed_insert(*args):
        insert(*args)
        raise RuntimeError('fixture insert rollback')

    def change(state):
        state['history'][0]['values'].append('uncommitted mutation')
        if failure_stage == 'action':
            raise RuntimeError('fixture action rollback')

    if failure_stage == 'save':
        monkeypatch.setattr(ledger, '_insert', failed_insert)
    with pytest.raises(RuntimeError, match='fixture .* rollback'):
        ledger._change('failed_fixture', {}, change)
    assert ledger.status() == before


def test_mysql_save_forwards_precomputed_changes_with_owned_receipt(tmp_path):
    from types import SimpleNamespace
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    ledger = MySQLResearchLedger('equity_market_neutral', workspace=tmp_path,
                                store=SimpleNamespace(prefix='qr_fixture_'))
    inserted = []
    ledger._insert = lambda con, sequence, body, digest: inserted.append((sequence, body, digest))
    state = {'counter': 2, 'nested': {'value': [1]}}
    changes = [{'path': ['counter'], 'value': 2}]
    receipt = ledger._save(None, state, 'fixture', {}, 'prior', 4, changes=changes)
    sequence, body, digest = inserted[0]
    event = json.loads(body)
    assert sequence == event['sequence'] == 5
    assert event['changes'] == changes and event['previous'] == 'prior'
    assert canonical_hash(event) == digest == receipt['sha256']
    receipt['state']['nested']['value'].append(9)
    assert state['nested']['value'] == [1]


def tracked_status_reads(monkeypatch, ledger):
    references = []
    status = ledger.status

    class OwnedState(dict):
        pass

    def owned_status():
        response = status()
        response['state'] = OwnedState(response['state'])
        references.append(weakref.ref(response['state']))
        return response

    monkeypatch.setattr(ledger, 'status', owned_status)
    return references


def test_campaign_releases_read_states_before_pool_accounts(tmp_path, monkeypatch):
    from quant_research.continuity import provider_binding
    from test_campaign_delivery import campaign_case, run
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch)
    references = tracked_status_reads(monkeypatch, ledger)
    campaign_accounts = provider_binding.campaign_accounts
    observed = []

    def released_accounts(*args, **kwargs):
        assert references and all(ref() is None for ref in references)
        observed.append(True)
        return campaign_accounts(*args, **kwargs)

    monkeypatch.setattr(provider_binding, 'campaign_accounts', released_accounts)
    assert run(ledger, adapter, root)[0]['status'] == 'completed'
    assert observed == [True]


def test_role_batch_releases_states_before_settlement_and_dispatch(tmp_path, monkeypatch):
    from quant_research.continuity import cohort_batch
    from quant_research_signal_runtime import role_batch
    from test_signal_role_batch import role_case
    ledger, plan_ref, _, _ = role_case(tmp_path, monkeypatch)
    references = tracked_status_reads(monkeypatch, ledger)
    settle, dispatch = cohort_batch.settle, cohort_batch.dispatch
    observed = []

    def released_settle(*args, **kwargs):
        assert references and all(ref() is None for ref in references)
        observed.append('settle')
        return settle(*args, **kwargs)

    def released_dispatch(*args, **kwargs):
        assert references and all(ref() is None for ref in references)
        observed.append('dispatch')
        return dispatch(*args, **kwargs)

    monkeypatch.setattr(cohort_batch, 'settle', released_settle)
    monkeypatch.setattr(cohort_batch, 'dispatch', released_dispatch)
    assert role_batch.run(ledger, plan_ref=plan_ref)['status'] == 'completed'
    assert observed == ['settle', 'dispatch']


def test_role_batch_rejects_mandate_changed_during_settlement(tmp_path, monkeypatch):
    from quant_research.continuity import cohort_batch
    from quant_research.continuity.session import reference
    from quant_research_signal_runtime import role_batch
    from test_signal_role_batch import role_case
    ledger, plan_ref, _, _ = role_case(tmp_path, monkeypatch)
    settle = cohort_batch.settle
    dispatched = []

    def revise_during_settlement(*args, **kwargs):
        result = settle(*args, **kwargs)
        mandate = deepcopy(ledger.mandate(ledger.status()['state']))
        mandate['objective'] += ' Changed during settlement.'
        ledger.revise({'mandate': mandate, 'reason': 'Fixture concurrent mandate revision',
                       'authorization_ref': reference(tmp_path/'prices.csv')})
        return result

    monkeypatch.setattr(cohort_batch, 'settle', revise_during_settlement)
    monkeypatch.setattr(cohort_batch, 'dispatch', lambda *a, **k: dispatched.append(True))
    with pytest.raises(EvidenceError, match='mandate changed during settlement'):
        role_batch.run(ledger, plan_ref=plan_ref)
    assert dispatched == []
