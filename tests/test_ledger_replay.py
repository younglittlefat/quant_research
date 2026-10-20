"""Read ownership and full-chain integrity, independent of the backing store."""
from copy import deepcopy
import json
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
    original_hash = module.canonical_hash
    original_rows = ledger._rows
    monkeypatch.setattr(ledger, '_rows', lambda con: (fetches.append(con), original_rows(con))[1])
    monkeypatch.setattr(module, 'canonical_hash', lambda event: (hashes.append(event['sequence']), original_hash(event))[1])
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
