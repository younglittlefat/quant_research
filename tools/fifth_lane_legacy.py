"""Read-only legacy artifact bridge; execute with backtesting's Python/PYTHONPATH."""
import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from common.mysql_manager import MySQLManager
from common.research_artifact_reader import ResearchArtifactReader
from common.research_artifact_repository import ResearchArtifactRepository
from common.research_mysql_profile import apply_research_mysql_profile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/legacy/fifth-lane'


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane', default='financial_sector_tactical_allocation')
    parser.add_argument('--run')
    parser.add_argument('--export', action='store_true')
    args = parser.parse_args()
    apply_research_mysql_profile('local-defaults')
    repository = ResearchArtifactRepository(MySQLManager(initialize_schema=False))
    reader = ResearchArtifactReader(repository)
    runs = repository.search_runs(strategy_family=args.lane, limit=80)
    compact = [{k: r.get(k) for k in ('run_id', 'run_type', 'status', 'source_path', 'code_commit', 'updated_at')} for r in runs]
    save(OUT / args.lane / 'inventory.json', {'queried_at': datetime.now(timezone.utc).isoformat(), 'runs': compact})
    print(json.dumps(compact[:15], ensure_ascii=True, default=str), flush=True)
    selected = [args.run] if args.run else [r['run_id'] for r in compact[:4]]
    for run_id in selected:
        docs = repository.list_documents(run_id)
        documents = [{k: d.get(k) for k in ('logical_name', 'content_format', 'object_uri', 'sha256')} for d in docs]
        save(OUT / run_id / 'documents.json', documents)
        for name in ('summary.json', 'decision_index.json'):
            try:
                value = reader.read_json(run_id, name)
                path = OUT / run_id / name
                save(path, value)
                print(run_id, name, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)
            except Exception as error:
                print(run_id, name, type(error).__name__, flush=True)
    if args.export:
        export_fsta(repository, reader)


def export_fsta(repository, reader):
    import pandas as pd
    from scripts.research.financial_sector_tactical_allocation.smoke import insight_round_workflow as legacy
    from scripts.research.financial_sector_tactical_allocation.smoke.insight_round_core import SmokeConfig
    from scripts.research_artifacts.query_repository import search_history
    run = '20260711_fsta_2017_insight_cheap_smoke_v4'
    lane = 'financial_sector_tactical_allocation'
    source_root = Path(repository.get_run(run)['source_path'])
    destination = ROOT / 'artifacts/snapshots-fsta-v1/fsta'
    if (destination / 'manifest.json').exists():
        raise ValueError('Snapshot exists; refusing to overwrite')
    destination.mkdir(parents=True, exist_ok=True)
    workflow = object.__new__(legacy.FSTA2017InsightWorkflow)
    workflow.config = SmokeConfig()
    manager = MySQLManager(initialize_schema=False)
    started = time.perf_counter()
    with manager.get_connection() as connection:
        bundle = workflow._load_bundle(connection.cursor(), '20260609')
    entries = {}
    def table(name, frame, source):
        path = destination / (name + '.parquet')
        frame.to_parquet(path, index=False)
        entries[name] = {'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                         'rows': len(frame), 'columns': list(frame), 'source': source}
    for name in ('memberships', 'panel', 'prices', 'state'):
        table(name, getattr(bundle, name), 'legacy read-only MySQL bundle; current provider vintage')
    targets = pd.read_csv(source_root / 'targets.csv')
    for name, method in [('base_targets', 'nonbank_equal_weight_control_month_end_cost20'),
                         ('financial_targets', 'financial_equal_weight_control_month_end_cost20')]:
        table(name, targets[targets.method_id.eq(method)].drop(columns=['method_id','strategy_id','top_n']),
              {'path': str(source_root / 'targets.csv'), 'sha256': hashlib.sha256((source_root / 'targets.csv').read_bytes()).hexdigest(), 'method': method})
    base_id = 'nonbank_equal_weight_control_month_end_cost20'
    for name in ('daily_equity', 'holdings', 'trade_ledger'):
        path = source_root / (name + '.csv')
        frame = pd.read_csv(path)
        table('legacy_base_' + name, frame[frame.method_id.eq(base_id)].drop(columns='method_id'),
              {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    for name in ('method_contract.json', 'source_gate_result.json', 'promotion_decisions.json'):
        value = reader.read_json(run, name)
        save(OUT / run / name, value)
    source_files = {}
    for path in [Path(legacy.__file__), Path(legacy.__file__).with_name('insight_round_core.py'),
                 Path('scripts/research/common/one_shot_execution.py'), Path('scripts/research/common/execution_integrity.py')]:
        path = path.resolve()
        source_files[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        copy = OUT / 'source-code' / path.name
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(path.read_bytes())
    terms = ['overnight','intraday','liquidity','turnover','dispersion','correlation','breadth',
             'beta','tail','gap','trend','reversal','insurer','broker','volatility']
    history = {term: search_history(repository, strategy_family=lane, query=term, limit=5) for term in terms}
    save(OUT / lane / 'history_preflight.json', {'queries': history, 'note': 'Lexical recall requires primary economic mechanism review.'})
    save(destination / 'manifest.json', {'schema':'quant_snapshot.v1','domain':'fsta','entries':entries,
         'source_files':source_files,'parent_run':run,'effective_end':'2026-06-09',
         'limitations':['Adjusted-price continuous-unit research account; not raw-share/dividend-tax/round-lot execution.',
                        'Current-vintage historical provider records and retrospective membership classification.',
                        'All historical periods previously viewed; no independent prospective OOS.']})
    print(json.dumps({'exported':{k:v['rows'] for k,v in entries.items()},'seconds':time.perf_counter()-started}), flush=True)


if __name__ == '__main__':
    main()
