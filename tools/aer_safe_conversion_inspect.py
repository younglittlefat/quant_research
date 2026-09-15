"""Inventory actual source152 periods, accounting identities and version gaps."""
from datetime import datetime, timedelta
from pathlib import Path
from decimal import Decimal
import json
import re
import xml.etree.ElementTree as ET
import zipfile

from aer_safe_conversion_source import ROOT, OUT, PREP, HISTORY, TRIAL
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger


def main():
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status()
    assert before['state']['trials'][TRIAL]['status'] == 'running' and not (OUT/'review.json').exists()
    decoded = read_json(OUT/'workbook-readback.json'); books = decoded['books']; assert len(books) == 4
    assert sum(len(b['sheets']) for b in books) == 33
    for b in books: assert file_hash(OUT/b['source']['file']) == b['source']['sha256']
    with zipfile.ZipFile(OUT/books[0]['source']['file']) as z:
        root = ET.fromstring(z.read('xl/workbook.xml'))
        prop = root.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}workbookPr')
        attrs = prop.attrib if prop is not None else {}; assert attrs.get('date1904', '0') in ['0','false']
    def cells(sheet):
        return {(r['row'],r['column']): ({**r, 'formula': r['value'], 'value': r['cached_value']}
                if r['type'] == 'f' else r) for r in sheet['cells']}
    def number(v):
        assert isinstance(v,(int,float)) and not isinstance(v,bool)
        value = Decimal(str(v)); assert value.is_finite(); return value
    expected = [f'{2010+i//12}-{i%12+1:02}' for i in range(199)]
    panels = []; lookups = {}; identities = []; documented_gaps = []
    for bi, label in [(0,'conversion'),(1,'cross_border')]:
        for sheet in books[bi]['sheets']:
            if '月度' not in sheet['name']: continue
            c = cells(sheet); usd = '美元' in sheet['name']; currency = 'USD' if usd else 'CNY'
            assert '亿美元' in c[(3,1)]['value'] if usd else '亿元人民币' in c[(3,1)]['value']
            headers = sorted((col,r) for (row,col),r in c.items() if row == 4 and col >= (3 if bi == 0 else 2))
            dates = []; records = []; cols = {}
            for col, cell in headers:
                v = cell['value']
                if bi == 0:
                    assert isinstance(v,(int,float)); date = datetime(1899,12,30)+timedelta(days=v)
                else: date = datetime.fromisoformat(v)
                month = date.strftime('%Y-%m'); dates.append(month); cols[month] = col
                datespec = {'month': month, 'source_column': col, 'header_raw': v, 'header_type': cell['type'],
                            'header_format': cell['format'], 'interpreted_calendar_day': date.date().isoformat()}
                fields = {}
                rows = [5,6,7,15,16,17,25,26,27] if bi == 0 else [5,7,11,16,17,23,25,29,34,35,41,43,47,52,53]
                for row in rows:
                    cellval = c[(row,col)]; number(cellval['value'])
                    fields[str(row)] = {'label': c[(row,1)]['value'], 'value': cellval['value'], 'cell_type': cellval['type'],
                                        'original_formula': cellval.get('formula'), 'value_basis': 'cached_formula_result' if cellval.get('formula') else 'stored_numeric'}
                records.append({**datespec, 'fields': fields, 'monthly_available_at': None, 'first_vintage_certified': False})
                def check(kind, total, terms, tol):
                    residual = number(c[(total,col)]['value'])-sum(sign*number(c[(row,col)]['value']) for row,sign in terms)
                    identities.append({'table': label, 'currency': currency, 'month': month, 'kind': kind,
                                       'residual': str(residual), 'tolerance': str(tol), 'passed': abs(residual) <= tol})
                if bi == 0:
                    for total, own, client in [(5,6,7),(15,16,17),(25,26,27)]: check('own_plus_client_'+str(total),total,[(own,1),(client,1)],Decimal('.0002'))
                    for inflow,outflow,net in [(5,15,25),(6,16,26),(7,17,27)]: check('settlement_minus_sale_'+str(net),net,[(inflow,1),(outflow,-1)],Decimal('.0002'))
                else:
                    for inflow,outflow,net in [(5,23,41),(7,25,43),(11,29,47),(16,34,52),(17,35,53)]: check('receipt_minus_payment_'+str(net),net,[(inflow,1),(outflow,-1)],Decimal('.0000001'))
                    for total,rmb,fx in [(5,16,17),(23,34,35),(41,52,53)]: check('rmb_plus_fx_'+str(total),total,[(rmb,1),(fx,1)],Decimal('.0000001'))
                    gap = number(c[(5,col)]['value'])-number(c[(7,col)]['value'])-number(c[(11,col)]['value'])
                    documented_gaps.append({'currency': currency, 'month': month, 'total_receipt_minus_current_and_capital': str(gap),
                        'source_note': c[(59,1)]['value'], 'accounting_failure_claimed': False})
            assert dates == expected and len(cols) == 199
            panels.append({'table': label, 'currency': currency, 'sheet': sheet['name'], 'rows': records,
                           'original_ref': books[bi]['source']['body_ref'], 'periods': 199, 'start': dates[0], 'end': dates[-1]})
            lookups[(label,currency)] = (c,cols)
    write_json(OUT/'current-monthly-inventory.json', {'panels': panels,
        'date_basis': 'Conversion OOXML workbook uses default1900 epoch; general-format numeric headers converted to calendar months, all199match2010-01..2026-07. Original day values are retained and never publication/trade dates. BIFF date cells independently decoded by their native datemode.',
        'formula_boundary': 'OOXML original formulas and cached values retained; inventory uses explicit cached results. Accounting comparisons check cached/source component consistency, not general Excel recalculation. BIFF expression text unavailable to decoder.',
        'source_ready_for_new_design': False})
    write_json(OUT/'accounting-identities.json', {'checks': identities, 'failures': [r for r in identities if not r['passed']],
        'documented_nonadditivity': documented_gaps,
        'scope': 'Source accounting identities only. Cross-border total versus current+capital difference explicitly documented by issuer due to exempt/late reports; not silently filled or called cashflow corruption.'})
    regional = []; regional_gaps = []
    for bi, label in [(2,'conversion'),(3,'cross_border')]:
        national,cols = lookups[(label,'USD')]
        for sheet in books[bi]['sheets']:
            if '累计' in sheet['name']: continue
            c = cells(sheet); monthnum = int(re.search(r'(\d+)月',sheet['name']).group(1)); month = f'2021-{monthnum:02}'
            headrow = 4 if bi == 2 else 3
            regions = [col for (row,col),cell in c.items() if row == headrow and col >= (3 if bi == 2 else 2) and isinstance(cell['value'],str)]
            assert len(regions) == 36
            notes = [r['value'] for r in c.values() if isinstance(r['value'],str) and '辽宁不含大连' in r['value']]
            if not notes:
                regional_gaps.append({'table': label, 'month': month, 'sheet': sheet['name'], 'regions': len(regions),
                    'reason': 'This worksheet omits the explicit province/city exclusion note present in other months. No scope-certified aggregation here; original cells retained.'})
                continue
            assert len(notes) == 1; note = notes[0]
            assert all(x in note for x in ['不含大连','不含宁波','不含厦门','不含青岛','不含深圳'])
            mapping = [(r,r) for r in range(5,25)] if bi == 2 else [(4,5),(6,7),(7,8),(8,9),(9,10),(10,11),(11,12),(12,13),(13,14),
                (14,23),(16,25),(17,26),(18,27),(19,28),(20,29),(21,30),(22,31),(23,32),
                (24,41),(26,43),(27,44),(28,45),(29,46),(30,47),(31,48),(32,49),(33,50)]
            for rr,nr in mapping:
                assert re.sub(r'\s+','',c[(rr,1)]['value']) == re.sub(r'\s+','',national[(nr,1)]['value'])
                total = sum(number(c[(rr,col)]['value']) for col in regions)
                value = number(national[(nr,cols[month])]['value']); tolerance = Decimal('.00185') if bi == 2 else Decimal('.0000001')
                residual = total-value
                regional.append({'table': label, 'month': month, 'label': c[(rr,1)]['value'], 'regional_row': rr, 'national_row': nr,
                    'regions': len(regions), 'regional_sum': str(total), 'national': str(value), 'residual': str(residual),
                    'tolerance': str(tolerance), 'passed': abs(residual) <= tolerance,
                    'original_regional_sha256': books[bi]['source']['sha256'], 'note': note})
    write_json(OUT/'regional-reconciliation.json', {'checks': regional, 'failures': [r for r in regional if not r['passed']], 'scope_gaps': regional_gaps,
        'scope': '36 nonoverlapping bank-location regions, explicit exclusions respected. Different publication versions; mismatches are retained, never repaired into agreement.'})
    clocks = []
    for i in ['002','003']:
        raw = (OUT/'raw'/i/'decoded.html').read_text(encoding='utf-8'); receipt = read_json(OUT/'raw'/i/'receipt.json')
        matches = re.findall(r'RELEASETIME\s*=\s*"([^"]+)"',raw); assert matches == ['2026-08-17 16:30:00']
        clocks.append({'url': receipt['url'], 'body_sha256': receipt['body_ref']['sha256'], 'release_time_field': matches[0],
            'http_last_modified': receipt['http_last_modified'], 'capture_time': receipt['started_at'],
            'all_prior_months_known_then': False, 'reason': 'Current wrapper publication is later than the Base end2026-07-16; path creation year is not monthly release availability.'})
    write_json(OUT/'publication-clock-inventory.json', {'current_wrappers': clocks, 'monthly_first_visible_records': 0,
        'open_gap': 'Need monthly original releases with own period/fields and timestamp; current full-series values may be revised. No arbitrary lag or old URL date assignment.'})
    next_action = ('Preserve all8successful originals and decoded sheets; do not refetch unchanged catalogs/attachments. '
        'Before any A214 design, register a bounded investigation of original monthly SAFE bank FX conversion and client cross-border release pages with their own publication times, starting with2021monthly originals and the2026tail. '
        'Reconcile actually published core totals against this current vintage without backdating revisions; retain bank own/client, currency and nonadditive-account distinctions. '
        'Resolve any current regional discrepancy from actual original labels/versions, not numeric patching. '
        'Only after the intended complete historical field/clock scope and full44carrier actual Base preparation pass may economic selection begin. '
        'A203 failures and all original scientific, budget, exposure and future-confirmation boundaries remain; no qualified replacement.')
    result = {'status': 'source_inventory_complete_monthly_clock_unqualified', 'candidate_designed': False,
        'source_ready_for_new_design': False, 'new_accounts': 0, 'candidate_full_return': None, 'deployment_qualified': False,
        'requests': 8, 'received_bytes': sum(r['byte_size'] for r in read_json(OUT/'network-calls.json')['calls']),
        'workbooks': 4, 'sheets': 33, 'monthly_panels': 4, 'months_per_panel': 199, 'range': ['2010-01','2026-07'],
        'accounting_checks': len(identities), 'accounting_failures': sum(not r['passed'] for r in identities),
        'regional_checks': len(regional), 'regional_failures': sum(not r['passed'] for r in regional), 'regional_scope_gap_months': regional_gaps,
        'documented_nonadditivity_rows': len(documented_gaps), 'monthly_first_visible_records': 0,
        'observed': 'All8GETs succeeded: fourHTML andfourworkbooks/33sheets;199monthly periods perUSD/CNY conversion/payment panel. Actual bank/client, transaction-account andcurrency columns retained; monthly original availability remains absent.',
        'explanation': 'Current long history is observable, but both wrappers explicitly release2026-08-17 afterBaseend; old2018/2023URLpaths do not prove earlier monthly access. Source currency/conversion/payment identities remain distinct.',
        'memory_application': read_json(HISTORY/'history-application.json')['memory_application'],
        'failure_boundary': 'No complete historically timed input admission. Original SAFE annual-update conflicts and A203fourpowerfailures retained; no FX-loan proxy substitution, revised-series backdating or candidate return claim.',
        'reopen_condition': 'Actual monthly original release/version evidence for required fields and complete Base dependencies; any regional mismatch separately explained with source evidence.',
        'next_action': next_action}
    write_json(OUT/'review.json', result); (OUT/Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    assert l.status() == before
    print(json.dumps({k:result[k] for k in ['requests','received_bytes','workbooks','sheets','months_per_panel','accounting_checks','accounting_failures','regional_checks','regional_failures','monthly_first_visible_records']}, ensure_ascii=False))


if __name__ == '__main__': main()
