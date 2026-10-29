"""Archive thinning keeps all object identities and rejects changed evidence."""
import json
from pathlib import Path

import pytest

from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.models.period_archive import archive, freeze_M
from quant_research.core.experiment import canonical_hash
from round13_fixture_storage import NASFixtureStore


def fixture(tmp_path):
    clock=tmp_path/'clock.jsonl';clock.write_text('',encoding='utf8')
    body=dict(timing_path=str(clock),run_id='archive-test',lane='bank_fire_cashflow')
    store=NASFixtureStore(tmp_path,body,canonical_hash(body))
    source=tmp_path/'inputs';source.mkdir()
    rows=[]
    for i in range(20):
        path=source/f'{i}.json';path.write_text(json.dumps({'same':i%3}),encoding='utf8')
        rows.append(reference(path))
    return store,source,rows


def test_sampled_archive_keeps_every_object_and_reuses_selection_on_resume(tmp_path):
    store,source,rows=fixture(tmp_path)
    out,back=tmp_path/'receipt.json',tmp_path/'readback'
    result=archive(store,rows,back,out,{},workspace=tmp_path,readback_fraction=.05)
    before=(back/'selection.json').read_bytes()
    assert result['files']==20 and result['readback_files']==1
    assert result['archive']['unique_objects']==3
    assert all(store.resolve(row['sha256']).read_bytes()==Path(row['path']).read_bytes() for row in rows)
    again=archive(store,rows,back,out,{},workspace=tmp_path,readback_fraction=.05,resume_readback=True)
    assert result==again and before==(back/'selection.json').read_bytes()


@pytest.mark.parametrize('damage',['unsampled_source','sampled_readback'])
def test_thinning_does_not_hide_changed_source_or_sample(tmp_path,damage):
    store,source,rows=fixture(tmp_path)
    out,back=tmp_path/'receipt.json',tmp_path/'readback'
    archive(store,rows,back,out,{},workspace=tmp_path,readback_fraction=.05)
    selected=json.loads((back/'selection.json').read_bytes())['indices'][0]
    target=Path(rows[(selected+1)%20]['path']) if damage=='unsampled_source' else back/f'{selected}-{selected}.json'
    target.write_text('changed',encoding='utf8')
    with pytest.raises(AssertionError):
        archive(store,rows,back,out,{},workspace=tmp_path,readback_fraction=.05,resume_readback=True)


def test_M_manifest_deduplicates_bytes_and_never_changes_saved_M(tmp_path):
    store,source,rows=fixture(tmp_path)
    before={r['path']:Path(r['path']).read_bytes() for r in rows}
    output=tmp_path/'M';output.mkdir()
    assert freeze_M(store,source,output)==source.resolve()
    manifest=json.loads((output/'M-content-manifest.json').read_bytes())
    assert len(manifest['files'])==20
    assert len({v['sha256'] for v in manifest['files'].values()})==3
    assert before=={r['path']:Path(r['path']).read_bytes() for r in rows}
    assert not (source/'artifact_bundle.json').exists()
    assert json.loads((output/'M-readback-clock.json').read_bytes())['restored_files']==0
