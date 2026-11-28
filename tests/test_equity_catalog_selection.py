import json
from pathlib import Path

import pytest


def test_scope_uses_only_the_matching_recovered_registered_cell(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parent / 'engineering'))
    from close_modern_equity_catalog import GROUPS, groups

    admitted = tmp_path / 'admitted'
    admitted.mkdir()
    original = {'item_id': 'FSTA10-02', 'cohort': 'continuous', 'comparison_id': 'original',
                'state': 'metadata_blocked', 'candidate_id': 'strategy', 'result_ref': {'sha256': 'same'}}
    recovered = {**original, 'state': 'descriptor_ready'}
    by_file = [original, recovered, None, None]
    for name, row in zip(GROUPS, by_file):
        (admitted / name).write_text(json.dumps({'rows': [row] if row else []}), encoding='utf-8')

    [(reference, chosen)] = groups(tmp_path, 'FSTA', None, None)
    assert Path(reference['path']).name.endswith('-recovery.json')
    assert chosen == recovered

    wrong = {**recovered, 'result_ref': {'sha256': 'different'}}
    (admitted / GROUPS[1]).write_text(json.dumps({'rows': [wrong]}), encoding='utf-8')
    with pytest.raises(ValueError, match='Ambiguous scoped comparison'):
        groups(tmp_path, 'FSTA', None, None)
