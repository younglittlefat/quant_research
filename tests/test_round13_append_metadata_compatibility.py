"""The real post-write history discrepancy must never weaken other fields."""
from copy import deepcopy
import json
from pathlib import Path

from quant_research.continuity.models.period_aer_source import _expected_appended_session
from quant_research.core.experiment import canonical_hash


def test_actual_saved_append_changes_exactly_the_original_two_fields():
    root = Path(r'\\fnos\backtesting_archive\quant_research\tests\round13\saved-four-cell-append-pair-20261022-attempt02\canonical')
    saved = json.loads((root/'central/session/session.json').read_bytes())
    after = saved['record']
    assert canonical_hash(after) == saved['revision']
    bridge = json.loads((root/'append/same-current-runtime-certificate.json').read_bytes())
    previous = after['provider_execution_history'][-1]
    before = deepcopy(after)
    before['provider_execution_ref'] = previous
    before['provider_execution_history'] = before['provider_execution_history'][:-1]
    assert canonical_hash(before) == bridge['before_checkpoint']['metadata_body_sha256']
    frozen = deepcopy(before)
    expected = _expected_appended_session(before, after['provider_execution_ref'])
    assert expected == after and before == frozen
    assert {key for key in expected if expected[key] != before[key]} == {
        'provider_execution_ref', 'provider_execution_history'}
    # A successful binding append cannot hide dropped financial comparisons,
    # extra deliveries, a second history append or any unrelated metadata.
    changed = deepcopy(expected)
    changed['comparisons'] = changed['comparisons'][:-1]
    assert changed != expected
    changed = deepcopy(expected)
    changed['provider_execution_history'].append(previous)
    assert changed != expected


def test_same_binding_does_not_add_history_and_initial_binding_has_no_predecessor():
    ref = dict(path='same-original-binding', sha256='1'*64, bytes=1)
    body = dict(provider_execution_ref=ref, provider_execution_history=[], comparisons=[], deliveries=[])
    assert _expected_appended_session(body, ref) == body
    initial = dict(provider_execution_ref=None, comparisons=[], deliveries=[])
    assert _expected_appended_session(initial, ref) == {**initial, 'provider_execution_ref':ref}
