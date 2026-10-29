import json
from pathlib import Path

import pytest

from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.models.period_fire_pipeline import _read
from quant_research.continuity.models.period_fire_pipeline import profile_span
from types import SimpleNamespace


def test_original_and_stage_refs_share_sha_validation(tmp_path):
    path = tmp_path/'evidence.json'
    path.write_text(json.dumps({'unchanged': 17}), encoding='utf8')
    ref = reference(path)
    original = {k: ref[k] for k in ('path', 'sha256')}
    assert _read(ref, Path.cwd()) == _read(original, Path.cwd()) == {'unchanged': 17}
    with pytest.raises(AssertionError):
        _read({**ref, 'bytes': ref['bytes']+1}, Path.cwd())
    path.write_text('{}', encoding='utf8')
    with pytest.raises(Exception, match='changed'):
        _read(original, Path.cwd())


def test_profile_records_read_paths_without_changing_result_and_only_first_M(tmp_path):
    source = tmp_path/'original.json'
    source.write_text('{"saved": [1, null, 0.125]}', encoding='utf8')
    original = source.read_bytes()
    ctx = SimpleNamespace(parameters={'profile_stages': ['M']})
    with profile_span(ctx, 'M', tmp_path/'first'):
        result = json.loads(source.read_bytes())
    assert result == {'saved': [1, None, .125]} and source.read_bytes() == original
    paths = json.loads((tmp_path/'first/profile/opens.json').read_bytes())
    assert any(row['path'] == str(source) and row['mode'] == 'read' for row in paths)
    with profile_span(ctx, 'M', tmp_path/'second'):
        assert json.loads(source.read_bytes()) == result
    assert not (tmp_path/'second').exists()
