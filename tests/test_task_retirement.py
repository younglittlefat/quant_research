"""Retiring an unfinished historical supplement keeps its evidence and frees the lane."""
from contextlib import contextmanager
import json
from types import SimpleNamespace

import pytest

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.task_retirement import retire_session
from quant_research.core.experiment import canonical_hash


class FakeStore:
    def __init__(self):
        self.records, self.archived = {}, []

    @contextmanager
    def batch_connections(self):
        yield

    def put(self, kind, key, body, *, expected=None):
        if expected is not None:
            assert self.records[kind, key][1] == expected, 'publication head changed'
        revision = canonical_hash(body)
        self.records[kind, key] = (json.loads(json.dumps(body)), revision)
        return revision

    def get(self, kind, key):
        return self.records[kind, key]

    def archive_evidence(self, refs, workspace):
        self.archived.extend(refs)
        return {'refs': len(refs)}


def _fixture(tmp_path, *, scope='historical_supplement', status='active', trials=None):
    store = FakeStore()
    timing = tmp_path/'clock'/'timing.jsonl'
    timing.parent.mkdir()
    timing.write_text(json.dumps({'event': 'task_started', 'at': '2026-10-06T00:00:00+00:00',
                                  'run_id': 'supplement', 'lane': 'lane'})+'\n', encoding='utf-8')
    body = {'run_id': 'supplement', 'lane': 'lane', 'scope': scope, 'status': status,
            'started_at': '2026-10-06T00:00:00+00:00', 'timing_path': str(timing), 'mandate_sha256': 'm',
            'comparisons': [{'comparison_id': 'c1'}, {'comparison_id': 'c2'}],
            'deliveries': [{'status': 'completed'}, {'status': 'blocked'}, {'status': 'completed'}]}
    revision = store.put('research_session', 'lane/supplement', body)
    projection = tmp_path/'artifacts'/'research-sessions'/'supplement'/'session.json'
    write_json(projection, {'record': body, 'revision': revision})
    write_json(tmp_path/'artifacts'/'research-sessions'/'active-lane.json', {'path': str(projection), 'run_id': 'supplement'})
    (tmp_path/'authorization.json').write_text('{"user": "retire"}', encoding='utf-8')
    authorization = {'path': str(tmp_path/'authorization.json'), 'sha256': file_hash(tmp_path/'authorization.json'),
                     'bytes': (tmp_path/'authorization.json').stat().st_size}
    state = {'lane': 'lane', 'lease': None, 'active_version': 3, 'trials': trials or {}}
    ledger = SimpleNamespace(store=store, workspace=tmp_path, status=lambda: {'state': state})
    arguments = dict(run_id='supplement', reason='project retired by the user', authorization_ref=authorization,
                     output=str(tmp_path/'retirement'))
    return ledger, arguments, projection, timing


def test_retirement_keeps_evidence_finishes_the_clock_and_frees_the_lane(tmp_path):
    ledger, arguments, projection, timing = _fixture(tmp_path)
    result = retire_session(ledger, **arguments)
    assert result['status'] == 'retired' and (result['comparisons'], result['deliveries']) == (2, 3)
    stored, revision = ledger.store.get('research_session', 'lane/supplement')
    assert stored['status'] == 'retired' and len(stored['comparisons']) == 2 and len(stored['deliveries']) == 3
    assert json.loads(projection.read_text(encoding='utf-8')) == {'record': stored, 'revision': revision}
    receipt = json.loads((tmp_path/'retirement'/'retirement.json').read_text(encoding='utf-8'))
    assert receipt['completion_claimed'] is False and receipt['delivery_status_counts'] == {'completed': 2, 'blocked': 1}
    assert receipt['clock_finished_now'] is True and ledger.store.archived[0]['path'].endswith('retirement.json')
    assert ledger.store.get('operational_review', 'lane/supplement/retirement')[0]['run_id'] == 'supplement'
    finished = [json.loads(line) for line in timing.read_text(encoding='utf-8').splitlines()][-1]
    assert finished['event'] == 'task_finished' and finished['status'] == 'retired'
    with pytest.raises(ValueError, match='only an active historical supplement'):
        retire_session(ledger, **{**arguments, 'output': str(tmp_path/'again')})


@pytest.mark.parametrize('change, message', [
    (dict(scope='research'), 'only an active historical supplement'),
    (dict(status='completed'), 'only an active historical supplement'),
    (dict(trials={'t': {'status': 'running'}}), 'resolve pending trials'),
])
def test_retirement_refuses_other_tasks_and_pending_work(tmp_path, change, message):
    ledger, arguments, _, _ = _fixture(tmp_path, **change)
    with pytest.raises(ValueError, match=message):
        retire_session(ledger, **arguments)
    assert not (tmp_path/'retirement').exists()
    assert ledger.store.get('research_session', 'lane/supplement')[0]['status'] == change.get('status', 'active')


def test_retirement_needs_a_reason_and_a_new_output(tmp_path):
    ledger, arguments, _, _ = _fixture(tmp_path)
    with pytest.raises(ValueError, match='write why'):
        retire_session(ledger, **{**arguments, 'reason': ' '})
    (tmp_path/'retirement').mkdir()
    with pytest.raises(ValueError, match='already exists'):
        retire_session(ledger, **arguments)
