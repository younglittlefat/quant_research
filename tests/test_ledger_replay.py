"""Read ownership and full-chain integrity, independent of the backing store."""
from copy import deepcopy
import json
import pytest
from quant_research.continuity.ledger import ResearchLedger, _diff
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
