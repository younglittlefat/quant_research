"""Existing CLI output and observation regressions; no economic fixtures."""
import json
import sys
from types import SimpleNamespace

from quant_research.adapters import storage_cli
from quant_research.adapters.storage import ResearchTiming, file_hash
from quant_research.adapters.research_efficiency import summarize
from quant_research.cli import main


def test_storage_search_cli_out_saves_full_result_and_prints_reference(tmp_path, monkeypatch, capsys):
    large = {'matches': [{'text': 'retained original ' * 2000}], 'coverage': {'missing': 10}}
    monkeypatch.setattr(storage_cli, 'CentralStore', lambda: SimpleNamespace(
        legacy_search=lambda **kw: large, search_documents=lambda **kw: large))
    monkeypatch.setattr(storage_cli, 'published_memory', lambda **kw: {'source_sha256': 'a' * 64})
    monkeypatch.setattr(storage_cli, 'search_memory', lambda *a, **kw: [])
    monkeypatch.setattr(storage_cli, 'continuous_trial_search', lambda *a, **kw: large)
    monkeypatch.setattr(storage_cli, 'continuity_context', lambda *a: {'mode': 'waiting_data'})
    target = tmp_path / 'nested' / 'search.json'
    monkeypatch.setattr(sys, 'argv', ['quant-research', 'storage', 'search', '--lane',
        'adaptive_etf_rotation', '--out', str(target)])
    main()
    printed = capsys.readouterr().out
    result = json.loads(target.read_text(encoding='utf-8'))
    receipt = json.loads(printed)
    assert result['legacy'] == result['continuous'] == result['documents'] == large
    assert receipt['result_ref']['sha256'] == file_hash(target)
    assert len(printed) < 2000 and receipt['continuity_context']['mode'] == 'waiting_data'


def test_five_candidates_results_reviews_and_retries_count_once(tmp_path):
    timer = ResearchTiming(tmp_path/'clock.jsonl', lane='fixture', run_id='round')
    timer.start_task()
    for i in range(5):
        for item, status in [('partial', 'blocked'), ('runner', 'completed'),
                             ('result', 'completed'), ('review', 'completed')]:
            timer.event('research_delivery', candidate_id=str(i), comparison_id=f'attempt-{i}',
                item_id=f'{i}-{item}', classification='new', status=status)
    timer.finish_task()
    result = summarize([timer.path])['overview'][0]
    assert result['delivered_mechanisms'] == result['mechanism_classes']['new'] == 5
    assert result['blocked_mechanisms'] == 0
    assert result['first_comparable_evidence_seconds'] is None
