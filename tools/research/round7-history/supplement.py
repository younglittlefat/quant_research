"""Follow only the observed remaining paths and three exact trend source roots."""
from pathlib import Path
import json
import subprocess
from quant_research.adapters.storage import read_json, write_json
from probe import ART
from recover import OLD, digest, variants


def main():
    catalog = read_json(ART / 'exact-catalog.json')['items']; output = []
    for row in catalog:
        item = row['original']; run = item['run_id']; sha = item.get('sha256')
        if '_iter104_research_retrospective' in run or '_iter105_research_retrospective' in run or run == 'iter42_retro_smoke':
            paths = []
            if run == 'iter42_retro_smoke':
                # Same iteration, known formal-run archive; only complete old SHA proves sameness.
                paths.append(Path('D:/bt_shared_data/research_artifacts/adaptive_etf_rotation/20260613_adaptive_etf_rotation_iter42_research_retrospective/mechanism_cards.csv'))
            else:
                # Top-level inventory observed D:/bt_agents as retained historical checkouts.
                for root in sorted(Path('D:/bt_agents').iterdir()):
                    if root.is_dir():
                        for suffix in [f'results/research_analysis/adaptive_etf_rotation/{run}', f'data/research_artifacts/adaptive_etf_rotation/{run}']:
                            paths.append(root / suffix / 'mechanism_cards.csv')
            record = {'original': item, 'path_probes': [], 'matches': []}
            for p in paths:
                probe = {'path': str(p), 'exists': p.is_file()}
                if p.is_file():
                    raw = p.read_bytes(); probe.update(sha256=digest(raw), byte_size=len(raw), checks=[])
                    for operation, data in variants(raw):
                        match = digest(data) == sha
                        probe['checks'].append({'operation': operation, 'sha256': digest(data), 'matches_original': match})
                        if match:
                            out = ART / 'recovered' / run / 'mechanism_cards.csv'; out.parent.mkdir(parents=True, exist_ok=True); out.write_bytes(data)
                            record['matches'].append({'source_path': str(p), 'source_sha256': digest(raw), 'operation': operation, 'recovered_path': str(out), 'sha256': sha, 'byte_size': len(data)})
                record['path_probes'].append(probe)
            output.append(record)
        if item['lane'] == 'trend_following':
            record = {'original': item, 'git_history': [], 'registered_names': [d['logical_name'] for d in row['documents']], 'run_metadata': row['run']}
            for rr in row['run']:
                rel = rr['source_path']
                commits = subprocess.run(['git', '-C', str(OLD), 'log', '--all', '--format=%H', '--', rel], capture_output=True, check=True).stdout.decode().splitlines()
                for commit in commits:
                    files = subprocess.run(['git', '-C', str(OLD), 'ls-tree', '-r', '--name-only', commit, '--', rel], capture_output=True, check=True).stdout.decode().splitlines()
                    record['git_history'].append({'commit': commit, 'source_root': rel, 'files': files})
            d = next(d for d in row['documents'] if d['logical_name'] == 'summary.json')
            source = d['content_json_bytes']; raw = Path(source['path']).read_bytes(); assert digest(raw) == d['sha256']
            summary = json.loads(raw)
            record['actual_summary'] = {'source': source, 'logical_name': 'summary.json', 'keys': list(summary), 'output_files': summary.get('output_files'),
                                         'contract': summary.get('contract'), 'hypotheses': summary.get('hypotheses')}
            output.append(record)
    write_json(ART / 'supplement-probe.json', output)
    for r in output:
        print(r['original']['run_id'], 'matching_sources', len(r.get('matches', [])), 'git_versions', len(r.get('git_history', [])))


if __name__ == '__main__':
    main()
