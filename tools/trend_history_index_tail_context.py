"""Rebuild original constituent/event mapping after exact monthly query coverage."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import shutil
import time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'


def main(out):
    require(not out.exists(), 'monthly index context already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    try:
        from scripts.research.trend_following import trend_iter06_constituent_expectation_leverage_replacement as context_native
        from scripts.research.trend_following import trend_iter22_index_reconstitution_features as event_native
        pointer_ref = ref(OUT / 'index-financial-sources-latest.json')
        pointer = read_json(verify_ref(pointer_ref, ROOT))
        source_root = Path(pointer['root'])
        state = MySQLResearchLedger('trend_following', workspace=ROOT).status()['state']
        require(state['trials'][source_root.parent.name]['status'] == 'completed', 'index capture is incomplete')
        receipts_ref, coverage_ref = ref(source_root / 'receipts.json'), ref(source_root / 'leaf-coverage.json')
        receipts, leaves = read_json(verify_ref(receipts_ref, ROOT)), read_json(verify_ref(coverage_ref, ROOT))
        original_ref = ref(PREP / 'extended-margin-targets-v2/query-001.parquet')
        original = pd.read_parquet(verify_ref(original_ref, ROOT))
        indices = sorted(original.index_code.unique())
        frames, used, query_coverage = [], [], []
        for index in indices:
            for start, end in [('20260801', '20260831'), ('20260901', '20260908')]:
                selected = [r for r in leaves if r['endpoint'] == 'index_weight' and r['params'].get('index_code') == index
                    and r['params'].get('start_date') == start and r['params'].get('end_date') == end and r['coverage'] == 'complete_pagination']
                require(len(selected) == 1, 'monthly index query not completely captured', index_code=index, start=start, end=end)
                leaf = selected[0]
                pages = [r for r in receipts if r['number'] in leaf['completed_page_numbers']]
                require(len(pages) == len(leaf['completed_page_numbers']), 'monthly index page inventory differs')
                frames.extend(pd.read_parquet(verify_ref(r['data_ref'], ROOT)) for r in pages)
                used.extend(r['data_ref'] for r in pages)
                query_coverage.append(dict(index_code=index, start=start, end=end, leaf=leaf))
        tail = pd.concat(frames, ignore_index=True)
        for frame in [original, tail]:
            frame.trade_date = event_native._parse_dates(frame.trade_date)
            frame.weight = pd.to_numeric(frame.weight, errors='raise')
        require(tail.trade_date.between('2026-08-01', '2026-09-08').all(), 'captured index tail overlaps frozen history')
        tail = tail.drop_duplicates()
        require(not tail.duplicated(['index_code', 'con_code', 'trade_date']).any(), 'captured monthly index weights conflict')
        weights = pd.concat([original, tail], ignore_index=True)
        require(not weights.duplicated(['index_code', 'con_code', 'trade_date']).any(), 'merged monthly index keys overlap')
        weights.to_parquet(out / 'index-weights.parquet', index=False)
        input_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
        inputs = pd.read_pickle(verify_ref(read_json(verify_ref(input_ref, ROOT))['new_input_ref'], ROOT))
        pool_ref = ref(PREP / 'extended-margin-targets-v2/linked_pool_run.json')
        pool = read_json(verify_ref(pool_ref, ROOT))
        queries_ref = ref(PREP / 'extended-margin-targets-v2/query-receipts.json')
        queries = read_json(verify_ref(queries_ref, ROOT))
        count = []
        def read_pool(run_id, name):
            require(run_id == context_native.iter04.ARCHIVAL_BASE_ROUND_ID and name == 'linked_pool_run.json', 'original pool request changed')
            return pool
        def query(sql, params=()):
            matched = [r for r in queries if ' '.join(r['sql'].split()) == ' '.join(sql.split()) and r['params'] == list(params)]
            require(len(matched) == 1 and matched[0]['result_ref'] == original_ref, 'original index query contract changed')
            count.append(1)
            frame = weights.copy()
            frame.trade_date = frame.trade_date.dt.strftime('%Y%m%d')
            return frame
        context_native.ResearchArtifactRepository = lambda: None
        context_native.ResearchArtifactReader = lambda unused: SimpleNamespace(read_json=read_pool)
        context_native.iter04.query_frame = query
        context_native.OFFICIAL_END = '2026-09-08'
        context, coverage = context_native.load_constituent_context(inputs)
        require(len(count) == 1, 'original index loader consumption changed')
        pd.to_pickle(context, out / 'context.pkl')
        coverage.to_parquet(out / 'mapping-coverage.parquet', index=False)
        changes, snapshot_audit = event_native.build_snapshot_change_panel(weights)
        added = changes.loc[changes.event_date.gt('2026-07-31')].copy()
        added.to_parquet(out / 'new-month-snapshot-changes.parquet', index=False)
        snapshot_audit.to_parquet(out / 'snapshot-audit.parquet', index=False)
        prior_context_ref = ref(PREP / 'constituent-context-v1/context.json')
        prior_context = pd.read_pickle(verify_ref(read_json(verify_ref(prior_context_ref, ROOT))['context_ref'], ROOT))
        recent_codes = sorted(set(context['constituents']) - set(prior_context['constituents']))
        stock_ref = ref(PREP / 'index-reconstitution-stock-snapshot-v1/snapshot.json')
        stock = read_json(verify_ref(stock_ref, ROOT))
        missing_stock = sorted(set(added.con_code.astype(str)) - set(stock['codes']))
        write_json(out / 'preparation.json', dict(status='monthly_index_queries_and_original_mapping_prepared_not_formula_admission',
            input_ref=input_ref, weight_ref=ref(out / 'index-weights.parquet'), context_ref=ref(out / 'context.pkl'), mapping_coverage_ref=ref(out / 'mapping-coverage.parquet'),
            changes_ref=ref(out / 'new-month-snapshot-changes.parquet'), monthly_query_coverage=query_coverage, original_rows=len(original), captured_rows=len(tail),
            new_events=int(added.event_id.nunique()), new_event_constituents=sorted(added.con_code.astype(str).unique()),
            missing_index_stock_snapshot_codes=missing_stock, new_constituents=recent_codes,
            source_refs=[pointer_ref, receipts_ref, coverage_ref, original_ref, input_ref, pool_ref, queries_ref, prior_context_ref, stock_ref, *used],
            code_refs=[ref(out / Path(__file__).name), ref(context_native.__file__), ref(event_native.__file__)],
            mysql_queries=0, provider_calls=0, candidate_returns_computed=0, seconds=time.perf_counter() - started,
            boundary='All30 exact monthly queries must complete, including empty continuations. Original weights remain unchanged; new observations feed unmodified original mapping/event rules. Query completion alone does not establish source publication timing. Explicit new constituent lists still require each consuming source and formula admission.'))
        print(dict(new_events=int(added.event_id.nunique()), new_constituents=len(recent_codes), missing_stock_codes=len(missing_stock), captured_rows=len(tail)), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - started,
            mysql_queries=0, provider_calls=0, candidate_returns_computed=0))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
