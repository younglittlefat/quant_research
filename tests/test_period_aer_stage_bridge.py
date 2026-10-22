"""Real failed-bridge regressions; fixtures and writes stay on NAS."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from quant_research.continuity.models import period_aer as model


FAILURE = Path(__file__).parent / 'fixtures' / 'round13_saved_bridge_failure.json'


def original_bridge():
    reference = json.loads(FAILURE.read_bytes())['bridge_ref']
    return reference, model._stage_read(reference)


def save_fixture(root, name, value):
    path = root / name
    path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    return model._stage_reference(path)


def test_real_missing_aliases_are_resolved_without_changing_original():
    reference, before = original_bridge()
    assert 'after_head' not in before and 'after_sequence' not in before
    actual = model._original_runtime_bridge(reference)
    assert actual['after_head'] == before['after_checkpoint']['ledger_sha256']
    assert actual['after_sequence'] == before['after_checkpoint']['ledger_sequence']
    assert {k: v for k, v in actual.items() if k not in ('after_head', 'after_sequence')} == before
    assert model._stage_reference(reference['path']) == reference


def test_already_current_bridge_is_not_reapplied_as_another_revision():
    reference, before = original_bridge()
    ctx = SimpleNamespace(parameters={'technical_continuation_ref': before['technical_result_ref']})
    assert model._effective_runtime_bridge(ctx, reference) == model._original_runtime_bridge(reference)


@pytest.mark.parametrize('field,value', [('after_head', '0' * 64), ('after_sequence', 0)])
def test_conflicting_existing_alias_is_rejected(tmp_path, field, value):
    _, bridge = original_bridge()
    bridge[field] = value
    reference = save_fixture(tmp_path, 'conflicting-bridge.json', bridge)
    with pytest.raises(AssertionError, match='Conflicting original runtime bridge'):
        model._original_runtime_bridge(reference)


def test_missing_alias_requires_matching_pinned_original_receipt(tmp_path):
    _, bridge = original_bridge()
    receipt = model._stage_read(bridge['technical_result_ref'])
    receipt['after_sequence'] += 1
    bridge['technical_result_ref'] = save_fixture(tmp_path, 'contradictory-technical-receipt.json', receipt)
    reference = save_fixture(tmp_path, 'missing-aliases.json', bridge)
    with pytest.raises(AssertionError):
        model._original_runtime_bridge(reference)


def test_missing_alias_without_receipt_is_not_inferred_from_one_source(tmp_path):
    _, bridge = original_bridge()
    bridge.pop('technical_result_ref')
    with pytest.raises(KeyError, match='technical_result_ref'):
        model._original_runtime_bridge(save_fixture(tmp_path, 'unproved-bridge.json', bridge))


def test_historical_output_identity_cannot_be_used_in_research():
    reference = json.loads(FAILURE.read_bytes())['legacy_n_ref']
    ctx = SimpleNamespace(parameters={'saved_output_identity_ref': reference},
                          spec={'purpose': 'research'}, stage={'name': 'N'})
    with pytest.raises(AssertionError):
        model._stage_entry_reference(ctx, 'legacy_n')


def test_fixture_label_alone_does_not_enable_historical_identity():
    reference = json.loads(FAILURE.read_bytes())['legacy_n_ref']
    ctx = SimpleNamespace(parameters={'saved_output_identity_ref': reference},
                          spec={'purpose': 'engineering_fixture'}, stage={'name': 'N'})
    with pytest.raises(AssertionError):
        model._stage_entry_reference(ctx, 'legacy_n')


def test_saved_checkpoint_continuation_does_not_accept_unrelated_context(tmp_path):
    continuation = {'before_checkpoint': {'Source_version': 186},
                    'after_checkpoint': {'Source_version': 187},
                    'changed_mandate_fields': [], 'all_seven_original_tables_exact': True,
                    'financial_replays': 0, 'new_M_N_PUBLIC': 0}
    ctx = SimpleNamespace(parameters={'technical_continuation_ref':
        save_fixture(tmp_path, 'continuation.json', continuation)})
    model._require_saved_checkpoint(ctx, continuation['before_checkpoint'], continuation['after_checkpoint'])
    with pytest.raises(AssertionError):
        model._require_saved_checkpoint(ctx, {'Source_version': 185}, continuation['after_checkpoint'])


def test_numeric_fixture_keeps_exact_original_source():
    payload = json.loads(FAILURE.read_bytes())
    reference = payload['numeric_ref']
    ctx = SimpleNamespace(ref=lambda name: reference,
        dependencies={'numeric': {'function': 'numeric'}},
        parameters={'numeric_function_bounds': [20, 114]})
    numeric = model._original_numeric(ctx)
    assert numeric.__name__ == 'numeric'
    assert Path(numeric.__code__.co_filename).resolve() == Path(reference['path']).resolve()


def test_public_dependency_checks_actual_file_attribute(tmp_path):
    source = tmp_path/'binder.py'
    source.write_text('def bind(): pass\n', encoding='utf-8')
    pinned = model._stage_reference(source)
    module = SimpleNamespace(__file__=str(source), ROOT=tmp_path)
    ctx = SimpleNamespace(module=lambda name: module, ref=lambda name: pinned, workspace=tmp_path)
    assert model._public_binder(ctx) is module
    other = tmp_path/'another-binder.py'
    other.write_text('def bind(): pass\n', encoding='utf-8')
    module.__file__ = str(other)
    with pytest.raises(AssertionError):
        model._public_binder(ctx)
