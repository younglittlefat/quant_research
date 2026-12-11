"""Read-only Round5 EMN acceptance: current central and executable evidence."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
import traceback

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.core.knowledge import search_memory
from quant_research.lanes.adapters import Context, StockResearch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--snapshot-root', type=Path, required=True)
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    run = 'round5-emn-acceptance-20260919'
    root = workspace / 'artifacts/research-sessions' / run
    history = root / 'history'
    history.mkdir(parents=True, exist_ok=True)
    store = CentralStore()
    ledger = MySQLResearchLedger('equity_market_neutral', workspace=workspace)
    checks = {}
    for name, call in (
        ('handoff', lambda: ledger.handoff(compact=True)),
        ('task', lambda: session.prepare_session(ledger, goal='Round5 EMN: at least five distinct same-cohort candidates and all economic reviews')),
        ('task_progress', lambda: session.task_progress(ledger)),
    ):
        try:
            checks[name] = {'status': 'passed', 'result': call()}
        except Exception as exc:
            checks[name] = {'status': 'blocked', 'type': type(exc).__name__, 'message': str(exc)}
    sys.path.insert(0, str(workspace / 'tools/research/round5-onboarding'))
    from contracts import CENTRAL_DOCUMENTS
    documents = []
    specs = list(CENTRAL_DOCUMENTS['equity_market_neutral']) + [
        ('20260713_equity_market_neutral_iter42_exact_execution_base', 'summary.json',
         '4fbe329a50a174cdbea1aa3984d14d0764cdb2d1422de4b1ec25d3e291a91c9e')]
    for index, (run_id, logical, expected) in enumerate(specs, 1):
        record = store.legacy_document(run_id, logical)
        assert record['sha256'] == expected, (run_id, logical)
        destination = history / f'{index:02}-{Path(logical).name}.json'
        if record.get('path'):
            shutil.copyfile(record['path'], destination)
            assert file_hash(destination) == expected
            kind = 'exact_bytes'
        else:
            write_json(destination, {'source_sha256': expected, 'body': record['body']})
            kind = 'parsed_inline_readback'
        documents.append({'run_id': run_id, 'logical_name': logical, 'source_sha256': expected,
                          'readback': str(destination), 'readback_sha256': file_hash(destination), 'kind': kind})
    memory, revision = store.get('memory', 'published')
    rows = search_memory(memory, query='', lane='equity_market_neutral', limit=100)
    write_json(history / 'published-memory.json', {'revision': revision, 'rows': rows})

    holdings_hash = 'a295501eb3106f30f04b21b2dd9c945eddb13f8c0d24c07e693625942c186c94'
    holdings_path = store.object_path(holdings_hash)
    assert file_hash(holdings_path) == holdings_hash
    holdings = pd.read_csv(holdings_path, dtype={'trade_date': str})
    candidate = holdings[holdings.item_id.eq('EMN42-B1')]
    snapshot = Snapshot(args.snapshot_root / 'stocks')
    quotes = snapshot.table('quotes')
    codes = set(quotes.ts_code)
    candidate_codes = set(candidate.ts_code)
    excluded = sorted(c for c in candidate_codes if c.startswith(('300', '301', '688', '689')))
    missing = sorted(candidate_codes - codes)
    candidate_days = pd.to_datetime(candidate.trade_date)
    snapshot_info = {'root': str(snapshot.root), 'identity': snapshot.identity,
                     'manifest_sha256': file_hash(snapshot.root / 'manifest.json'),
                     'quote_rows': len(quotes), 'quote_codes': len(codes),
                     'quote_start': str(quotes.trade_date.min()), 'quote_end': str(quotes.trade_date.max())}
    target_info = {'source_sha256': holdings_hash, 'rows': len(candidate), 'symbols': len(candidate_codes),
                   'formations': candidate.trade_date.nunique(), 'start': str(candidate_days.min()),
                   'end': str(candidate_days.max()), 'non_mainboard_symbols': excluded,
                   'symbols_without_snapshot_quotes': missing,
                   'no_new_account_or_return_computed': True}
    try:
        research = StockResearch('equity_market_neutral', Context(args.snapshot_root, initial_cash=1_000_000))
        checks['stock_provider'] = {'status': 'passed', 'market_codes': len(research.market.codes),
                                    'sessions': len(research.evaluation_sessions)}
    except Exception as exc:
        checks['stock_provider'] = {'status': 'blocked', 'type': type(exc).__name__, 'message': str(exc)}
        (root / 'provider-traceback.txt').write_text(traceback.format_exc(), encoding='utf-8')
    receipt = {'run_id': run, 'lane': 'equity_market_neutral', 'observed_at_utc': datetime.now(timezone.utc).isoformat(),
               'workspace': str(workspace), 'checks': checks, 'documents': documents,
               'published_memory_revision': revision, 'published_decisions': len(rows),
               'snapshot': snapshot_info, 'frontier_target_feasibility': target_info,
               'central_ledger_mutations': 0, 'new_accounts': 0, 'N': 0, 'M': 0, 'R': 0,
               'round_complete': False, 'review_coverage': 'undefined: no new candidate account'}
    write_json(root / 'audit.json', receipt)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
