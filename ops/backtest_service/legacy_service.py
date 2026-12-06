"""Serve outstanding lanes and read historical receipts after the Python workers retire."""
import json
import os
from pathlib import Path
import sys

# This launcher runs with the original installation's Python packages on sys.path.
RUST_LANES = frozenset(json.loads((Path(__file__).resolve().parents[2] /
    'src/quant_research/data/rust_order_lanes.json').read_bytes()))


class LegacyPlans:
    def __init__(self, registry):
        self.registry = registry

    def get(self, trial, definition, principal):
        from quant_research_backtest_service.protocol import require
        plan = self.registry.get(trial, definition, principal)
        require(plan['lane'] not in RUST_LANES, 'lane_uses_rust_orders', 409)
        return plan


def service(release):
    from quant_research.adapters.central import CentralStore
    from quant_research_backtest_service.api import BacktestAPI
    from quant_research_backtest_service.jobs import MySQLJobs
    from quant_research_backtest_service.protocol import PlanRegistry
    config = json.loads((release / 'config.json').read_bytes())
    install = json.loads((release / 'installation.json').read_bytes())
    store = CentralStore(prefix=install['store_prefix'], archive_root=install['archive_root'])
    registry = PlanRegistry(config['plans'], plan_dir=config.get('plan_dir'))
    return BacktestAPI(MySQLJobs(store, install['environment']), LegacyPlans(registry), config['tokens'])


def historical_read(release, action, run, *, token_file=None):
    api = service(release)
    token = os.environ.get('QR_BACKTEST_TOKEN') or Path(token_file or os.environ['QR_BACKTEST_TOKEN_FILE']).read_text('ascii').strip()
    endpoint = '/runs/' + run + ('/result' if action == 'result' else '')
    _, body = api.dispatch('GET', endpoint, 'Bearer ' + token)
    return body


if __name__ == '__main__':
    release = Path(sys.argv[1]).resolve(strict=True)
    sys.path.insert(0, str(release / 'src'))
    if sys.argv[2:] == ['serve']:
        from quant_research_backtest_service.api import serve
        serve(service(release), json.loads((release / 'installation.json').read_bytes())['port'])
    elif len(sys.argv) == 4 and sys.argv[2] in ('status', 'result'):
        print(json.dumps(historical_read(release, *sys.argv[2:])))
    else:
        raise ValueError('Expected serve, status RUN or result RUN')
