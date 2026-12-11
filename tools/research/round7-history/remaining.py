"""Finish the two bounded missing-card investigations without running research."""
from pathlib import Path
import json
import shutil
import subprocess
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from probe import ART, select, safe_document
from recover import OLD


def main():
    store = CentralStore(); results = []
    for number, name in [(104, 'pit_stress_source_rebuild'), (105, 'execution_gap_realizability')]:
        run = f'20260625_adaptive_etf_rotation_iter{number}_{name}_batch'
        retro = f'20260625_adaptive_etf_rotation_iter{number}_research_retrospective'
        writer = OLD / f'scripts/research/adaptive_etf_rotation/diagnostics/adaptive_etf_rotation_iter{number}_research_retrospective.py'
        copy = ART / 'serialization-sources' / writer.name
        copy.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(writer, copy)
        record = {'run_id': retro, 'writer': {'path': str(writer), 'sha256': file_hash(writer), 'archived_path': str(copy)},
                  'method': 'Inspect original writer only: cards require the old item_outcomes values; no writer or backtest executed.',
                  'input_run_id': run, 'summary': store.legacy_document(run, 'summary.json'), 'input_probes': []}
        with store.connection() as con, con.cursor() as cur:
            docs = select(cur, 'SELECT run_id,logical_name,content_format,content_json,content_text,object_uri,sha256,byte_size,metadata_json '
                          'FROM research_artifact_document WHERE run_id=%s AND logical_name=%s', (run, f'artifact_paths/iter{number}_item_outcomes'))
            assert len(docs) == 1
            doc = docs[0]; sha = doc['sha256']; record['registered_input'] = safe_document(doc)
            aliases = select(cur, 'SELECT run_id,logical_name,object_uri,sha256,byte_size,metadata_json FROM research_artifact_document WHERE sha256=%s', (sha,))
            record['input_aliases'] = aliases
        for alias in aliases:
            filename = Path(alias['object_uri']).name; source_run = alias['run_id']
            paths = [Path(alias['object_uri'])]
            for root in ['D:/bt_shared_data/research_artifacts/adaptive_etf_rotation', 'D:/git/bt_shared_data/research_artifacts/adaptive_etf_rotation',
                         'D:/git/backtesting/results/research_analysis/adaptive_etf_rotation']:
                paths.append(Path(root) / source_run / filename)
            paths.append(Path(f'D:/bt_aer_goal/codex/codex/aer_iter{number}_goal2/backtesting/results/research_analysis/adaptive_etf_rotation') / source_run / filename)
            for path in paths:
                record['input_probes'].append({'path': str(path), 'exists': path.is_file(), 'sha256': file_hash(path) if path.is_file() else None})
            rel = f'results/research_analysis/adaptive_etf_rotation/{source_run}/{filename}'
            commits = subprocess.run(['git', '-C', str(OLD), 'log', '--all', '--format=%H', '--', rel], check=True, capture_output=True).stdout.decode().splitlines()
            record['input_probes'].append({'git_path': rel, 'git_commits': commits})
        # The old summary gives an additional, exact historical checkout path.
        path = Path(f'D:/bt_aer_goal/codex/codex/aer_iter{number}_goal2/backtesting/results/research_analysis/adaptive_etf_rotation') / retro / 'mechanism_cards.csv'
        record['card_original_checkout'] = {'path': str(path), 'exists': path.is_file(), 'sha256': file_hash(path) if path.is_file() else None}
        try:
            record['input_readback'] = store.legacy_document(run, f'artifact_paths/iter{number}_item_outcomes')
        except Exception as exc:
            record['input_readback_error'] = str(exc)
        available = [p for p in record['input_probes'] if p.get('sha256') == sha]
        record['exact_input_available'] = bool(available or record.get('input_readback'))
        record['outcome'] = 'unresolved_original_card_and_required_outcome_bytes' if not record['exact_input_available'] else 'input_found_requires_explicit_inspection'
        results.append(record)
        print(number, record['outcome'], flush=True)
    write_json(ART / 'remaining-source-probe.json', results)


if __name__ == '__main__':
    main()
