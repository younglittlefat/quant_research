"""Batch speed exceptions preserve successful accounts and per-cell STOPs."""
from copy import deepcopy

import pytest

from quant_research.adapters.performance_gate import DispatchBlocked, PerformanceGateError
from quant_research.continuity.batch_policy import AUTHORIZATION, authorized_batch
from test_performance_gate import (KEY, LANE, VERSION, NEW_VERSION, evidence,
                                  finish, group, start, state, recovery)


def policy(root):
    return evidence(root, 'batch-user-policy', dict(schema='native_batch_flow_authorization_v1',
        authorization=AUTHORIZATION, author='/root', batch_size=10, max_workers=3,
        subagents=0, central_writer='/root', correctness_gates='blocking',
        speed_and_flow_gates='record_only', batch_signature=True))


def test_collecting_allows_three_but_never_a_fourth_or_replay(tmp_path):
    gate = group(tmp_path, concurrency=3)
    with authorized_batch(policy(tmp_path), tmp_path/'flow'):
        reservations = [gate.reserve(LANE, KEY, f't{i}', VERSION, cell_id=f'c{i}',
            pilot=False, max_inflight=3) for i in range(3)]
        with pytest.raises(DispatchBlocked, match='inflight bound'):
            start(gate, 'fourth', limit=3)
        for reservation in reservations:
            finish(tmp_path, gate, reservation)
        with pytest.raises(PerformanceGateError, match='already successful'):
            start(gate, 'new-attempt', cell='c0', limit=3)
    assert state(gate)['successful_cells'] == 3
    assert state(gate)['baseline'] is None
    with pytest.raises(DispatchBlocked, match='no baseline'):
        gate.reserve(LANE, KEY, 'outside', VERSION, cell_id='outside', pilot=False, max_inflight=1)


def test_speed_block_and_baseline_retained_without_stopping_batch(tmp_path):
    gate = group(tmp_path, baseline=True)
    with authorized_batch(policy(tmp_path), tmp_path/'flow'):
        for i in range(10):
            decision, _ = finish(tmp_path, gate, start(gate, f'slow-{i}'), seconds=130.)
        before = deepcopy(state(gate))
        assert decision['allowed'] is True
        assert decision['record_only_reason'] == 'two_slow_windows'
        assert before['block']['reason'] == 'two_slow_windows'
        reservation = start(gate, 'continue')
        finish(tmp_path, gate, reservation)
        after = state(gate)
        assert after['baseline'] == before['baseline']
        assert after['block'] == before['block']
        assert after['successful_cells'] == before['successful_cells']+1
    assert gate.check(LANE, KEY)['allowed'] is False


@pytest.mark.parametrize('kwargs', [dict(correct=False), dict(status='failed', code='execution'),
                                    dict(status='unknown', complete=False, correct=None, code='external_STOP')])
def test_one_cell_stops_and_is_preserved_while_other_cells_continue(tmp_path, kwargs):
    gate = group(tmp_path, baseline=True)
    with authorized_batch(policy(tmp_path), tmp_path/'flow'):
        outcome = dict(code='exact_mismatch', **kwargs) if 'code' not in kwargs else kwargs
        decision, _ = finish(tmp_path, gate, start(gate, 'bad', cell='bad-cell'), **outcome)
        assert decision['allowed'] is False and decision['quarantined_cell_id'] == 'bad-cell'
        with pytest.raises(PerformanceGateError, match='quarantined'):
            start(gate, 'bad-retry', cell='bad-cell')
        good, _ = finish(tmp_path, gate, start(gate, 'different-cell'))
        assert good['allowed'] is True
        assert state(gate)['successful_cells'] == 1 and state(gate)['failed_attempts'] == 1


def test_runtime_drift_and_invalid_evidence_still_stop_whole_group(tmp_path):
    gate = group(tmp_path, baseline=True)
    with authorized_batch(policy(tmp_path), tmp_path/'flow'):
        for i in range(10):
            finish(tmp_path, gate, start(gate, f'slow-{i}'), seconds=130.)
        with pytest.raises(DispatchBlocked, match='entry_version_drift'):
            start(gate, 'wrong-runtime', version=NEW_VERSION)
        current = state(gate)
        assert current['block']['reason'] == 'entry_version_drift'
        assert current['retained_speed_blocks'][0]['reason'] == 'two_slow_windows'
        assert gate.check(LANE, KEY)['allowed'] is False


def test_batch_delivery_waits_for_ten_reviews_without_allowing_more_compute(tmp_path, monkeypatch):
    import test_performance_gate as helpers
    monkeypatch.setattr(helpers, 'STAGE', 'research_delivery')
    gate = group(tmp_path, concurrency=1)
    with authorized_batch(policy(tmp_path), tmp_path/'flow'):
        pending = [start(gate, 'delivery-'+str(i)) for i in range(10)]
        with pytest.raises(DispatchBlocked, match='inflight bound'):
            start(gate, 'eleventh')
        assert state(gate)['max_inflight'] == 1
        for reservation in pending:
            finish(tmp_path, gate, reservation)
    assert state(gate)['successful_cells'] == 10


def test_deferred_M_rows_are_uncommitted_requests_and_cannot_silently_change(tmp_path):
    from quant_research.continuity import session
    from quant_research.continuity.batch_policy import load_M_delivery_proposals
    from quant_research.core.experiment import EvidenceError
    class NoCentralAccess:
        central_lane = 'adaptive_etf_rotation'
        def status(self):
            raise AssertionError('staging must not read or write central state')
    frozen_policy = policy(tmp_path)
    row = dict(item_id='campaign:fixture:item', comparison_id='campaign:fixture:item',
               classification='inherited', status='completed',
               result_ref=dict(path=str(tmp_path/'unaccepted-result.json'), sha256='a'*64))
    with authorized_batch(frozen_policy, tmp_path/'flow', defer_M_deliveries=True,
                          lane='adaptive_etf_rotation'):
        assert session.record_delivery(NoCentralAccess(), **row) == row
        assert session.record_delivery(NoCentralAccess(), **row) == row
        assert load_M_delivery_proposals(tmp_path/'flow', lane='adaptive_etf_rotation',
                                         policy_ref=frozen_policy) == [row]
        with pytest.raises(EvidenceError, match='proposal changed'):
            session.record_delivery(NoCentralAccess(), **{**row, 'status':'blocked'})


def test_invalid_saved_observation_never_becomes_a_record_only_stop(tmp_path):
    gate = group(tmp_path, baseline=True)
    with authorized_batch(policy(tmp_path), tmp_path/'flow'):
        reservation = start(gate, 'bad-evidence')
        wrong = evidence(tmp_path, 'wrong-evidence', dict(not_a_reserved_observation=True))
        with pytest.raises(PerformanceGateError, match='saved observation'):
            gate.observe(reservation, status='completed', wall_seconds=1., correctness_passed=True,
                         observation_complete=True, evidence_ref=wrong)
        assert gate.check(LANE, KEY)['allowed'] is False


def test_successful_raw_M_selected_without_erasing_failed_history_or_expanding_batch(tmp_path):
    from quant_research.continuity import session
    from quant_research.continuity.batch_policy import (completed_M_delivery_proposal,
                                                       load_M_delivery_proposals)
    from quant_research.core.experiment import EvidenceError
    class Ledger:
        central_lane = 'adaptive_etf_rotation'
    frozen = policy(tmp_path)
    root = tmp_path/'flow'
    def row(cid, *, failed=False):
        return dict(item_id=cid+(':failure-original' if failed else ''), comparison_id=cid,
            classification='inherited', status='blocked' if failed else 'completed',
            result_ref=dict(path=str(tmp_path/(cid+'.json')), sha256='a'*64))
    with authorized_batch(frozen, root, defer_M_deliveries=True, lane='adaptive_etf_rotation'):
        session.record_delivery(Ledger(), **row('cell0', failed=True))
        historical = {p:p.read_bytes() for p in root.rglob('*.json')}
        for i in range(10):
            session.record_delivery(Ledger(), **row('cell'+str(i)))
        rows = load_M_delivery_proposals(root, lane=Ledger.central_lane, policy_ref=frozen)
        assert len(rows) == 11 and {r['comparison_id'] for r in rows} == {'cell'+str(i) for i in range(10)}
        assert completed_M_delivery_proposal(root, lane=Ledger.central_lane, policy_ref=frozen,
                                             comparison_id='cell0') == row('cell0')
        assert all(p.read_bytes() == value for p,value in historical.items())
        with pytest.raises(EvidenceError, match='ten distinct'):
            session.record_delivery(Ledger(), **row('cell10'))
        with pytest.raises(EvidenceError, match='one exact completed'):
            completed_M_delivery_proposal(root, lane=Ledger.central_lane, policy_ref=frozen,
                                          comparison_id='missing')


@pytest.mark.parametrize('tamper', [None, 'wrong_original', 'missing_exact', 'different_cell'])
def test_quarantined_cell_recovery_requires_its_exact_finite_proof_and_preserves_history(tmp_path, tamper):
    import json
    from pathlib import Path
    gate = group(tmp_path, baseline=True)
    with authorized_batch(policy(tmp_path), tmp_path/'flow'):
        _, original_ref = finish(tmp_path, gate, start(gate, 'interrupted', cell='repair-cell'),
            None, status='unknown', correct=None, complete=False, code='owner_exit_unknown')
        finish(tmp_path, gate, start(gate, 'other-failure', cell='unrelated-cell'),
            status='failed', correct=False, code='unchanged_ADV')
        with pytest.raises(DispatchBlocked, match='entry_version_drift'):
            start(gate, 'drift', version=NEW_VERSION)
        before = deepcopy(state(gate))
        journal = (gate._folder(LANE, KEY)/'events.jsonl').read_bytes()
        repair_ref, validation = recovery(tmp_path, gate)
        repair = json.loads(Path(repair_ref['path']).read_text())
        repair['quarantined_cells'] = {'repair-cell':original_ref}
        if tamper == 'wrong_original':
            repair['quarantined_cells']['repair-cell'] = evidence(tmp_path, 'unrelated-original', dict(wrong=True))
        repair_ref = evidence(tmp_path, 'linked-cell-repair', repair)
        validation['repair_ref'] = repair_ref
        sample = json.loads(Path(validation['samples'][0]['evidence_ref']['path']).read_text())
        sample.update(repaired_cell_id='different-cell' if tamper == 'different_cell' else 'repair-cell',
            original_failure_ref=original_ref, all_fields_exact=tamper != 'missing_exact', same_frozen_input=True)
        validation['samples'][0]['evidence_ref'] = evidence(tmp_path, 'same-input-cell-validation', sample)
        validation_ref = evidence(tmp_path, 'linked-cell-validation', validation)
        if tamper:
            with pytest.raises(PerformanceGateError, match='original failed attempt|same-input exact'):
                gate.recover(LANE, KEY, repair_ref=repair_ref, validation_ref=validation_ref)
            assert state(gate) == before
            return
        gate.recover(LANE, KEY, repair_ref=repair_ref, validation_ref=validation_ref)
        after = state(gate)
        assert set(after['quarantined_cells']) == {'unrelated-cell'}
        for key in ('baseline', 'baseline_source_ref', 'failed_attempts', 'unknown_attempts', 'successful_cells'):
            assert after[key] == before[key]
        assert (gate._folder(LANE, KEY)/'events.jsonl').read_bytes().startswith(journal)
        recovered = json.loads((gate._folder(LANE, KEY)/'events.jsonl').read_text().splitlines()[-1])
        assert 'repair-cell' in recovered['payload']['original_quarantines']
        with pytest.raises(PerformanceGateError, match='quarantined'):
            start(gate, 'not-repaired', cell='unrelated-cell', version=NEW_VERSION)
        start(gate, 'new-N-attempt', cell='repair-cell', version=NEW_VERSION)
