"""Apply original ingestion normalization to completed, frozen source captures."""
from pathlib import Path
import argparse
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT / 'artifacts/trend-history-capital-v1/input-preparation-final'
ENDPOINTS = dict(cyq='cyq_perf', pledge='pledge_detail', managers='stk_managers', rewards='stk_rewards')


def main(out, captures):
    require(not out.exists(), 'constituent source overlay already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started, records = time.perf_counter(), {}
    from scripts.research.trend_following import trend_iter35_cyq_perf_backfill as cyq_ingest
    from scripts.research.trend_following import trend_iter34_pledge_detail_backfill as pledge_ingest
    from scripts.research.small_cap.data import small_cap_opt06_8000_source_backfill_contracts as org_ingest
    state = MySQLResearchLedger('trend_following', workspace=ROOT).status()['state']
    snapshot_ref = ref(PREP / 'constituent-source-snapshot-v1/snapshot.json')
    scopes_ref = ref(PREP / 'constituent-scopes-v1/preparation.json')
    snapshot, scopes = [read_json(verify_ref(r, ROOT)) for r in [snapshot_ref, scopes_ref]]
    inputs = snapshot['records'] + scopes['supplement_records']
    source_refs, loaded, leaves = [], [], []
    for folder in captures:
        require(state['trials'][folder.parent.name]['status'] == 'completed', 'constituent overlay requires completed captures')
        receipts_ref, leaf_ref, summary_ref = [ref(folder / n) for n in ['receipts.json', 'leaf-coverage.json', 'summary.json']]
        receipts, coverage = read_json(verify_ref(receipts_ref, ROOT)), read_json(verify_ref(leaf_ref, ROOT))
        read_json(verify_ref(summary_ref, ROOT))
        source_refs += [receipts_ref, leaf_ref, summary_ref]
        leaves.extend(dict(capture_trial=folder.parent.name, **r) for r in coverage)
        numbers = set()
        for leaf in coverage:
            if leaf['endpoint'] not in ENDPOINTS.values() or leaf['coverage'] not in {'complete_pagination', 'complete_uncapped_query'}:
                continue
            numbers.update(leaf.get('completed_page_numbers', [leaf['number']]))
        loaded.extend(dict(capture_trial=folder.parent.name, **r) for r in receipts if r['number'] in numbers)
    require(loaded, 'no completed constituent source queries')
    for label, endpoint in ENDPOINTS.items():
        begin = time.perf_counter()
        folder = out / label
        folder.mkdir()
        try:
            original_refs = [r['source_ref'] for r in inputs if r['label'] == label]
            old = pd.concat([pd.read_parquet(verify_ref(r, ROOT)) for r in original_refs], ignore_index=True)
            captured = [r for r in loaded if r['endpoint'] == endpoint]
            require(captured, 'endpoint has no completed query: ' + endpoint)
            raw = pd.concat([pd.read_parquet(verify_ref(r['data_ref'], ROOT)) for r in captured], ignore_index=True)
            columns = list(old.columns)
            if label == 'cyq':
                # Detect conflicting consumed values before the original ingestor's
                # keep-last behavior; no arbitrary captured version is selected.
                checked = raw[[c for c in columns if c != 'source_kind']].copy()
                for column in [c for c in checked if c not in ['ts_code', 'trade_date']]:
                    checked[column] = pd.to_numeric(checked[column], errors='coerce')
                checked = checked.drop_duplicates()
                conflicts = checked[checked.duplicated(['ts_code', 'trade_date'], keep=False)]
                conflicts.to_parquet(folder / 'captured-key-conflicts.parquet', index=False)
                require(conflicts.empty, 'captured CYQ consumed fields conflict at an original ingestion key')
                new = cyq_ingest.canonicalize(raw)
                new['source_kind'] = 'tushare_provider'
                repair_audit_path = Path('D:/bt_shared_data/research_artifacts/trend_following/20260813_trend_iter35_constituent_cost_distribution_migration_supply_elasticity_support_preserving_replacement/source_backfill/source_health_repair_audit.json')
                repair_audit = read_json(repair_audit_path)
                require(repair_audit['passed'] and repair_audit['candidate_returns_started'] is False
                    and repair_audit['winner_rate_policy'] == 'clip provider upper-rounding values in (100,101] to 100', 'original bounded CYQ repair evidence differs')
                shutil.copyfile(repair_audit_path, folder / 'original-source-health-repair-audit.json')
                require(new.winner_rate.ge(0).all() and new.winner_rate.le(101).all(), 'CYQ rate leaves the original bounded repair policy')
                repaired = new.loc[new.winner_rate.gt(100)].copy()
                repaired['original_winner_rate'] = repaired.winner_rate
                repaired['repaired_winner_rate'] = 100.
                repaired.to_parquet(folder / 'winner-rate-repair-log.parquet', index=False)
                new.loc[new.winner_rate.gt(100), 'winner_rate'] = 100.
                health = new[list(cyq_ingest.NUMERIC_FIELDS)].apply(pd.to_numeric, errors='coerce')
                costs = ['cost_5pct', 'cost_15pct', 'cost_50pct', 'cost_85pct', 'cost_95pct']
                valid = health.notna().all(axis=1) & health[costs].gt(0).all(axis=1) & health.winner_rate.between(0, 100)
                for a, b in zip(costs[:-1], costs[1:]):
                    valid &= health[a].le(health[b])
                new.loc[~valid].to_parquet(folder / 'invalid-captured-consumed-values.parquet', index=False)
                require(valid.all(), 'new CYQ observations fail original consumed-value health bounds')
                new = new[columns]
                for frame in [old, new]:
                    frame.ts_code = frame.ts_code.astype(str)
                    frame.trade_date = frame.trade_date.astype(str)
                keys = ['ts_code', 'trade_date']
                require(not old.duplicated(keys).any(), 'original CYQ snapshot overlaps')
                replaced = pd.MultiIndex.from_frame(old[keys]).isin(pd.MultiIndex.from_frame(new[keys]))
                overlap = old.loc[replaced].merge(new, on=keys, suffixes=('_old', '_captured'), validate='one_to_one')
                overlap.to_parquet(folder / 'actual-replaced-source-rows.parquet', index=False)
                merged = pd.concat([old.loc[~replaced], new], ignore_index=True)
                merge_policy = 'Original canonical ts_code/trade_date upsert; captured provider rows supersede prior source kinds at the exact key. Every replaced consumed row is preserved for subsequent prefix reconciliation.'
                extra = dict(replaced_old_rows=int(replaced.sum()), canonical_captured_rows=len(new), winner_rate_repaired_rows=len(repaired),
                    original_health_repair_ref=ref(folder / 'original-source-health-repair-audit.json'), repair_log_ref=ref(folder / 'winner-rate-repair-log.parquet'),
                    repair_boundary='Apply the already documented original (100,101] rounding repair exactly; negative rates, rates above101 and any other health failure remain blocked. Full raw values and the first blocked projection are retained.')
            elif label == 'pledge':
                new = pledge_ingest.canonicalize(raw, requested_code='')[columns]
                merged = pd.concat([old, new], ignore_index=True).drop_duplicates('source_row_hash', keep='first')
                merge_policy = 'Original full-row source hash and append/upsert semantics; earlier contracts not returned by a current full query remain retained, matching the original ingestor.'
                extra = dict(canonical_captured_rows=len(new))
            else:
                spec = org_ingest.SPECS[endpoint]
                normalized_old = org_ingest.normalize_frame(old, spec)
                new = org_ingest.normalize_frame(raw, spec)
                # The original table has an auto-increment primary id and a
                # unique full-row hash. Existing rows keep insertion precedence.
                merged = pd.concat([normalized_old, new], ignore_index=True).drop_duplicates('source_row_hash', keep='first')[columns]
                merge_policy = 'Original field normalization/full-row hash upsert; retain existing insertion order and append actual new rows. No deletion or latest-announcement heuristic beyond the original feature function.'
                extra = dict(canonical_captured_rows=len(new), normalized_original_rows=len(normalized_old))
            merged.to_parquet(folder / 'merged-sources.parquet', index=False)
            unresolved = [r for r in leaves if r['endpoint'] == endpoint and r['coverage'] not in {'complete_pagination', 'complete_uncapped_query'}]
            resolution = []
            for leaf in unresolved:
                matches = [r for r in leaves if r['endpoint'] == endpoint and r.get('prior_query_id') == leaf['query_id']
                    and r.get('prior_trial_id') == leaf['capture_trial'] and r['coverage'] in {'complete_pagination', 'complete_uncapped_query'}]
                resolution.append(dict(original_failure=leaf, completed_retry_matches=matches))
            records[label] = dict(status='original_ingestion_projection_prepared_not_formula_admission', original_rows=len(old),
                captured_raw_rows=len(raw), merged_rows=len(merged), original_refs=original_refs,
                captured_refs=[r['data_ref'] for r in captured], output_ref=ref(folder / 'merged-sources.parquet'),
                merge_policy=merge_policy, failure_and_retry_evidence=resolution, seconds=time.perf_counter() - begin, **extra)
            print(dict(label=label, status=records[label]['status'], old_rows=len(old), captured_rows=len(raw), merged_rows=len(merged)), flush=True)
        except BaseException as exc:
            records[label] = dict(status='blocked_preparation', type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - begin)
            print(dict(label=label, **records[label]), flush=True)
        write_json(folder / 'preparation.json', records[label])
        write_json(out / 'preparation.json', dict(status='constituent_capture_projections_prepared_not_admitted', records=records,
            source_refs=[snapshot_ref, scopes_ref, *source_refs],
            code_refs=[ref(out / Path(__file__).name), ref(cyq_ingest.__file__), ref(pledge_ingest.__file__), ref(org_ingest.__file__)],
            mysql_queries=0, provider_calls=0, candidate_returns_computed=0, seconds=time.perf_counter() - started,
            boundary='Original pure ingestion functions only; no database writes. Complete-query receipts, retries, conflicts, actual source replacements and original row retention are preserved. Formula overlap, recent monthly mappings, exact universe coverage and publication clocks remain separate admission checks.'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--capture', action='append', required=True)
    args = parser.parse_args()
    main(Path(args.out), [Path(p) for p in args.capture])
