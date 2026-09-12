"""Reproduce all77 approved I37-I41 target hashes from their frozen PIT cache."""
from pathlib import Path
import argparse
import json
import shutil
import sys
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref, read_reference
from trend_history_extended_event_targets import target_frame


def main(out):
    root = Path(__file__).resolve().parents[1] / 'artifacts/trend-history-capital-v1'
    sys.path.insert(0, str(root / 'input-preparation/extended-inputs-v2/native_runtime'))
    from scripts.research.trend_following import trend_iter37_41_accounting_campaign as native
    out = Path(out)
    assert not out.exists()
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    plan_root = native.PLAN
    copies = {}
    for name in ['accepted_research_items.json', 'planning_provenance.json', 'candidate_source_admission.json']:
        source = plan_root / name
        destination = out / name
        shutil.copyfile(source, destination)
        assert file_ref(source)['sha256'] == file_ref(destination)['sha256']
        copies[name] = file_ref(destination)
    provenance = read_reference(copies['planning_provenance.json'])
    assert copies['candidate_source_admission.json']['sha256'] == provenance['candidate_admission_sha256']
    cache = out / 'frozen-cache'
    cache.mkdir()
    cache_refs = []
    consumed = {'parent_targets.pkl', 'source_mapping.pkl', *[s + '_pit.pkl' for s in
                ['debt', 'interest', 'quality', 'balance', 'income', 'cashflow', 'claimants']]}
    for source, expected in provenance['cache_hashes'].items():
        source = Path(source)
        if source.name not in consumed:
            continue
        reference = file_ref(source)
        assert reference['sha256'] == expected, ('original PIT source changed', source)
        destination = cache / source.name
        shutil.copyfile(source, destination)
        assert file_ref(destination)['sha256'] == expected
        cache_refs.append(dict(source_ref=reference, copied_ref=file_ref(destination)))
    assert len(cache_refs) == len(consumed)
    native.CACHE = cache
    extension_ref = file_ref(root / 'input-preparation/extended-inputs-v2/extension.json')
    extension = read_reference(extension_ref)
    input_ref = extension['old_input_ref']
    assert file_ref(input_ref['path']) == input_ref
    inputs = pd.read_pickle(input_ref['path'])
    fingerprint_source = native.ROOT / 'input_fingerprint.json'
    shutil.copyfile(fingerprint_source, out / 'original-input-fingerprint.json')
    fingerprint_ref = file_ref(out / 'original-input-fingerprint.json')
    fingerprint = read_reference(fingerprint_ref)
    for key in ['price_panel_hash', 'calendar_hash', 'base_score_hash', 'component_state_hashes']:
        assert inputs['input_fingerprint'][key] == fingerprint[key], ('original accounting input differs', key)
    gate = read_reference(read_reference(file_ref(root / 'corrected-admission37-latest.json'))['admission_ref'])
    originals = {r['definition_id']: r for r in read_reference(gate['policy_manifest_ref'])['records']}
    items = read_reference(copies['accepted_research_items.json'])
    assert len(items) == 77 and all(item['item_id'] in originals for item in items)
    source = native.SourceFeatures()
    records = []
    try:
        for item in items:
            pack = source.build(item, inputs)
            name = item['item_id']
            folder = out / 'definitions' / name
            folder.mkdir(parents=True)
            weights = pack['targets'][name]
            original = target_frame(originals[name]['targets_ref'])
            difference = np.abs(weights.reindex(index=original.index, columns=original.columns).to_numpy() - original.to_numpy())
            assert np.isfinite(difference).all() and float(difference.max()) <= 1e-10
            targets = {}
            for key, frame in pack['targets'].items():
                path = folder / (key + '.parquet')
                frame.rename_axis('formation_date').reset_index().to_parquet(path, index=False)
                targets[key] = file_ref(path)
            pack['score'].rename_axis('formation_date').reset_index().to_parquet(folder / 'score.parquet', index=False)
            pack['quarter'].rename_axis('formation_date').reset_index().to_parquet(folder / 'quarter.parquet', index=False)
            record = dict(definition_id=name, targets_ref=targets[name], all_targets=targets,
                original_targets_ref=originals[name]['targets_ref'], original_hash=item['target_hash'],
                reconstructed_hash=pack['approved_target_hash'],
                maximum_archived_target_difference=float(difference.max()), original_formations=len(weights),
                source_schema='original announcement-visible PIT cache and original SourceFeatures.build',
                candidate_returns_computed=0)
            records.append(record)
            (out / 'progress.json').write_text(json.dumps(dict(completed=len(records), total=77, last=name,
                seconds=time.perf_counter() - started)) + '\n', encoding='utf-8')
            print(json.dumps(dict(definition=name, hash_match=record['original_hash'] == record['reconstructed_hash'],
                                 archived_max_difference=record['maximum_archived_target_difference'])), flush=True)
        body = dict(status='original_formula_prefix_verified_not_extended_or_admitted', records=records,
            original_cache_refs=cache_refs, plan_refs=copies, input_ref=input_ref, fingerprint_ref=fingerprint_ref,
            code_refs=[file_ref(out / Path(__file__).name), file_ref(native.__file__),
                file_ref(Path(native.__file__).parent / 'planning/trend_review_candidate_admission.py')],
            seconds=time.perf_counter() - started, provider_calls=0, mysql_queries=0, candidate_returns_computed=0,
            boundary='Every original approval hash and selected archived target is checked before extending financial inputs. All original current-vintage and control failures remain. No original account or candidate return is executed.')
        (out / 'prefix.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(dict(verified_definitions=len(records), controls_per_definition=5, seconds=body['seconds'])), flush=True)
    except BaseException as exc:
        (out / 'failure.json').write_text(json.dumps(dict(type=type(exc).__name__, reason=str(exc),
            completed_definitions=len(records)), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    main(args.out)
