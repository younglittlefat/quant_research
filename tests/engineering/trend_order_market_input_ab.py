"""Time frozen trend input projection without replaying any funding path."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from ops.backtest_service.form_trend_orders import freeze, market, market_input
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json
from quant_research_backtest_service.protocol import canonical_bytes
from quant_research_backtest_service.trend_order_contract import financial_execution
from quant_research_backtest_service.trend_round import _prepare
from quant_research_signal_runtime.trend_deployed import family_mix_market_scope


def _original(account, scenario, destination, files):
    data = market(account, scenario)
    wrapper = {'schema': 'qr-trend-orders-v1',
               'account': dict(data, schema='qr-trend-v2-close-targets-v1', targets={})}
    raw = canonical_bytes(wrapper)
    digest = sha256(raw).hexdigest()
    if digest not in files:
        path = destination / f'input-{digest}.json'
        files[digest] = path, freeze(path, wrapper)
    return files[digest][1]


@family_mix_market_scope('replay')
def measure(round_dir, cohort):
    transport = read_json(round_dir / 'service-transport-v1.json')
    plan_ref = transport['plan_refs'][cohort]
    raw = Path(plan_ref['path']).read_bytes()
    if len(raw) != plan_ref['bytes'] or sha256(raw).hexdigest() != plan_ref['sha256']:
        raise ValueError('Frozen order plan changed')
    plan = json.loads(raw)
    archive = CentralStore(prefix=transport['store_prefix'], archive_root=transport['archive_root'])
    _, _, formed = _prepare(financial_execution(plan), archive)
    entries = [(formed[row['role']][0], row['scenario'], row['input_ref'])
               for row in plan['execution']['accounts']]
    # Match successive arms on the same already-prepared market adapters.
    for account in {a for a, _, _ in entries}:
        account._prepared()
    results = {'original': [], 'shared': []}
    for arm in ('original', 'shared', 'shared', 'original'):
        with TemporaryDirectory(prefix='trend-order-input-ab-') as work:
            destination, scopes, files = Path(work), {}, {}
            projected = 0
            start = perf_counter()
            for account, scenario, expected in entries:
                if arm == 'original':
                    ref = _original(account, scenario, destination, files)
                    projected += 1
                else:
                    (_, ref, _, _), reused = market_input(account, scenario, destination, scopes, files)
                    projected += not reused
                if ref != expected:
                    raise ValueError('Market input differs from the frozen account plan')
            elapsed = perf_counter() - start
            for path, ref in files.values():
                raw = path.read_bytes()
                if len(raw) != ref['bytes'] or sha256(raw).hexdigest() != ref['sha256']:
                    raise ValueError('Market input file differs after writing')
            results[arm].append({'seconds': elapsed, 'projections': projected, 'input_files': len(files)})
    unique = len({(account, scenario) for account, scenario, _ in entries})
    assert all(row['projections'] == unique for row in results['shared'])
    assert all(row['projections'] == len(entries) for row in results['original'])
    assert unique < len(entries)
    return {'cohort': cohort, 'plan_ref': plan_ref, 'roles_and_scenarios': len(entries), 'arms': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('round_dir', type=Path)
    parser.add_argument('cohort')
    arguments = parser.parse_args()
    print(json.dumps(measure(arguments.round_dir, arguments.cohort)))
