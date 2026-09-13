"""Audit immutable completed accounts against newly recovered halt evidence."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import argparse
import json
import shutil
import zipfile

import pandas as pd

from trend_early_definitions import file_ref


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--package', action='append')
    args = parser.parse_args()
    root = Path(args.out)
    assert not root.exists()
    root.mkdir(parents=True)
    shutil.copyfile(__file__, root / Path(__file__).name)
    base = Path(__file__).resolve().parents[1] / 'artifacts/trend-history-capital-v1'
    halt_path = base / 'input-preparation/etf-halt-events-v1/events.json'
    halt = json.loads(halt_path.read_text(encoding='utf-8'))
    days = pd.DataFrame(halt['events'])
    days = days.loc[days.kind.isin(['opening_hour', 'full_session']), ['symbol', 'date', 'kind']]
    days = days.rename(columns={'symbol': 'ts_code', 'date': 'trade_date'})
    selected = []
    for path in sorted((base / 'packages').glob('*.result.json')):
        if args.package and path.name.removesuffix('.result.json') not in args.package:
            continue
        value = json.loads(path.read_text(encoding='utf-8'))
        if value.get('archived_package_ref') and value['summary']['status'] == 'completed_and_audited':
            selected.append(dict(result_ref=file_ref(path), package_ref=value['package_ref'],
                                 archived_package_ref=value['archived_package_ref'],
                                 definition_id=value['summary']['record']['definition_id']))
    assert selected
    (root / 'input-packages.json').write_text(json.dumps(selected, indent=2) + '\n', encoding='utf-8')
    accounts, bad_fills, touched_positions = [], [], []
    for index, item in enumerate(selected):
        reference = item['package_ref']
        assert file_ref(reference['path']) == reference
        with zipfile.ZipFile(reference['path']) as archive:
            manifest = json.loads(archive.read('bundle_manifest.json'))
            summary = json.loads(archive.read('summary.json'))
            assert sha256(archive.read('summary.json')).hexdigest() == manifest['files']['summary.json']
            assert summary['record']['definition_id'] == item['definition_id']
            for name in archive.namelist():
                if not name.endswith('/manifest.json'):
                    continue
                blob = archive.read(name)
                assert sha256(blob).hexdigest() == manifest['files'][name]
                account = json.loads(blob)
                assert account['audit']['status'] == 'passed'
                directory = name.rsplit('/', 1)[0]
                identity = account['identity']
                common = dict(definition_id=item['definition_id'], package_sha256=reference['sha256'],
                              account_path=directory, cohort=directory.split('/')[0],
                              variant='delay' if identity['delay'] == 2 else 'cost' if identity['cost'] == 2. else 'normal')
                counts = {}
                for table in ['fills', 'positions']:
                    location = directory + '/' + table + '.parquet'
                    data = archive.read(location)
                    assert sha256(data).hexdigest() == account['tables'][table]['sha256'] == manifest['files'][location]
                    frame = pd.read_parquet(BytesIO(data))
                    rows = frame.merge(days, on=['ts_code', 'trade_date'])
                    if table == 'fills':
                        forbidden = rows.loc[rows.fill_quantity.ne(0)]
                        bad_fills.extend(dict(**common, **r) for r in forbidden.to_dict('records'))
                        counts.update(halt_order_attempts=len(rows), forbidden_opening_fills=len(forbidden))
                    else:
                        held = rows.loc[rows.position_before.gt(0)]
                        touched_positions.extend(dict(**common, **r) for r in held.to_dict('records'))
                        counts['prior_positions_on_known_halts'] = len(held)
                accounts.append(dict(**common, **counts,
                                     requires_corrected_source_replay=bool(counts['halt_order_attempts'] or counts['prior_positions_on_known_halts'])))
        if (index + 1) % 50 == 0:
            print(json.dumps(dict(packages=index + 1, accounts=len(accounts), forbidden_fills=len(bad_fills))), flush=True)
    for name, rows in [('account-scope', accounts), ('forbidden-opening-fills', bad_fills), ('prior-halt-positions', touched_positions)]:
        pd.DataFrame(rows).to_parquet(root / (name + '.parquet'), index=False)
    result = dict(schema='trend_known_halt_existing_account_audit.v1', code_ref=file_ref(__file__),
                  halt_events_ref=file_ref(halt_path), input_packages_ref=file_ref(root / 'input-packages.json'),
                  packages=len(selected), accounts=len(accounts), forbidden_opening_fills=len(bad_fills),
                  affected_accounts=sum(r['requires_corrected_source_replay'] for r in accounts),
                  forbidden_by_symbol=Counter(r['ts_code'] for r in bad_fills),
                  table_refs={p.stem: file_ref(p) for p in root.glob('*.parquet')},
                  candidate_returns_computed=0,
                  boundary='Audit of already completed immutable accounts. Cash/share arithmetic can pass while a supposed '
                  '09:30 fill is contradicted by the exchange halt notice. Prior holdings also flag possible opening NAV '
                  'and sizing effects. No new NAV or source admission is performed, and no old package is modified.')
    (root / 'audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k in ['packages', 'accounts', 'forbidden_opening_fills', 'affected_accounts', 'forbidden_by_symbol']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
