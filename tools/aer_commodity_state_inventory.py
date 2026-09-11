"""Audit raw public CCW/roll records without constructing a trading signal."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import hashlib
import json
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-commodity-public-state-v1'


def day(text):
    m = re.search(r'(20\d\d)[/-](\d{1,2})[/-](\d{1,2})', text)
    if m:
        return date(*map(int, m.groups())).isoformat()
    raise ValueError('unrecognized date: '+text)


def main():
    docs = json.loads((OUT/'document-text.json').read_text(encoding='utf-8'))
    sources = json.loads((OUT/'capture-receipt.json').read_text(encoding='utf-8'))['sources']
    lookup = {x['file']: x for x in sources}
    manifest = json.loads((ROOT/'artifacts/aer-history-v7/20260906_adaptive_etf_rotation_iter193_three_studies_20260907_v1-evidence_resumed_source_archive_manifest.json').read_text(encoding='utf-8'))['body']
    basic_ref = next(x for x in manifest['files'] if x['relative'] == 'futures_basic.json')
    basic_path = Path(basic_ref['path'])
    assert hashlib.sha256(basic_path.read_bytes()).hexdigest() == basic_ref['sha256']
    (OUT/'reused').mkdir(exist_ok=True)
    shutil.copy2(basic_path,OUT/'reused/futures_basic.json')
    basics = json.loads(basic_path.read_text(encoding='utf-8'))['rows']
    unresolved_symbols = []
    def canonical(raw, start):
        # Use the frozen actual provider symbol-to-code map, not a guessed decade.
        date_key = start.replace('-','')
        matches = {r['ts_code'] for r in basics if raw in [r['symbol'],r['ts_code'].split('.')[0]]
                   and r['list_date'] <= date_key <= r['delist_date']}
        if len(matches) != 1:
            unresolved_symbols.append({'raw':raw,'event_start':start,'matches':sorted(matches),
                                       'event_in_research_window':start>='2021-07-01'})
            return None
        return next(iter(matches))
    weights = []; rolls = []; unparsed = []; supplements = []
    for d in docs:
        source = {'file': d.get('source_file',d['file']), 'sha256': d['sha256'], 'url': d['url']}
        if d.get('embedded_article_id'):
            source['embedded_article_id'] = d['embedded_article_id']
        if '_weight_' in d['file']:
            for table_index, table in enumerate(d['tables']):
                if not table or '指数代码' not in ''.join(table[0]) or not any('ESZCE_ECIA' in row for row in table):
                    continue
                for row_index, row in enumerate(table[1:], 1):
                    if len(row) == 6 and row[2] == 'ESZCE_ECIA':
                        weights.append({'parameter_date': day(row[0]), 'root': row[4], 'ccw': float(row[5]),
                            'unit': 'million_tonnes', 'raw': row, 'table_index': table_index, 'row_index': row_index,
                            'listed_publication_date': lookup[d['file']]['provenance']['listed_date'], 'source': source})
                    else:
                        unparsed.append({'source': source, 'row': row, 'kind': 'ccw'})
        else:
            if not d['tables']:
                supplements.append({'source': source, 'text': d['text']})
            for ti, table in enumerate(d['tables']):
                for ri, row in enumerate(table):
                    if not row or any('新主力' in c or '品种名称' in c for c in row):
                        continue
                    if len(row) == 4 and re.fullmatch(r'[A-Za-z]{1,2}\d{3,4}', row[1]):
                        root = re.match(r'[A-Za-z]+', row[1]).group().upper()
                        if root in ['MA', 'TA', 'FG', 'ZC']:
                            rolls.append({'root': root, 'new': row[1].upper(), 'old': row[2].upper(),
                                'start_date': day(row[3]), 'raw': row, 'table_index': ti, 'row_index': ri,
                                'listed_publication_date': lookup[d['file']]['provenance']['listed_date'], 'source': source})
                    elif any(re.search(r'[A-Z]{1,2}\d{3,4}', c) for c in row):
                        unparsed.append({'source': source, 'row': row, 'kind': 'roll'})
    weights.sort(key=lambda r:(r['parameter_date'],r['root']))
    rolls.sort(key=lambda r:(r['start_date'],r['root'],r['new']))
    for r in rolls:
        r['canonical_new'] = canonical(r['new'],r['start_date'])
        r['canonical_old'] = canonical(r['old'],r['start_date'])
    seen = {}; chain_gaps = []; duplicate_rolls = []
    for r in rolls:
        key = (r['root'],r['start_date'],r['canonical_old'],r['canonical_new'])
        if key in seen:
            duplicate_rolls.append({'first':seen[key], 'repeated':r})
            # Preserve all copies, but use the earliest observed publication for
            # the canonical event's timing. Later copies do not erase early ones.
            if r['listed_publication_date'] < seen[key]['listed_publication_date']:
                seen[key] = r
            continue
        seen[key] = r
    by_root = defaultdict(list)
    for r in seen.values():
        by_root[r['root']].append(r)
    for root, events in by_root.items():
        for a,b in zip(events,events[1:]):
            if a['canonical_new'] is not None and b['canonical_old'] is not None and a['canonical_new'] != b['canonical_old']:
                chain_gaps.append({'root':root, 'previous':a, 'next':b,
                                   'affects_active_ecia': root != 'ZC' or b['start_date'] < '2021-12-15'})
    quarters = sorted({r['parameter_date'][:7] for r in weights})
    expected = [f'{year}-{month:02}' for year in range(2021,2027) for month in [3,6,9,12] if f'{year}-{month:02}' <= '2026-06']
    summary = {'source_ready_for_strategy': False, 'candidate_returns': None,
        'quarterly_ccw_records':len(weights), 'quarterly_panels':len(quarters), 'quarterly_months':quarters,
        'missing_quarterly_panels':sorted(set(expected)-set(quarters)),
        'roots':sorted({r['root'] for r in weights}),
        'roll_records':len(rolls), 'roll_counts':dict(Counter(r['root'] for r in rolls)),
        'canonical_roll_events':len(seen),
        'duplicate_rolls':duplicate_rolls, 'chain_gaps':chain_gaps,
        'same_old_and_new':[r for r in seen.values() if r['canonical_old'] is not None and r['canonical_old']==r['canonical_new']],
        'unresolved_symbol_mappings':unresolved_symbols,
        'late_document_copies':[r for r in rolls if r['listed_publication_date'] > r['start_date']],
        'publication_after_roll_start':[r for r in seen.values() if r['listed_publication_date'] > r['start_date']],
        'symbol_mapping_source': basic_ref,
        'failed_requests':[r for r in sources if r['status'] != 'received'],
        'unparsed_rows':unparsed, 'supplements':supplements,
        'boundary':'Raw CCW and announcedroll records only. Continuous chain does not prove all announcements captured, originalvintage, precise intraday applicability, exactdailyCRW or price/expiry completeness.'}
    for name, value in [('ccw-records.json',weights),('roll-records.json',rolls),('canonical-roll-events.json',list(seen.values())),('state-inventory.json',summary)]:
        (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ['chain_gaps','failed_requests','supplements','publication_after_roll_start','duplicate_rolls','same_old_and_new','late_document_copies']},ensure_ascii=True))
    print(json.dumps({'gaps':[{k:r[k] for k in ['root','affects_active_ecia']}|{'before':r['previous']['new'],'after':r['next']['old'],'date':r['next']['start_date']} for r in chain_gaps],
        'late_count':len(summary['publication_after_roll_start']), 'duplicate_count':len(duplicate_rolls),
        'failures':[r['file'] for r in summary['failed_requests']]},ensure_ascii=True))


if __name__ == '__main__':
    main()
