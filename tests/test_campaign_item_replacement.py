"""Unstarted items in a partially executed campaign retain their original evidence."""
from dataclasses import replace
from pathlib import Path

import pytest

from quant_research.adapters.storage import read_json
from quant_research.continuity import session
from quant_research.continuity.delivery import progress
from quant_research.core.experiment import EvidenceError
from test_campaign_delivery import campaign_case, run, review_all, archive_fixture_refs, fixture_resolver
import quant_research.runner as runner


def original_and_subset(tmp_path, monkeypatch, count=5):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, count=count, periods=40)
    old_source = tmp_path/'old_policy.py'; old_source.write_text('SLOTS = 10\n', encoding='utf-8')
    adapter.research_policy = {'provider_ref': session.reference(old_source), 'slots': 10}
    run(ledger, adapter, root, limit=1)
    old_ref = session.reference(root/adapter.lane/'plan.json')
    new_source = tmp_path/'new_policy.py'; new_source.write_text('SLOTS = 6\n', encoding='utf-8')
    adapter.research_policy = {'provider_ref': session.reference(new_source), 'slots': 6}
    adapter.specs = [replace(e, formula=e.formula+' corrected slot count', formula_key=e.formula_key+'_v2')
                     for e in adapter.specs[1:]]
    adapter.keys = adapter.keys[1:]
    reason = tmp_path/'replacement.md'
    reason.write_text('Pre-account slot correction. Original C0 remains delivered; no old definition is certified.', encoding='utf-8')
    return ledger, adapter, root, old_ref, tmp_path/'replacement', session.reference(reason)


def link(ledger, adapter, old_ref, new_root, reason_ref, ids=None):
    return session.replace_campaign_items(ledger, old_plan_ref=old_ref,
        new_plan_ref=session.reference(new_root/adapter.lane/'plan.json'),
        item_ids=ids or [e.item_id for e in adapter.specs], reason_ref=reason_ref,
        reason='Replace only original unstarted items; retain partial campaign and new definitions.')


def test_subset_replacement_five_reviews_and_retired_original(tmp_path, monkeypatch):
    import quant_research.adapters.central as central
    original = tmp_path/'original'
    ledger, adapter, root, old_ref, new_root, reason_ref = original_and_subset(original, monkeypatch)
    run(ledger, adapter, new_root)
    before = review_all(ledger)
    assert (before['N'], before['M'], before['R']) == (5, 5, 5)
    assert len(before['unbound_results']) == 4 and not before['ready']
    row = link(ledger, adapter, old_ref, new_root, reason_ref)
    assert link(ledger, adapter, old_ref, new_root, reason_ref) == row
    body, _, _ = session.load_session(ledger); state = ledger.status()['state']
    assert len(body['campaigns']) == 2 and len(body['comparisons']) == 5
    after = progress(body, state, original)
    assert (after['N'], after['M'], after['R']) == (5, 5, 5)
    assert after['ready'] and not after['unbound_results']
    assert after['candidates'] == before['candidates']
    assert read_json(old_ref['path'])['research_policy']['slots'] == 10
    assert reason_ref in after['evidence_refs']
    original_manifest = next((root/'_accounts/accounts').glob('*/manifest.json'))
    assert session.reference(original_manifest) in after['evidence_refs']
    archive = tmp_path/'objects'; archive_fixture_refs(after['evidence_refs'], archive)
    retired = tmp_path/'retired'
    assert original.resolve().is_relative_to(tmp_path.resolve()) and not retired.exists()
    original.rename(retired)
    fresh = tmp_path/'fresh'; fresh.mkdir()
    monkeypatch.setattr(central, 'resolve_evidence', fixture_resolver(archive))
    recovered = progress(body, state, fresh)
    assert recovered['ready'] and recovered['candidates'] == after['candidates']
    assert recovered['evidence_refs'] == after['evidence_refs']
    proof_object = archive/row['unexecuted_ref']['sha256']
    proof_object.rename(archive/'preserved-zero-workload-proof')
    with pytest.raises(EvidenceError, match='missing or changed'):
        progress(body, state, fresh)


def test_partial_successor_keeps_gap_and_all_actual_accounts(tmp_path, monkeypatch):
    ledger, adapter, root, old_ref, new_root, reason_ref = original_and_subset(tmp_path, monkeypatch, count=2)
    execute = runner.execute_account; calls = []
    def interrupt(*args, **kwargs):
        calls.append(args[3])
        if len(calls) == 2: raise RuntimeError('after replacement candidate account')
        return execute(*args, **kwargs)
    monkeypatch.setattr(runner, 'execute_account', interrupt)
    with pytest.raises(RuntimeError, match='replacement candidate account'):
        run(ledger, adapter, new_root)
    before = review_all(ledger)
    assert (before['N'], before['M'], before['R']) == (1, 2, 1)
    body, _, _ = session.load_session(ledger); partial = body['comparisons'][1]
    failure = next(d for d in body['deliveries'] if d.get('comparison_id') == partial['comparison_id'])
    session.record_delivery(ledger, item_id='partial-replacement-review', comparison_id=partial['comparison_id'],
        classification='variant', status='blocked', result_ref=failure['result_ref'],
        economic_review_ref=session.reference(tmp_path/'reports/campaign-round/1/review.json'))
    before = session.task_progress(ledger)
    assert (before['N'], before['M'], before['R']) == (1, 2, 2)
    link(ledger, adapter, old_ref, new_root, reason_ref)
    after = session.task_progress(ledger)
    assert (after['N'], after['M'], after['R']) == (1, 2, 2)
    assert not after['ready'] and len(after['unbound_results']) == 1
    assert after['candidates'] == before['candidates']


@pytest.mark.parametrize('fault', ['executed_item', 'orphan_account', 'original_item_directory', 'missing_reason', 'missing_original'])
def test_replacement_cannot_hide_work_or_missing_evidence(tmp_path, monkeypatch, fault):
    ledger, adapter, root, old_ref, new_root, reason_ref = original_and_subset(tmp_path, monkeypatch, count=2)
    run(ledger, adapter, new_root)
    ids = None
    if fault == 'executed_item': ids = ['C0']
    if fault == 'orphan_account': (root/'_accounts/accounts/unregistered-account').mkdir()
    if fault == 'original_item_directory': (root/adapter.lane/'items/C1').mkdir()
    if fault == 'missing_reason': reason_ref = {**reason_ref, 'sha256': '0'*64}
    if fault == 'missing_original':
        preserved = tmp_path/'unregistered-original'
        assert root.resolve().is_relative_to(tmp_path.resolve()) and not preserved.exists()
        root.rename(preserved)
    with pytest.raises(EvidenceError): link(ledger, adapter, old_ref, new_root, reason_ref, ids)
    assert not session.load_session(ledger)[0].get('campaign_item_replacements')


def test_replacement_rechecks_sources_and_blocks_second_destination(tmp_path, monkeypatch):
    ledger, adapter, root, old_ref, new_root, reason_ref = original_and_subset(tmp_path, monkeypatch, count=2)
    run(ledger, adapter, new_root)
    link(ledger, adapter, old_ref, new_root, reason_ref)
    other = tmp_path/'another-replacement'
    adapter.research_policy = {**adapter.research_policy, 'revision_note': 'another proposed replacement'}
    run(ledger, adapter, other)
    with pytest.raises(EvidenceError, match='different replacement'):
        link(ledger, adapter, old_ref, other, reason_ref)
    (tmp_path/'old_policy.py').write_text('SLOTS = 2  # changed original\n', encoding='utf-8')
    with pytest.raises(EvidenceError, match='missing or changed'):
        session.task_progress(ledger)
