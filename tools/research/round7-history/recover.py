"""Bounded path/alias checks; only the complete original SHA permits recovery.

No historical generator, market simulation, economic contract or ledger is run.
Serialization probes use already archived content and literal column/key order
from the original writer. A semantic match alone is never accepted.
"""
from pathlib import Path
import ast
import hashlib
import json
import shutil
import subprocess

import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from probe import ROOT, ART, REPORT

OLD = Path('D:/git/backtesting')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def variants(raw):
    yield 'unchanged', raw
    if b'\r' not in raw:
        yield 'LF_to_CRLF', raw.replace(b'\n', b'\r\n')
    if b'\r\n' in raw:
        yield 'CRLF_to_LF', raw.replace(b'\r\n', b'\n')
    if raw.startswith(b'\xef\xbb\xbf'):
        yield 'remove_UTF8_BOM', raw[3:]


def exact_paths(row, store):
    item = row['original']; run = item['run_id']; lane = item['lane']
    doc = next((x for x in row['documents'] if x['logical_name'] == item['logical_name']), {})
    basename = Path(doc.get('object_uri') or item['logical_name']).name
    paths = []
    for ref in [doc, *row.get('same_sha_documents', []), *row.get('same_sha_blobs', [])]:
        uri = ref.get('object_uri')
        if uri and not uri.startswith('bt-archive:'):
            p = Path(uri)
            paths.append(p if p.is_absolute() else OLD / p)
        meta = json.loads(ref.get('metadata_json') or '{}')
        if meta.get('source_path'):
            paths.append(OLD / meta['source_path'])
    for base in ['D:/bt_shared_data', 'D:/git/bt_shared_data', 'D:/bt_agent_data', 'D:/bt_aer_goal/data']:
        for sub in [f'research_artifacts/{lane}/{run}', f'research_rounds/{run}', f'results/research_rounds/{run}',
                    f'results/research_analysis/{lane}/{run}', f'tmp/{run}', f'research_tmp/{run}']:
            paths.append(Path(base) / sub / basename)
    for wt in [OLD, OLD / '.worktrees/trend-capital-100k', OLD / '.worktrees/trend-live-window-comparison']:
        for runrow in row['run']:
            paths.append(wt / runrow['source_path'] / basename)
    sha = item.get('sha256')
    if sha:
        for sub in ['quant_research/objects/sha256', 'research_report_documents/sha256', 'research_reports/objects/sha256']:
            paths.append(store.archive_root / sub / sha[:2] / sha[2:4] / sha)
    return list(dict.fromkeys(paths))


def main():
    store = CentralStore(); catalog = read_json(ART / 'exact-catalog.json'); output = []
    for row in catalog['items']:
        item = row['original']; sha = item.get('sha256'); run = item['run_id']
        result = {'original': item, 'path_probes': [], 'alias_probes': [], 'git_probes': [], 'serialization_probes': []}
        matches = []
        def test(source, raw, source_identity, kind):
            checks = []
            for operation, candidate in variants(raw):
                observed = digest(candidate)
                checks.append({'operation': operation, 'sha256': observed, 'byte_size': len(candidate), 'matches_original': sha is not None and observed == sha})
                if sha is not None and observed == sha:
                    matches.append((candidate, {'source': source, 'source_sha256': source_identity, 'operation': operation, 'kind': kind}))
            return checks

        for p in exact_paths(row, store):
            record = {'path': str(p), 'exists': p.is_file()}
            if p.is_file():
                raw = p.read_bytes(); record.update(byte_size=len(raw), sha256=digest(raw))
                record['checks'] = test(str(p), raw, digest(raw), 'exact_path')
            result['path_probes'].append(record)
        # Same actual filename / exact same registered identity only, within this run.
        filename = Path(next((x.get('object_uri') for x in row['documents'] if x['logical_name'] == item['logical_name']), '') or item['logical_name']).name
        for d in row['documents']:
            if d['logical_name'] not in [filename, item['logical_name']] and d['sha256'] != sha:
                continue
            for field in ['content_json_bytes', 'content_text_bytes']:
                if d.get(field):
                    source = d[field]; raw = Path(source['path']).read_bytes()
                    result['alias_probes'].append({'logical_name': d['logical_name'], 'source': source,
                        'checks': test(source['path'], raw, source['sha256'], 'mysql_inline_original')})
            if not d.get('content_json_bytes') and not d.get('content_text_bytes') and d.get('sha256'):
                try:
                    p = store.resolve(d['sha256']); raw = p.read_bytes()
                    result['alias_probes'].append({'logical_name': d['logical_name'], 'source': str(p), 'sha256': d['sha256'],
                        'checks': test(str(p), raw, d['sha256'], 'nas_registered_alias')})
                except Exception as exc:
                    result['alias_probes'].append({'logical_name': d['logical_name'], 'sha256': d['sha256'], 'error': str(exc)})
        # Exact old path history, not a repository-wide content sweep.
        for rr in row['run']:
            rel = (Path(rr['source_path']) / filename).as_posix()
            commits = subprocess.run(['git', '-C', str(OLD), 'log', '--all', '--format=%H', '--', rel], capture_output=True, check=True).stdout.decode().splitlines()
            grecord = {'path': rel, 'commits': commits, 'versions': []}
            for commit in commits:
                blob = subprocess.run(['git', '-C', str(OLD), 'show', commit + ':' + rel], capture_output=True)
                if blob.returncode == 0:
                    grecord['versions'].append({'commit': commit, 'checks': test(commit + ':' + rel, blob.stdout, digest(blob.stdout), 'git_original')})
            result['git_probes'].append(grecord)
        result['matching_sources'] = [m[1] for m in matches]
        if matches:
            raw, route = matches[0]
            out = ART / 'recovered' / run / filename; out.parent.mkdir(parents=True, exist_ok=True); out.write_bytes(raw)
            assert file_hash(out) == sha
            result.update(status='recovered_exact_sha_local_pending_registration', recovered_path=str(out), recovered_byte_size=len(raw), route=route)
        else:
            result['status'] = 'not_registered_name' if not sha else 'no_exact_byte_match_yet'
        output.append(result)
        print(json.dumps({'run': run, 'status': result['status'], 'existing_paths': sum(p['exists'] for p in result['path_probes']), 'git_versions': sum(len(p['versions']) for p in result['git_probes'])}, ensure_ascii=False), flush=True)
    write_json(ART / 'recovery-probe.json', output)


if __name__ == '__main__':
    main()
