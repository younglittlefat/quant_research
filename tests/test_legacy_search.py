"""In-memory SQL fixtures exercise discovery, never formal research authority."""
from contextlib import contextmanager
from hashlib import sha256
import json
import sqlite3
from types import SimpleNamespace

import pytest

from quant_research.adapters.central import CentralStore, check


class Cursor:
    def __init__(self, connection): self.cursor = connection.cursor()
    def __enter__(self): return self
    def __exit__(self, *args): self.cursor.close()
    def execute(self, sql, values=()): return self.cursor.execute(sql.replace('%s', '?'), values)
    def fetchone(self): return self.cursor.fetchone()
    def fetchall(self): return self.cursor.fetchall()


class BytesPath:
    def __init__(self, raw): self.raw = raw
    def is_file(self): return self.raw is not None
    def stat(self): return SimpleNamespace(st_size=len(self.raw))
    def read_text(self, encoding): return self.raw.decode(encoding)


class SearchFixture(CentralStore):
    def __init__(self):
        super().__init__(archive_root='unused-in-memory-fixture')
        self.db = sqlite3.connect(':memory:'); self.objects = {}; self.resolved = []
        self.db.executescript('''
            CREATE TABLE research_artifact_run (run_id TEXT PRIMARY KEY,strategy_family TEXT,
                title TEXT,status TEXT,updated_at TEXT);
            CREATE TABLE research_artifact_document (run_id TEXT,logical_name TEXT,sha256 TEXT,
                object_uri TEXT,content_json TEXT,content_text TEXT,byte_size INTEGER);
            CREATE TABLE research_result_run_contract (run_id TEXT,normalization_status TEXT,
                comparability_cohort_id TEXT);
        ''')

    @contextmanager
    def connection(self): yield SimpleNamespace(cursor=lambda:Cursor(self.db))

    def add(self, run, logical, text, *, external=False, lane='adaptive_etf_rotation', size=None):
        raw = text.encode('utf-8'); digest = sha256(raw).hexdigest()
        self.db.execute('INSERT OR IGNORE INTO research_artifact_run VALUES (?,?,?,?,?)',
            (run,lane,'old research','closed','2026-01-01'))
        self.db.execute('INSERT INTO research_artifact_document VALUES (?,?,?,?,?,?,?)',
            (run,logical,digest,'archive:'+digest if external else None,None,
             None if external else text,len(raw) if size is None else size))
        self.objects[digest] = raw
        return digest

    def object_path(self, digest): return BytesPath(self.objects.get(digest))

    def resolve(self, digest):
        self.resolved.append(digest); path = self.object_path(digest)
        check(sha256(path.raw).hexdigest()==digest,'registered archive object missing or changed')
        return path


def test_external_mechanism_and_inline_contract_are_recalled_with_literal_query():
    s = SearchFixture()
    digest = s.add('R12','artifact_paths/mechanism_cards','R12,月末月初现金流,closed',external=True)
    s.add('R12','mechanism_cards.csv','R12,月末月初现金流,closed',external=True)
    s.add('another-lane','artifact_paths/mechanism_cards','月末',external=True,lane='other')
    result = s.legacy_search(query='月末',lane='adaptive_etf_rotation')
    assert [m['run_id'] for m in result['matches']] == ['R12']
    assert len(result['matches'][0]['evidence']) == 2
    assert result['matches'][0]['comparison_allowed'] is False
    assert s.resolved == [digest]  # Same object aliases are verified once.
    assert result['external_scan']['eligible_scope_complete']
    s.add('I87','strategy_contracts.json','{"formula":"month_end_risk_on_flip_delay"}')
    s.add('false-wildcard','summary.json','monthXend')
    assert [m['run_id'] for m in s.legacy_search(query='month_end')['matches']] == ['I87']
    s.add('literal','summary.json','50%_!')
    assert [m['run_id'] for m in s.legacy_search(query='50%_!')['matches']] == ['literal']


def test_escaped_json_is_decoded_and_empty_search_does_not_read_archive():
    s = SearchFixture()
    s.add('json','mechanism_cards.json',json.dumps({'mechanism':'月末'}),external=True)
    assert s.legacy_search(query='月末')['matches'][0]['run_id']=='json'
    s.resolved.clear()
    assert s.legacy_search()['registered_runs']==1
    assert not s.resolved
    assert not s.legacy_search()['external_scan']['eligible_scope_complete']


def test_missing_corrupt_and_unparsed_evidence_remain_explicit_gaps():
    s = SearchFixture()
    missing = s.add('missing','artifact_paths/mechanism_cards','missing',external=True)
    corrupt = s.add('corrupt','artifact_paths/mechanism_cards','original',external=True)
    s.add('unparsed','mechanism_cards.json','{broken}',external=True)
    s.objects.pop(missing); s.objects[corrupt]=b'changed!'
    result = s.legacy_search(query='unknown')
    assert result['matches']==[]
    scan = result['external_scan']; assert not scan['eligible_scope_complete']
    assert {r['run_id'] for r in scan['skipped_documents']}=={'missing','corrupt','unparsed'}
    assert scan['searched_documents']==0
    assert any('changed' in r['reason'] for r in scan['skipped_documents'])


def test_byte_and_document_limits_are_visible_without_reading_oversized_objects():
    s = SearchFixture()
    huge = s.add('huge','artifact_paths/mechanism_cards','small',external=True,size=1024*1024+1)
    for n in range(513):
        s.add(f'row-{n:03d}','artifact_paths/mechanism_cards','same object',external=True)
    scan = s.legacy_search(query='absent')['external_scan']
    assert scan['eligible_documents']==514 and scan['selected_documents']==512
    assert scan['skipped_documents'][0]['reason']=='object_byte_limit'
    assert huge not in s.resolved and not scan['eligible_scope_complete']
    assert scan['verified_objects']==1


def test_database_outage_is_not_reported_as_an_evidence_gap(monkeypatch):
    s = SearchFixture(); s.add('r','artifact_paths/mechanism_cards','data',external=True)
    def unavailable(digest): raise ConnectionError('database unavailable')
    monkeypatch.setattr(s,'resolve',unavailable)
    with pytest.raises(ConnectionError,match='unavailable'): s.legacy_search(query='data')


def test_total_byte_budget_stops_before_loading_the_next_object():
    s = SearchFixture()
    for n in range(17):
        s.add(f'run-{n:02d}','artifact_paths/mechanism_cards',
              f'{n:02d}'+('x'*(1024*1024-2)),external=True)
    result = s.legacy_search(query='xx',limit=2)
    scan = result['external_scan']
    assert scan['attempted_object_bytes']==scan['total_byte_limit']
    assert scan['verified_objects']==16 and len(s.resolved)==16
    assert scan['skipped_documents'][0]['reason']=='total_byte_limit'
    assert len(result['matches'])==2 and result['results_truncated']
    assert not scan['eligible_scope_complete']
