"""Freeze the actual I09-consumed source rows, without creating returns."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import time

import pandas as pd

from trend_early_definitions import file_ref, read_reference


def main():
    from common.mysql_manager import MySQLManager
    from scripts.research.trend_following import trend_iter03_cleanroom_base_candidate_replay as i03
    from scripts.research.trend_following import trend_iter09_constituent_event_absorption_state_transition as i09
    parser = argparse.ArgumentParser()
    parser.add_argument('--extension', required=True)
    parser.add_argument('--holder-inventory', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out)
    assert not out.exists()
    out.mkdir(parents=True)
    raw_root = out / 'raw-queries'
    raw_root.mkdir()
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    extension_ref = file_ref(args.extension)
    extension = read_reference(extension_ref)
    inputs = pd.read_pickle(extension['new_input_ref']['path'])
    assert file_ref(extension['new_input_ref']['path']) == extension['new_input_ref']
    official = i03.formation_dates(inputs['calendar'])
    i09.OFFICIAL_END = inputs['calendar'][-1].strftime('%Y-%m-%d')
    holder_ref = file_ref(args.holder_inventory)
    holder_metadata = read_reference(holder_ref)['local_sources']
    for key, name in [('holder_cache', 'HOLDER_CACHE'), ('holder_query_ledger', 'HOLDER_LEDGER')]:
        reference = holder_metadata[key]['frozen_ref']
        assert file_ref(reference['path']) == reference
        copied = out / Path(reference['path']).name
        shutil.copyfile(reference['path'], copied)
        assert file_ref(copied)['sha256'] == reference['sha256']
        setattr(i09.iter140_contracts, name, copied)
    manager = MySQLManager(initialize_schema=False)
    receipts = []
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')

            def frozen_select(unused_manager, sql, params=()):
                assert sql.lstrip().upper().startswith('SELECT')
                query_started = time.perf_counter()
                cursor.execute(sql, params)
                columns = [d[0] for d in cursor.description]
                frame = pd.DataFrame(list(cursor.fetchall()), columns=columns)
                number = len(receipts) + 1
                path = raw_root / (f'{number:03d}.parquet')
                frame.to_parquet(path, index=False)
                receipt = dict(number=number, sql=sql, params=list(params), rows=len(frame),
                    columns=columns, result_ref=file_ref(path), seconds=time.perf_counter() - query_started)
                receipts.append(receipt)
                (out / 'query-receipts.json').write_text(json.dumps(receipts, ensure_ascii=False, indent=2, default=str)+'\n', encoding='utf-8')
                print(json.dumps(dict(query=number, rows=len(frame), seconds=receipt['seconds'])), flush=True)
                return frame

            i09.mysql_frame = frozen_select
            calendar_rows = frozen_select(manager,
                "SELECT trade_date FROM instrument_daily WHERE ts_code='159901.SZ' AND data_type='etf' AND trade_date BETWEEN '20171213' AND %s ORDER BY trade_date",
                (i09.OFFICIAL_END.replace('-', ''),))
            calendar = pd.DatetimeIndex(pd.to_datetime(calendar_rows.trade_date.astype(str), errors='raise'))
            assert calendar.is_unique and calendar.is_monotonic_increasing
            formations = i09._formation_history(calendar, official)
            mapping, mapping_audit, index_by_etf, mapping_profile = i09._tracking_mapping(manager, inputs['symbols'], formations)
            codes = sorted(mapping.con_code.astype(str).unique())
            mapping.to_parquet(out / 'mapping.parquet', index=False)
            mapping_audit.to_parquet(out / 'mapping-audit.parquet', index=False)
            print(json.dumps(dict(phase='mapping', stocks=len(codes), formations=len(formations), profile=mapping_profile)), flush=True)
            panels = i09._load_market_panels(manager, codes, sorted(set(index_by_etf.values())), inputs['symbols'],
                                             formations, '20171213', i09.OFFICIAL_END.replace('-', ''))
            panel_refs = {}
            for name, frame in panels.items():
                path = out / ('market-' + name + '.parquet')
                frame.to_parquet(path)
                panel_refs[name] = file_ref(path)
            block, unlock, holder, event_profile = i09._load_event_sources(manager, codes, '20171213', i09.OFFICIAL_END.replace('-', ''))
            source_refs = {}
            for name, frame in [('block', block), ('unlock', unlock), ('holder', holder)]:
                path = out / (name + '.parquet')
                frame.to_parquet(path, index=False)
                source_refs[name] = file_ref(path)
        connection.rollback()
    body = dict(status='actual_source_snapshot_not_admitted', source_refs=source_refs, market_panel_refs=panel_refs,
        mapping_ref=file_ref(out / 'mapping.parquet'), mapping_audit_ref=file_ref(out / 'mapping-audit.parquet'),
        mapping_profile=mapping_profile, event_profile=event_profile, index_by_etf=index_by_etf,
        calendar=calendar.strftime('%Y-%m-%d').tolist(), formations=formations.strftime('%Y-%m-%d').tolist(),
        official_formations=official.strftime('%Y-%m-%d').tolist(), symbols=inputs['symbols'], stock_codes=codes,
        requested_end=i09.OFFICIAL_END, extension_ref=extension_ref, holder_inventory_ref=holder_ref,
        query_receipts_ref=file_ref(out / 'query-receipts.json'), queries=len(receipts),
        source_horizons=dict(block_trade=str(block.trade_dt.max()), holder_announcement=str(holder.ann_dt.max()),
                             unlock_announcement=str(unlock.ann_dt.max())),
        code_refs=[file_ref(__file__), file_ref(i09.__file__), file_ref(i03.__file__)],
        retrieved_at=datetime.now(timezone.utc).isoformat(), seconds=time.perf_counter() - started,
        candidate_returns_computed=0, provider_api_calls=0,
        boundaries=['All SQL is SELECT inside one READ ONLY consistent snapshot.',
                    'Original I09 mapping, calendars, selectors and field transforms are retained.',
                    'Recent block/holder missing coverage must be acquired and proved before recent feature construction.',
                    'A table horizon or monthly count does not establish complete absence of events.',
                    'No production source table or mutable provider cache is changed.'])
    (out / 'snapshot.json').write_text(json.dumps(body, ensure_ascii=False, indent=2, default=str)+'\n', encoding='utf-8')
    print(json.dumps(dict(status=body['status'], queries=len(receipts), stocks=len(codes), seconds=body['seconds'])), flush=True)


if __name__ == '__main__':
    main()
