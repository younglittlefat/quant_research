"""Source97: reconcile exact errata cells with immutable source96 originals."""
from decimal import Decimal, ROUND_HALF_UP
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-errata-v1'


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.items = []; self.anchor = None

    def handle_starttag(self, tag, attrs):
        if tag == 'a': self.anchor = {'href': dict(attrs).get('href'), 'text': ''}

    def handle_data(self, data):
        if self.anchor is not None: self.anchor['text'] += data

    def handle_endtag(self, tag):
        if tag == 'a' and self.anchor is not None:
            if self.anchor['href']:
                self.anchor['text'] = ' '.join(self.anchor['text'].split())
                self.items.append(self.anchor)
            self.anchor = None


def main():
    assert not (OUT/'reconciliation.json').exists() and not (OUT/'review.json').exists()
    store = CentralStore()
    report96 = read_json(ROOT/'reports/aer-petroleum-input.json')
    manifest = read_json(store.resolve(report96['evidence_ref']['sha256']))
    reads = []

    def original(name):
        obj = manifest['files'][name]; path = store.resolve(obj['sha256'])
        assert path.read_bytes() == (ROOT/'artifacts/aer-petroleum-input-v1'/name).read_bytes()
        reads.append({'file': name, 'sha256': obj['sha256'], 'actual_nas_bytes_equal': True})
        return path

    vintages = read_json(original('original-vintages.json'))
    diagnosis = read_json(original('failed-source-inspection/diagnosis.json'))
    receipt96 = read_json(original('capture-receipt.json'))
    inspection = read_json(OUT/'workbook-inspection.json')
    receipt = read_json(OUT/'capture-receipt.json')
    assert inspection['unique_workbooks_read'] == 1 and inspection['original_files_unchanged']
    assert [r['status'] for r in inspection['workbooks']] == ['read', 'same_bytes', 'same_bytes']
    workbook = inspection['workbooks'][0]
    assert workbook['sheet_names'] == ['Appendix E'] and workbook['nonempty_cells'] == 175
    assert all(file_hash(OUT/r['file']) == workbook['sha256'] for r in receipt['sources'])
    cells = workbook['sheets'][0]['cells']; cell = {r['cell']: r['value'] for r in cells}
    assert all(r['data_type'] != 'f' and r['value'] == r['cached_value'] for r in cells)
    assert cell['A3'] == 'Errata as of December 22, 2023'
    assert cell['F17'].startswith('2023-12-15') and cell['G17'] == 93.73 and cell['H17'] == 88.394
    arithmetic = []
    for row in range(6, 24):
        g, h, difference = [Decimal(str(cell[f'{c}{row}'])) for c in ['G', 'H', 'I']]
        residual = h-g-difference
        assert abs(residual) < Decimal('0.0000000001')
        arithmetic.append({'range': f'G{row}:I{row}', 'residual': str(residual),
            'tolerance_only_for_original_binary_float_serialization': '0.0000000001'})
    original_checks = []
    for row in range(12, 18):
        assert [cell[f'{c}{row}'] for c in ['B', 'C', 'D', 'E']] == [
            'U.S.', 'Propane/Propylene', 'Stocks', 'Million barrels']
        week = cell[f'F{row}'][:10]
        old = next(r for r in vintages['releases'] if r['data_week'] == week)
        assert old['parse_status'] == 'parsed'
        original(old['source']['file'])
        published = Decimal(str(cell[f'G{row}']))
        rounded = published.quantize(Decimal('.1'), rounding=ROUND_HALF_UP)
        assert rounded == Decimal(old['values']['propane_propylene']['current'])
        original_checks.append({'observation_week': week, 'release_date': old['release_date'],
            'pdf_sha256': old['source_sha256'], 'workbook_range': f'F{row}:I{row}',
            'workbook_published_value': str(published), 'original_pdf_current': str(rounded),
            'same_after_source_display_rounding': True})
    explained = []; remaining = []; linked_sources = []
    for record in diagnosis['records']:
        for issue in record['unexplained_arithmetic_differences']:
            item = {'release_date': record['archive_release'], 'data_week': record['week'],
                'pdf_sha256': record['pdf_sha256'], **issue}
            if issue['field'] == 'propane_propylene':
                base = Decimal(str(cell['H17']))
                delta = Decimal(issue['shown_current'])-base
                rounded = delta.quantize(Decimal('.1'), rounding=ROUND_HALF_UP)
                assert rounded == Decimal(issue['own_change'])
                item.update(corrected_base_cell='Appendix E!H17', corrected_base=str(base),
                    original_base_cell='Appendix E!G17', current_display_minus_corrected_base=str(delta),
                    rounded_comparison=str(rounded), original_source96_gate_unchanged=True)
                explained.append(item)
            else:
                item['qualification'] = 'No exact corrected value for this field in this workbook'
                remaining.append(item)
        page = next(r for r in receipt96['sources'] if r['kind'] == 'release_page'
            and r['sha256'] == record['page_sha256'])
        parser = Links(); parser.feed(original(page['file']).read_text(encoding='utf-8'))
        for link in parser.items:
            url = urljoin(page['url'], link['href'])
            if url.lower().endswith('.pdf') and any(s in (link['text']+' '+url).lower()
                    for s in ['summary', 'overview', 'wpsrall', 'full report', 'complete report']):
                linked_sources.append({'parent_url': page['url'], 'parent_sha256': page['sha256'],
                    'anchor': link['text'], 'url': url, 'not_yet_requested': True})
    assert len(explained) == 2 and len(remaining) == 11
    result = {'workbook_sha256': workbook['sha256'], 'logical_attachments': 3,
        'unique_current_workbooks': 1, 'nonempty_cells': 175, 'correction_rows': 18,
        'all_raw_and_cached_cells_equal': True, 'formula_cells': 0, 'cell_arithmetic': arithmetic,
        'original_six_us_stock_reports': original_checks, 'direct_propane_reconciliations': explained,
        'remaining_numeric_differences': remaining, 'official_note': cell['A25'],
        'workbook_as_of_text': cell['A3'],
        'metadata': {k: workbook[k] for k in ['workbook_created', 'workbook_modified']},
        'metadata_is_not_actual_publication_clock': True,
        'stock_overstatement_officially_stated': True, 'reclassification_not_established': True,
        'release_date_conflict_resolved': False, 'source96_gate_unchanged': True,
        'source96_nas_readback': reads, 'observed_supporting_pdf_links': linked_sources,
        'new_network_requests': 0, 'reconciler_sha256': file_hash(__file__)}
    write_json(OUT/'reconciliation.json', result)
    shutil.copyfile(__file__, OUT/Path(__file__).name)
    review = {'status': 'blocked_qualification', 'execution_status': 'complete_read_only_errata_inspection',
        'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None,
        'first_vintage_certified': False, 'deployment_qualified': False,
        'observed': '三条原页勘误链接均取得13540字节、当前SHA相同；唯一Appendix E工作表175个非空单元格、18条更正记录，覆盖2023-11-10至12-15的六周。三组分别为PADD 2库存、美国库存及美国产品供应，原单位保留。六份原周报的当期美国丙烷库存与勘误表Published列按原一位小数显示一致。',
        'explanation': '官方说明PADD 2丙烷／丙烯库存高估，并影响相关库存变化和产品供应计算。美国2023-12-15库存由93.730更正为88.394百万桶；84.7−88.394=−3.694、90.1−88.394=1.706，按原显示分别为−3.7和1.7，直接对齐2023-12-28／2024-12-18两份原表的丙烷变化。其余字段无明确修订存量，不能用定性说明代替数值核对；此前分类重分配假设未被证实。',
        'failure_boundary': '13处原算术差异中2处获得直接勘误对应，11处仍未数值解释；2026-06-24原页写6月14日的冲突未解释。当前三个附件同字节不证明历史版本相同或完整勘误史。表头截至2023-12-22与无时区修改元数据2023-12-26不构成实际公开时钟，不能回填首发。96号门仍失败，1222日／市场联合准入尚未执行，经济机制和159981全期映射仍未认证。',
        'memory_application': report96['result']['memory_application']+' Source97 retains the stock/date failure and does not establish independent economic novelty.',
        'next_action': '先核对本次从同三份原页实际读到的摘要／完整报告PDF链接，寻找剩余更正数值和报告发布日期的独立原文；按同账本有界来源计划登记，保留96／97失败及现有原件，不重抓已成功附件。具体来源依据明确后才能冻结新输入语义并完成全Base日度与真实市场验证；仍不设计A209。',
        'reopen_condition': '仅有具体字段、统计周和更正／发布日期身份的新增官方证据，才支持重新冻结输入合同；不以放宽容差、推定笔误或回填当前修订代替。',
        'logical_requests': receipt['calls'], 'raw_received_bytes': receipt['received_bytes'],
        'unique_workbooks': 1, 'nonempty_cells': 175, 'correction_rows': 18,
        'directly_reconciled_differences': 2, 'remaining_numeric_differences': 11,
        'release_date_conflict_resolved': False, 'source96_failure_preserved': True,
        'all_old_scientific_gates_and_future_confirmations_preserved': True}
    write_json(OUT/'review.json', review)
    print(json.dumps({'reconciled': len(explained), 'unresolved': len(remaining),
        'original_reports_verified': len(original_checks), 'observed_supporting_links': linked_sources,
        'source_ready_for_development': False}, ensure_ascii=False))


if __name__ == '__main__': main()
