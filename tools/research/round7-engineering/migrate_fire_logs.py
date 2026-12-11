"""Preserve original clocks and map the mutable timing-link projection once."""
import json
import shutil
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json


def main():
    root = Path(__file__).resolve().parents[3]
    out = root / 'reports/research-efficiency-round7/receipts/fire-log-mapping.json'
    assert not out.exists(), 'Do not overwrite the migration receipt.'
    handoff = read_json(root / 'reports/round7-fire/receipts/clock-handoff.json')
    store = CentralStore()
    projection = Path(handoff['timing_path']).parent / 'timing-links.jsonl'
    assert projection.is_relative_to(root)
    original_clock = file_hash(handoff['timing_path'])
    original_projection = store.stage_object(projection) if projection.exists() else None
    if original_projection:
        store.register_objects([original_projection])
    mapping = {r['original_path']: r['main_path'] for r in handoff['logs']}
    rows = []
    if projection.exists():
        rows.extend(json.loads(line) for line in projection.read_text(encoding='utf-8').splitlines() if line.strip())
    copied = []
    original_links = []
    for item in handoff['logs']:
        source = store.resolve(item['sha256'])
        assert file_hash(source) == item['sha256']
        if Path(item['original_path']).name == 'timing-links.jsonl':
            rows.extend(json.loads(line) for line in source.read_text(encoding='utf-8').splitlines() if line.strip())
            original_links.append(item)
            continue
        destination = Path(item['main_path'])
        if item['mapping_needed']:
            assert destination.resolve().is_relative_to(root)
            if not destination.exists():
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
            copied.append(item)
        assert file_hash(destination) == item['sha256']
    mapped = {}
    for row in rows:
        row = dict(row)
        row['path'] = mapping.get(row['path'], row['path'])
        key = (row['run_id'], str(Path(row['path']).resolve()))
        mapped[key] = row
    projection.parent.mkdir(parents=True, exist_ok=True)
    projection.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n'
                                  for _, r in sorted(mapped.items())), encoding='utf-8')
    projected = store.stage_object(projection); store.register_objects([projected])
    assert file_hash(handoff['timing_path']) == original_clock
    write_json(out, {'run_id': handoff['run_id'], 'original_main_projection': original_projection,
        'original_worker_links': original_links, 'mapped_worker_logs': copied,
        'projection': projected, 'unique_links': len(mapped), 'clock_sha256': original_clock,
        'clock_unchanged': True, 'missing_logs_retained': handoff['missing_logs'],
        'rule': 'Preserve original CAS bytes; main projection has one current path per worker, without old/new duplicates.'})
    receipt = store.stage_object(out); store.register_objects([receipt])
    assert file_hash(store.resolve(receipt['sha256'])) == receipt['sha256']
    print({'unique_links': len(mapped), 'mapped_logs': len(copied), 'receipt_sha256': receipt['sha256']})


if __name__ == '__main__':
    main()
