import importlib.util,json
from pathlib import Path
import pytest
from quant_research.markets.execution_policy import _parse_date,_parse_date_text

def test_parser_cache_preserves_supported_and_invalid_values():
    from datetime import datetime
    cases=[('2025-01-10',datetime(2025,1,10)),('20250110',datetime(2025,1,10)),
           (' 2025-01-10T09:00:00Z ',datetime(2025,1,10)),(None,None),('',None),
           ('2025-02-30',None),({},None),([],None)]
    _parse_date_text.cache_clear()
    for value,expected in cases: assert _parse_date(value)==expected
    before=_parse_date_text.cache_info()
    for value,expected in cases: assert _parse_date(value)==expected
    assert _parse_date_text.cache_info().hits>=before.hits+len(cases)
    assert _parse_date_text.cache_info().maxsize==8192

def test_nested_timing_records_errors_counters_and_parentage(tmp_path):
    spec=importlib.util.spec_from_file_location('research_timing',Path(__file__).parents[1]/'tools/research_timing.py')
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    path=tmp_path/'timing.jsonl'; timer=module.ResearchTiming(path,run_id='fixture',lane='fixture')
    with timer.stage('task'):
        with pytest.raises(ValueError):
            with timer.stage('replay',parent_mechanism='A') as count:
                count['accounts_attempted']=1; raise ValueError('fixture')
    rows=[json.loads(x) for x in path.read_text(encoding='utf-8').splitlines()]
    assert len(rows)==4 and rows[1]['parent_span_id']==rows[0]['span_id']
    assert rows[2]['status']=='failed' and rows[2]['counters']['accounts_attempted']==1
    assert rows[-1]['status']=='completed' and rows[-1]['wall_seconds']>=0
    timer.start_task()
    with pytest.raises(ValueError): timer.start_task()
    module.ResearchTiming(path,run_id='fixture',lane='fixture').finish_task()
    with pytest.raises(ValueError): timer.finish_task()
