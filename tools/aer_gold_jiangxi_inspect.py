"""Verify source71 byte identity before explicit reuse of source70 decoding."""
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-jiangxi-route-v1'
OLD = ROOT / 'artifacts/aer-gold-publication-source-v1'


def inspect():
    assert not (OUT / 'artifact_bundle.json').exists()
    store = CentralStore()
    bundle_hash = file_hash(OLD / 'artifact_bundle.json')
    manifest = read_json(store.resolve(bundle_hash))
    receipt = read_json(OUT / 'capture-receipt.json')
    assert receipt['calls'] == 2 and all(s['status'] == 'received' for s in receipt['sources'])
    reuse = OUT / 'reused-source70'
    assert not reuse.exists()
    reuse.mkdir()
    audits = []
    for name in ['capture-receipt.json', 'regional-pages.json', 'pdf-decoded.json',
                 'xls-decoded.json', 'visual-review.json', 'rendered/005.png']:
        entry = manifest['files'][name]
        archived = store.resolve(entry['sha256'])
        assert file_hash(OLD / name) == entry['sha256']
        assert archived.read_bytes() == (OLD / name).read_bytes()
        target = reuse / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(archived, target)
        audits.append({'source70_path': name, 'sha256': entry['sha256'],
                      'nas_bytes_equal_local': True, 'copied_to_run': target.relative_to(OUT).as_posix()})
    page = next(p for p in read_json(reuse / 'regional-pages.json') if '/jiangxi/' in p['source']['url'])
    page_source = page['source']
    original_page = store.resolve(page_source['sha256'])
    assert original_page.read_bytes() == (OLD / page_source['file']).read_bytes()
    shutil.copyfile(original_page, reuse / 'jiangxi-parent.html')
    assert page['publication_date'] == '2021-06-16'
    old_sources = read_json(reuse / 'capture-receipt.json')['sources']
    observations = []
    identity_checks = []
    for source in receipt['sources']:
        path = OUT / source['file']
        assert file_hash(path) == source['sha256'] and source['parent_sha256'] == page_source['sha256']
        old_route, new_route = urlsplit(source['original_href']), urlsplit(source['url'])
        assert old_route.hostname == '100.1.63.56' and new_route.hostname == 'www.safe.gov.cn'
        assert (old_route.path, old_route.query, old_route.fragment) == (new_route.path, new_route.query, new_route.fragment)
        assert source['original_href'] in [a['attrs']['href'] for a in page['unfollowed_visible_links']]
        matches = [s for s in old_sources if s['sha256'] == source['sha256']]
        assert len(matches) == 2
        for previous in matches:
            entry = manifest['files'][previous['file']]
            assert entry['sha256'] == source['sha256']
            assert store.resolve(entry['sha256']).read_bytes() == path.read_bytes() == (OLD / previous['file']).read_bytes()
        decoded_name = 'pdf-decoded.json' if path.suffix == '.pdf' else 'xls-decoded.json'
        decoded = next(d for d in read_json(reuse / decoded_name) if d['source']['sha256'] == source['sha256'])
        rows = decoded['observations']
        assert [r['month'] for r in rows] == [f'2021-{m:02d}' for m in range(1, 6)]
        for row in rows:
            observations.append({**row, 'reused_source70_record': row,
                'source_file': source['file'], 'parent': source['parent'],
                'route_hypothesis_not_original_absolute_href': True,
                'historical_route_availability_certified': False})
        identity_checks.append({'source71_file': source['file'], 'source70_files': [s['file'] for s in matches],
            'sha256': source['sha256'], 'byte_identical_to_nas_and_local': True,
            'reused_decoder_projection': decoded_name, 'unique_months': len(rows),
            'pdf_visual_review_reused_only_if_identical': path.suffix == '.pdf'})
    by_month = {}
    for row in observations:
        by_month.setdefault(row['month'], []).append(row)
    comparisons = []
    for month, rows in by_month.items():
        assert len(rows) == 2
        for field in ['quantity_10000_oz', 'gold_100million_usd', 'gold_100million_sdr']:
            residual = Decimal(rows[0][field]) - Decimal(rows[1][field])
            assert abs(residual) <= Decimal('1e-8')
            comparisons.append({'month': month, 'field': field, 'residual': str(residual), 'equal': True})
    summary = {'calls': receipt['calls'], 'received_bytes': receipt['received_bytes'],
        'source70_bundle_sha256': bundle_hash, 'reuse_audits': audits, 'identity_checks': identity_checks,
        'parent_publication_date': page['publication_date'], 'unique_stock_months': sorted(by_month),
        'format_observations': len(observations), 'cross_format_field_checks': len(comparisons),
        'remaining_2021_columns_blank_not_zero': ['2021-%02d' % m for m in range(6, 13)],
        'current_route_reachable': True, 'historical_route_availability_certified': False,
        'retained_page_date_content_condition_only': True, 'immutable_first_vintage_certified': False,
        'full_Base_span_ready': False, 'http_metadata_used_as_historical_clock': False}
    write_json(OUT / 'gold-observations.json', observations)
    write_json(OUT / 'format-comparison.json', comparisons)
    write_json(OUT / 'source-inspection.json', summary)
    review = {'status': 'blocked_qualification', 'candidate_designed': False, 'candidate_returns': None,
        'observed': summary,
        'explanation': 'Both exact Jiangxi paths resolve on the official host and match source70 Jan-May 2021 attachments byte for byte. The June16 parent date is consistent with these five monthly stocks, but current host reachability does not prove that route or attachment was public then. Full historical monthly availability remains missing.',
        'memory_application': 'Preserve source70 Shanghai future-content counterexample, literal Jiangxi hrefs, old budget deductions and source68/69 value agreement. This explicit route hypothesis is source engineering, not a new economic mechanism.',
        'failure_boundary': 'Five unique stocks in two formats are not ten months or full Base coverage. Page date, filename, PDF metadata and HTTP Last-Modified do not certify first vintage. Gold stock changes are not identified net purchases.',
        'reopen_condition': 'Obtain bounded, provenance-preserving historical monthly publication evidence covering the actual Base interval, or identify another fully available input after central history recall.',
        'next_action': 'Archive source70/71 evidence and update handoff; evaluate the remaining monthly publication routes before any new plan or candidate design.'}
    write_json(OUT / 'review.json', review)
    shutil.copyfile(__file__, OUT / Path(__file__).name)
    print(json.dumps({k: summary[k] for k in ['calls', 'received_bytes', 'unique_stock_months',
        'cross_format_field_checks', 'current_route_reachable', 'full_Base_span_ready']}, ensure_ascii=False))


if __name__ == '__main__':
    inspect()
