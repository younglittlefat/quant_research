"""Publication must preserve prior lanes and refuse incomplete or altered evidence."""
import importlib.util
from pathlib import Path
import pytest
from quant_research.adapters.storage import write_json,read_json,file_hash

ROOT=Path(__file__).resolve().parents[1]


def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'tools'/f'{name}.py')
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value)
    return value


def release(root,lane,name,item):
    write_json(root/'reports'/name/'research_summary.json',{'effective_run':name,
        'lanes':{lane:{'planned':1,'completed':1}},'review_depth':'full', 'full_deep_review_completed':True,
        'results':[{'item_id':item,'lane':lane,'decision':'close_exact_design','deep_review_completed':True}]})
    evidence=f'reports/{name}/{item}.md'
    (root/evidence).write_text('Reviewed evidence',encoding='utf-8')
    write_json(root/'reports'/name/'decision_index.json',{'decisions':[{'item_id':item,'lane':lane,'evidence':evidence}]})


def fixture_root(root):
    release(root,'old','old-release','old1');release(root,'new','new-release','new1')
    write_json(root/'reports/latest.json',{'release':'old-release','effective_run':'old-release'})
    return root


def test_publish_keeps_existing_lane_and_refreshes_memory(tmp_path):
    root=fixture_root(tmp_path);publisher=module('publish_research')
    receipt=publisher.publish('new','new-release',root=root)
    assert receipt['memory_decisions']==2
    memory=read_json(root/'src/quant_research/data/research_memory.json')
    assert {d['item_id'] for d in memory['decisions']}=={'old1','new1'}
    assert memory['source_sha256']==file_hash(root/'reports/latest.json')
    reader=module('research_status');reader.ROOT=root
    assert {r['lane'] for r in reader.lookup()['lanes']}=={'old','new'}


def test_incomplete_closeout_cannot_be_published(tmp_path):
    root=fixture_root(tmp_path);p=root/'reports/new-release/research_summary.json'
    value=read_json(p);value['lanes']['new']['planned']=2;write_json(p,value)
    with pytest.raises(ValueError,match='Incomplete'):module('publish_research').publish('new','new-release',root=root)
    assert 'lane_releases' not in read_json(root/'reports/latest.json')


def test_tampered_published_index_is_rejected_by_reader_and_memory(tmp_path):
    root=fixture_root(tmp_path);publisher=module('publish_research');publisher.publish('new','new-release',root=root)
    p=root/'reports/new-release/decision_index.json';p.write_text(p.read_text(encoding='utf-8')+' ',encoding='utf-8')
    with pytest.raises(ValueError,match='changed'):publisher.refresh_memory(root)
    reader=module('research_status');reader.ROOT=root
    with pytest.raises(ValueError,match='changed'):reader.lookup()
