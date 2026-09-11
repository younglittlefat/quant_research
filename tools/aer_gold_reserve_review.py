"""Administrative NAS readback and independent raw-source checks for68/69."""
from copy import deepcopy
from decimal import Decimal
from html import unescape
from pathlib import Path
from zipfile import ZipFile
import ast
import json
import re
import shutil
import xml.etree.ElementTree as ET

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-reserve-review-v1'
KEY = 'adaptive_etf_rotation/gold-reserve-source-v26'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-data-ready-continuation.md', 'docs/adaptive-etf-gold-reserve-source.md', 'docs/adaptive-etf-gold-reserve-workbooks.md',
    'reports/aer-gold-reserve-review.md', 'reports/aer-gold-reserve-source.json', 'reports/aer-gold-reserve-workbooks.json',
    'tools/aer_gold_reserve_source.py', 'tools/aer_gold_reserve_inspect.py', 'tools/aer_gold_reserve_workbooks.py',
    'tools/aer_gold_workbook_decode.py', 'tools/aer_gold_workbook_inspect.py', 'tools/aer_gold_reserve_review.py']


def clean(v): return re.sub(r'\s+', '', str(v))


def source_replay():
    source68 = ROOT / 'artifacts/aer-gold-reserve-source-v1'
    stock68 = {r['month']: r for r in read_json(source68 / 'monthly-stocks.json') if r['quantity_10000_oz'] is not None}
    html_checks = []
    for source in read_json(source68 / 'capture-receipt.json')['sources']:
        if source['kind'] != 'annual_table': continue
        raw = (source68 / source['file']).read_text(encoding=source['encoding'])
        rows = []
        for match in re.finditer(r'<tr\b[^>]*>(.*?)</tr\s*>', raw, re.I | re.S):
            cells = re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]\s*>', match[1], re.I | re.S)
            rows.append([clean(unescape(re.sub(r'<[^>]*>', '', c))) for c in cells])
        header = next(r for r in rows if len(r) == 13 and r[0].startswith('项目'))
        gold = next(r for r in rows if len(r) == 25 and r[0].startswith('4.') and '黄金' in r[0])
        quantity = next(r for r in rows if len(r) == 25 and any('万盎司' in c for c in r))
        checked = 0
        for i, period in enumerate(header[1:]):
            key = period.replace('.', '-'); q = quantity[2*i+1:2*i+3]
            if key not in stock68:
                assert q == ['', '']; continue
            row = stock68[key]
            assert q[0] == q[1] and Decimal(q[0].removesuffix('万盎司')) == Decimal(row['quantity_10000_oz'])
            assert Decimal(gold[2*i+1]) == Decimal(row['gold_100million_usd'])
            assert Decimal(gold[2*i+2]) == Decimal(row['gold_100million_sdr'])
            checked += 4
        html_checks.append({'source': source['file'], 'year': source['year'], 'independent_gold_field_checks': checked})
    source69 = ROOT / 'artifacts/aer-gold-reserve-workbooks-v1'
    stocks = read_json(source69 / 'workbook-stocks.json'); xlsx_checks = []
    ns = {'x': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    for source in read_json(source69 / 'capture-receipt.json')['sources']:
        path = source69 / source['file']
        if not path.read_bytes().startswith(b'PK'): continue
        with ZipFile(path) as archive:
            shared = []
            if 'xl/sharedStrings.xml' in archive.namelist():
                shared = [
                        ''.join(t.text or '' for t in item.findall('.//x:t', ns))
                        for item in ET.fromstring(archive.read('xl/sharedStrings.xml')).findall('x:si', ns)]
            workbook = ET.fromstring(archive.read('xl/workbook.xml'))
            first = workbook.find('x:sheets/x:sheet', ns); rid = first.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']
            relations = ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))
            target = next(r.attrib['Target'] for r in relations if r.attrib['Id'] == rid)
            target = target.lstrip('/') if target.startswith('/') else 'xl/' + target
            cells = {}; formulas = []
            for cell in ET.fromstring(archive.read(target)).findall('.//x:sheetData/x:row/x:c', ns):
                coord = cell.attrib['r']; typ = cell.attrib.get('t', 'n'); v = cell.find('x:v', ns)
                if cell.find('x:f', ns) is not None: formulas.append(coord)
                if typ == 's': value = shared[int(v.text)]
                elif typ == 'inlineStr': value = ''.join(t.text or '' for t in cell.findall('.//x:t', ns))
                else: value = v.text if v is not None else ''
                cells[coord] = value
            def coords(ref):
                m = re.fullmatch(r'([A-Z]+)(\d+)', ref); col = 0
                for c in m[1]: col = col*26 + ord(c)-64
                return int(m[2]), col
            mapped = {coords(k): v for k,v in cells.items()}
            header = next(r for (r,c),v in mapped.items() if c == 1 and '项目' in v)
            goldrow = next(r for (r,c),v in mapped.items() if c == 1 and clean(v).startswith('4.黄金'))
            quantity_cells = {(r,c): v for (r,c),v in mapped.items() if '万盎司' in v}
            expected = [r for r in stocks if r['source_file'] == source['file']]
            assert len(quantity_cells) == 2*len(expected)
            count = 0
            for row in expected:
                qr = row['quantity_cell']['row']; qc = row['quantity_cell']['column']
                month = format(Decimal(clean(mapped[(header,qc)])), '.2f').replace('.', '-')
                assert month == row['month']
                for c in [qc,qc+1]:
                    assert quantity_cells[(qr,c)] == row['quantity_cell']['raw_value']
                for c,field in [(qc,'gold_100million_usd'),(qc+1,'gold_100million_sdr')]:
                    assert abs(Decimal(clean(mapped[(goldrow,c)]))-Decimal(row[field])) <= Decimal('1e-8')
                count += 4
            xlsx_checks.append({'file': source['file'], 'stock_months': len(expected), 'independent_gold_field_checks': count,
                'source_xml_formula_cells': formulas})
    result = {'html': html_checks, 'xlsx': xlsx_checks, 'html_field_checks': sum(r['independent_gold_field_checks'] for r in html_checks),
        'xlsx_field_checks': sum(r['independent_gold_field_checks'] for r in xlsx_checks),
        'method': 'Independent raw tr/td extraction and OOXML zip/XML parsing, without importing either source inspector or openpyxl.',
        'biff_boundary': 'Three original BIFF workbooks retain xlrd/raw-byte and cross-format evidence; this independent XML pass does not claim to decode them.',
        'no_strategy_targets_or_returns': True}
    write_json(OUT / 'independent-source-replay.json', result)
    return result


def main():
    assert Path(central_module.__file__).resolve() == ROOT / 'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); handoff = ledger.handoff(compact=True)
    assert not OUT.exists() and handoff['lease'] is None and not handoff['pending_trials'] and handoff['new_trials'] == 69
    assert before['sha256'] == read_json(ROOT / 'reports/aer-gold-reserve-workbooks.json')['handoff']['ledger_sha256']
    assert handoff['plan_allocation'] == {'engineering':55,'research':14}
    assert handoff['budget_remaining']['trials'] == handoff['budget_remaining']['data_calls'] == 0
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s', ('history_review', KEY))
        assert cursor.fetchone() is None
    OUT.mkdir(); write_json(OUT / 'lane-before.json', before)
    bundles = []
    for name in ['aer-history-v26','aer-gold-reserve-preparation-v1','aer-gold-reserve-source-v1',
        'aer-gold-reserve-workbooks-preparation-v1','aer-gold-reserve-workbooks-v1']:
        root = ROOT / 'artifacts' / name; path = root / 'artifact_bundle.json'; sha = file_hash(path)
        manifest = read_json(store.resolve(sha)); assert manifest == read_json(path)
        for rel,obj in manifest['files'].items():
            assert file_hash(root / rel) == obj['sha256'] and store.resolve(obj['sha256']).stat().st_size == obj['byte_size']
        bundles.append({'path': str(path), 'sha256': sha, 'verified_members': len(manifest['files'])})
    replay = source_replay(); text_checks = []
    for name in PROJECT:
        path = ROOT / name; value = path.read_text(encoding='utf-8'); assert '\ufffd' not in value and '\x00' not in value
        if path.suffix == '.py': ast.parse(value, filename=name)
        if path.suffix == '.json': json.loads(value)
        destination = OUT / 'project' / name; destination.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(path,destination)
        text_checks.append({'path':name, 'sha256':file_hash(path), 'utf8_healthy':True})
    write_json(OUT / 'validation.json', {'source_bundles':bundles, 'independent_source_replay':replay, 'project_text_checks':text_checks,
        'temporary_fixture_directories_created':False, 'raw_inputs_or_completed_results_modified':False, 'new_strategy_targets_or_accounts':False})
    write_json(OUT / 'future-route-discovery.json', {'status':'web_discovery_only_not_source_qualification',
        'query_examples':['site.safe.gov.cn 2021 6月 黄金储备 6264','site.safe.gov.cn 数据公布时间表 2021 官方储备资产'],
        'urls':['https://www.safe.gov.cn/shanghai/2021/0812/1576.html','https://www.safe.gov.cn/safe/file/file/20220811/5078a079430643b4a7382787a6446db4.pdf'],
        'no_source70_plan_or_requests':True, 'boundary':'Search returned apparent historical routes; full original bytes, period and publication identity not yet captured or certified.'})
    assert ledger.status() == before
    bundle = store.freeze_tree(OUT)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert file_hash(OUT / rel) == obj['sha256'] and store.resolve(obj['sha256']).stat().st_size == obj['byte_size']
    summary = {'schema':1,'lane':'adaptive_etf_rotation','category':'administrative_source_review',
        'finding':'Source68/69 recovered six annual gold reserve tables and24workbooks;68currentmonthlystocks match across formats, but monthlypublicavailabilityandfirstvintagesremainunproven. NoA205design.',
        'source_bundles':bundles,'review_bundle':bundle,'source_ready_for_development':False,'monthly_stocks_current_vintage':68,
        'new_economic_trials':0,'candidate_returns':None,'next_economic_round':205,'prior_ledger_sha256':before['sha256'],
        'remaining_plan_capacity':0,'remaining_data_calls':0,'deployment_allowed':False}
    revision = store.seed('history_review', KEY, summary)
    ledger.decide({'mode':'broad_search','reason':'68／69号黄金储备数量与附件已核对，68个月跨格式一致；月度公开时间／首发版本仍未准入，A205未设计。',
        'next_action':'核对具体历史公布路线的证据价值，或寻找其他真实可用输入机制；新计划及请求先依既有持续授权同账本有界登记。不要重抓68／69或用路径日期赋予资格，保留全部旧失败和10份历史文档缺口。',
        'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle]})
    after = ledger.status(); a=deepcopy(before['state']); b=deepcopy(after['state'])
    for k in ['mode','next_reason','next_action','resume_condition','notifications']: a.pop(k,None);b.pop(k,None)
    assert a == b and store.get('history_review',KEY) == (summary,revision)
    summary.update(history_review_revision=revision,ledger_sha256=after['sha256'],
        prior_trials_budgets_versions_exposures_confirmations_unchanged=True,handoff=ledger.handoff(compact=True))
    path=ROOT/'reports/aer-gold-reserve-review.json';write_json(path,summary)
    obj=store.stage_object(path);store.register_objects([obj]);assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'review_bundle':bundle,'verified_source_members':sum(x['verified_members'] for x in bundles),
        'html_field_checks':replay['html_field_checks'],'xlsx_field_checks':replay['xlsx_field_checks'],
        'ledger_sha256':after['sha256'],'remaining':summary['handoff']['budget_remaining']},ensure_ascii=False))


if __name__ == '__main__': main()
