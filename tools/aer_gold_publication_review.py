"""Administrative NAS readback and independent source70/71 verification."""
from copy import deepcopy
from decimal import Decimal
from html import unescape
from pathlib import Path
import argparse
import ast
import json
import re
import shutil
import subprocess

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-publication-review-v1'
KEY = 'adaptive_etf_rotation/gold-publication-source-v26'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-data-ready-continuation.md', 'docs/adaptive-etf-gold-publication-source.md',
    'docs/adaptive-etf-gold-jiangxi-route.md', 'reports/aer-gold-publication-review.md',
    'reports/aer-gold-publication-source.json', 'reports/aer-gold-jiangxi-route.json',
    'tools/aer_gold_publication_source.py', 'tools/aer_gold_publication_inspect.py',
    'tools/aer_gold_jiangxi_route.py', 'tools/aer_gold_jiangxi_inspect.py', 'tools/aer_gold_publication_review.py']
BUNDLED_PYTHON = Path('C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe')


def replay():
    source70 = ROOT / 'artifacts/aer-gold-publication-source-v1'
    source71 = ROOT / 'artifacts/aer-gold-jiangxi-route-v1'
    sources = read_json(source70 / 'capture-receipt.json')['sources']
    pages = []
    for source in sources:
        if source['kind'] != 'regional_page':
            continue
        raw = (source70 / source['file']).read_text(encoding=source['encoding'])
        body = re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]*>', ' ', raw)))
        date = re.search(r'发布日期[：:]\s*(\d{4}-\d{2}-\d{2})', body)[1]
        expected = next(p for p in read_json(source70 / 'regional-pages.json') if p['source']['url'] == source['url'])
        assert date == expected['publication_date']
        if '/jiangxi/' in source['url']:
            hrefs = re.findall(r'(?<![\w_])href\s*=\s*[\"\']([^\"\']+)[\"\']', raw, re.I)
            for row in read_json(source71 / 'capture-receipt.json')['sources']:
                assert row['original_href'] in hrefs
        pages.append({'url': source['url'], 'publication_date': date, 'raw_page_matches_inspection': True})
    decoder = '''from pathlib import Path
import json,re,sys
import pdfplumber
root,out=map(Path,sys.argv[1:]); results=[]
for name in ['004.pdf','005.pdf']:
    path=root/'raw'/name
    with pdfplumber.open(path) as pdf:
        assert len(pdf.pages)==1
        text=pdf.pages[0].extract_text()
    (out/(name+'.txt')).write_text(text,encoding='utf-8')
    section=re.search(r'4\\.\\s*黄金(.*?)Gold(.*?)5\\.\\s*其他',text,re.S)
    assert section,name
    values=re.findall(r'[+-]?\\d+\\.\\d{2}',section[1])
    quantities=re.findall(r'\\d+',section[2])
    months=re.findall(r'2021\\.\\d{2}',text[:text.index('亿美元')])
    results.append({'file':'raw/'+name,'months':months,'values':values,'quantities':quantities})
(out/'independent-pdf-fields.json').write_text(json.dumps({'pdfplumber_version':pdfplumber.__version__,'results':results},ensure_ascii=False,indent=2),encoding='utf-8')
'''
    (OUT / 'independent_pdf_decoder.py').write_text(decoder, encoding='utf-8')
    subprocess.run([str(BUNDLED_PYTHON), '-B', str(OUT / 'independent_pdf_decoder.py'), str(source70), str(OUT)], check=True)
    extracted = read_json(OUT / 'independent-pdf-fields.json')
    fields = 0
    for item in extracted['results']:
        expected = [r for r in read_json(source70 / 'gold-observations.json') if r['source_file'] == item['file']]
        assert item['months'] == [f'2021.{m:02d}' for m in range(1, 13)]
        assert len(item['values']) == len(item['quantities']) == 2 * len(expected)
        for i, row in enumerate(expected):
            for value in item['quantities'][2*i:2*i+2]:
                assert Decimal(value) == Decimal(row['quantity_10000_oz'])
            assert Decimal(item['values'][2*i]) == Decimal(row['gold_100million_usd'])
            assert Decimal(item['values'][2*i+1]) == Decimal(row['gold_100million_sdr'])
            fields += 4
    assert fields == 68
    route_checks = []
    for row in read_json(source71 / 'capture-receipt.json')['sources']:
        matches = [s for s in sources if s['sha256'] == row['sha256']]
        assert len(matches) == 2
        assert all((source70 / s['file']).read_bytes() == (source71 / row['file']).read_bytes() for s in matches)
        route_checks.append({'file': row['file'], 'sha256': row['sha256'], 'identical_source70_files': [s['file'] for s in matches]})
    result = {'raw_page_checks': pages, 'independent_pdf_field_checks': fields, 'independent_pdf_decoder': extracted['pdfplumber_version'],
        'byte_identity_checks': route_checks, 'source70_sha256': file_hash(source70 / 'artifact_bundle.json'),
        'source71_sha256': file_hash(source71 / 'artifact_bundle.json'),
        'biff_boundary': 'Original XLS and prior read-only decode preserved; this independent pass does not claim a second BIFF decoder.',
        'preflight_boundary': 'Bundled pdftotext was absent; pdfplumber was available. Preliminary unanchored display regex matched a header and was not consumed as evidence; final extraction anchors the numbered gold row.'}
    write_json(OUT / 'independent-source-replay.json', result)
    return result


def project_check(destination, names):
    checks = []
    for name in names:
        path = ROOT / name
        value = path.read_text(encoding='utf-8')
        assert '\ufffd' not in value and '\x00' not in value
        if path.suffix == '.py':
            ast.parse(value, filename=name)
        if path.suffix == '.json':
            json.loads(value)
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        checks.append({'path': name, 'sha256': file_hash(path), 'utf8_healthy': True})
    return checks


def main():
    assert Path(central_module.__file__).resolve() == ROOT / 'src/quant_research/adapters/central.py'
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()
    handoff = ledger.handoff(compact=True)
    assert not OUT.exists() and handoff['lease'] is None and not handoff['pending_trials'] and handoff['new_trials'] == 71
    assert before['sha256'] == read_json(ROOT / 'reports/aer-gold-jiangxi-route.json')['handoff']['ledger_sha256']
    assert handoff['plan_allocation'] == {'engineering': 57, 'research': 14}
    assert handoff['budget_remaining']['trials'] == 0 and handoff['budget_remaining']['data_calls'] == 1
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s', ('history_review', KEY))
        assert cursor.fetchone() is None
    OUT.mkdir()
    write_json(OUT / 'lane-before.json', before)
    bundles = []
    for name in ['aer-gold-publication-preparation-v1', 'aer-gold-publication-source-v1',
                 'aer-gold-jiangxi-preparation-v1', 'aer-gold-jiangxi-route-v1']:
        root = ROOT / 'artifacts' / name
        sha = file_hash(root / 'artifact_bundle.json')
        manifest = read_json(store.resolve(sha))
        assert manifest == read_json(root / 'artifact_bundle.json')
        for rel, obj in manifest['files'].items():
            assert file_hash(root / rel) == obj['sha256']
            assert store.resolve(obj['sha256']).read_bytes() == (root / rel).read_bytes()
        bundles.append({'path': str(root / 'artifact_bundle.json'), 'sha256': sha, 'verified_members': len(manifest['files'])})
    independent = replay()
    checks = project_check(OUT / 'project', PROJECT)
    write_json(OUT / 'validation.json', {'source_bundles': bundles, 'independent_checks': independent,
        'project_files': checks, 'temporary_test_directories_created': False, 'completed_sources_modified': False})
    assert ledger.status() == before
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (OUT / rel).read_bytes()
    summary = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'category': 'administrative_source_review',
        'finding': 'Source70 shows an old Shanghai page linked to later annual data; source71 resolves two exact Jiangxi paths to the same five-month files as Shaanxi. Current reachability and page consistency do not certify full monthly historical availability. A205 remains undesigned.',
        'source_bundles': bundles, 'review_bundle': bundle, 'source_ready_for_development': False,
        'limited_unique_stock_months': 5, 'candidate_returns': None, 'new_economic_trials': 0,
        'next_economic_round': 205, 'remaining_plan_capacity': 0, 'remaining_data_calls': 1,
        'prior_ledger_sha256': before['sha256'], 'deployment_allowed': False}
    revision = store.seed('history_review', KEY, summary)
    ledger.decide({'mode': 'broad_search',
        'reason': '70／71 号已核对四个历史页与江西官网精确路径；上海旧页时间对全年附件无效，江西仅五个月且历史路由未证，完整输入仍未准入。',
        'next_action': '评估具体月度公布路线的证据价值，或中心检索后选择其他完整输入；新计划先按既有持续授权同账本有界登记，不重跑 68—71，不以页面或路径日期授予完整资格。',
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle]})
    after = ledger.status()
    a, b = deepcopy(before['state']), deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']:
        a.pop(key, None)
        b.pop(key, None)
    assert a == b and store.get('history_review', KEY) == (summary, revision)
    summary.update(history_review_revision=revision, ledger_sha256=after['sha256'],
        prior_trials_budgets_versions_exposures_confirmations_unchanged=True, handoff=ledger.handoff(compact=True))
    path = ROOT / 'reports/aer-gold-publication-review.json'
    write_json(path, summary)
    obj = store.stage_object(path)
    store.register_objects([obj])
    assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'review_bundle': bundle, 'verified_source_members': sum(x['verified_members'] for x in bundles),
        'independent_pdf_field_checks': independent['independent_pdf_field_checks'], 'ledger_sha256': after['sha256'],
        'remaining': summary['handoff']['budget_remaining']}, ensure_ascii=False))


def final_checks():
    destination = ROOT / 'artifacts/aer-gold-publication-final-checks-v1'
    assert not destination.exists()
    expected = PROJECT + ['reports/aer-gold-publication-review.json']
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(expected)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT / 'reports/aer-gold-publication-review.json')['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    destination.mkdir()
    checks = project_check(destination / 'project', expected)
    write_json(destination / 'validation.json', {'files': checks, 'git_diff_check': 'passed',
        'changed_paths_exact': expected, 'handoff': handoff, 'new_temporary_fixture_directories': False})
    bundle = store.freeze_tree(destination)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (destination / rel).read_bytes()
    print(json.dumps({'final_checks_bundle': bundle, 'files': len(checks), 'handoff': handoff}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--final-checks', action='store_true')
    args = parser.parse_args()
    (final_checks if args.final_checks else main)()
