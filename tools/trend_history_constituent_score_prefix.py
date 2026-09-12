"""Reproduce original I34-I36 scores from their recovered ETF feature panels."""
from pathlib import Path
import argparse
import importlib
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_constituent_prefix import MODULES
from trend_history_inventory import ref
from trend_history_extended_event_targets import target_frame

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT / 'artifacts/trend-history-capital-v1/input-preparation-final'
RAW = dict(I34='pledge_etf_feature_panel', I35='cyq_etf_raw_feature_panel', I36='organizational_etf_raw_feature_panel')


def main(out):
    require(not out.exists(), 'constituent score prefix already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started, results = time.perf_counter(), {}
    sources_ref = ref(PREP / 'constituent-original-sources-v1/sources.json')
    sources = read_json(verify_ref(sources_ref, ROOT))
    calendar_ref = sources['families']['I36']['records']['organizational_capital_source_audit']['copied_ref']
    calendar = pd.DatetimeIndex(read_json(verify_ref(calendar_ref, ROOT))['calendar'])
    for family in ['I34', 'I35', 'I36']:
        folder = out / family
        folder.mkdir()
        begin = time.perf_counter()
        try:
            native = importlib.import_module('scripts.research.trend_following.' + MODULES[family])
            old_folder = PREP / ('constituent-formula-prefix-v1' if family == 'I34' else 'constituent-formula-prefix-v2') / family
            parent_ref = ref(old_folder / 'original-parent.parquet')
            parent = target_frame(parent_ref)
            raw_ref = sources['families'][family]['records'][RAW[family]]['copied_ref']
            raw = pd.read_csv(verify_ref(raw_ref, ROOT), parse_dates=['formation_date'])
            if family == 'I35':
                source_ref = sources['families'][family]['records']['cyq_source_audit']['copied_ref']
                audit = read_json(verify_ref(source_ref, ROOT))
                require(str(calendar[0].date()) == audit['calendar_start'] and str(calendar[-1].date()) == audit['calendar_end'],
                        'original shared source calendar bounds differ')
            scores = native.build_candidate_score_panel(raw) if family == 'I34' else native.build_candidate_score_panel(raw, calendar, parent.index)
            scores.to_parquet(folder / 'rebuilt-candidate-scores.parquet', index=False)
            original_ref = ref(old_folder / 'original-candidate-scores.csv')
            original = pd.read_csv(verify_ref(original_ref, ROOT), parse_dates=['formation_date']).set_index(['formation_date', 'etf_code']).sort_index()
            rebuilt = scores.set_index(['formation_date', 'etf_code']).sort_index()
            require(rebuilt.index.equals(original.index), 'original candidate score grid differs')
            differences = {}
            for column in [c for c in original if family + '-' in c]:
                a, b = original[column].to_numpy(dtype=float), rebuilt[column].to_numpy(dtype=float)
                require(np.array_equal(np.isnan(a), np.isnan(b)), 'original score missing-value mask differs: ' + column)
                differences[column] = float(np.nanmax(np.abs(a - b), initial=0.))
            require(differences, 'no original score columns compared')
            maximum = max(differences.values())
            result = dict(status='passed' if maximum <= 1e-10 else 'original_feature_to_score_difference',
                differences=differences, maximum_difference=maximum, seconds=time.perf_counter() - begin,
                raw_feature_ref=raw_ref, original_score_ref=original_ref, parent_ref=parent_ref,
                rebuilt_ref=ref(folder / 'rebuilt-candidate-scores.parquet'), code_refs=[ref(native.__file__), ref(native._contract().__file__)])
        except BaseException as exc:
            result = dict(status='failed', type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - begin)
        results[family] = result
        write_json(folder / 'prefix.json', result)
        print(dict(family=family, status=result['status'], maximum_difference=result.get('maximum_difference')), flush=True)
        write_json(out / 'prefix.json', dict(status='original_feature_score_stages_checked_not_recent_admission', records=results,
            source_recovery_ref=sources_ref, calendar_ref=calendar_ref, code_ref=ref(out / Path(__file__).name),
            candidate_returns_computed=0, provider_calls=0, mysql_queries=0, seconds=time.perf_counter() - started,
            boundary='Actual recovered original ETF-level feature inputs and score functions. Missing upstream stock-level archives stay explicit; current raw-source reconstruction and recent source coverage are separate requirements. The shared original market calendar is recovered from I36 and checked against I35 original bounds.'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
