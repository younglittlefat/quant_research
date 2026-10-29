import json
from pathlib import Path

import pytest

from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.models.period_fire_pipeline import _read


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
