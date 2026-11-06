"""Original preflight evidence must bind every field, not just a declaration."""
from copy import deepcopy
from pathlib import Path

import pytest

from quant_research_signal_runtime import adapter


@pytest.mark.parametrize('field,value', [
    ('targets_sha256', 'other-target'), ('receipt_sha256', 'other-receipt'),
    ('decision_dates', ['2020-01-02 09:30:00']), ('decision_dates', ['2020-01-02T00:00:00+08:00']),
    ('declaration', {}), ('status', 'failed'),
])
def test_original_preflight_requires_exact_payload_and_full_instant(field, value, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parent/'engineering'))
    from composition_golden_metadata import preflight_matches
    declaration = {'version': 2, 'signal_start': '2020-01-02'}
    check = {'status': 'passed', 'targets_sha256': 'target', 'receipt_sha256': 'receipt',
             'decision_dates': ['2020-01-02'], 'declaration': declaration}
    identity = {'targets': 'target', 'formation_receipt': 'receipt',
                'decision_dates': ['2020-01-02 00:00:00']}
    signature = adapter.fingerprint(declaration)
    assert all(preflight_matches(check, identity, signature).values())
    bad = deepcopy(check)
    bad[field] = value
    assert not all(preflight_matches(bad, identity, signature).values())
