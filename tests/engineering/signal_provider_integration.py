"""Real frozen FSTA provider checks against existing evidence, never old tools.

Outputs must use an independent NAS tests/signal-* directory. This harness is
engineering evidence, not a research task or another publication mechanism.
"""
import argparse
import json
from pathlib import Path
import shutil
import sys
import threading
import time
import traceback

from quant_research.adapters.central import CentralStore, read_evidence_operation
from quant_research.adapters.storage import RunStore, file_hash, write_json
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.execution import provider_call, prepare
from quant_research.continuity.representative import validate_delivery
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime import provider as bridge
from quant_research_signals import adapter
from composition_benchmark import ProcessMemory, signature
from composition_native import recipe
from signal_adoption import engineering_output


ROOT = Path(__file__).resolve().parents[2]
BASE = Path(r'\\FNOS\backtesting_archive\quant_research\tests\signal-composition-20261101')
SNAPSHOT = BASE.parent/'signal-layer-20261101/inputs/fsta'


def selected():
    return [s for s in json.loads((BASE/'inventory.json').read_bytes())['samples'] if s['family'].startswith('fsta')]


def freeze(root):
    samples = selected()
    contracts = {s['item_id']: json.loads((BASE/'inputs'/s['item_id']/'contract.json').read_bytes()) for s in samples}
    first = contracts[samples[0]['item_id']]
    assert all(c['references'] == first['references'] and c['formats'] == first['formats'] for c in contracts.values())
    from composition_validate import LIMITS
    view = adapter.read_inputs(first['references'], first['formats'], LIMITS)
    binding = adapter.specification_identity(view, shared_preparation=True)
    specs = [recipe(s, contracts[s['item_id']], view, binding=binding) for s in samples]
    version = file_hash(bridge.__file__)[:12]
    destination = root/'providers'/version
    provider = bridge.freeze(specs, view, snapshot_root=SNAPSHOT,
        scope=json.loads((root/'scope.json').read_bytes()), destination=destination,
        source_refs=list({c['plan_ref']['sha256']: c['plan_ref'] for c in contracts.values()}.values()),
        cohorts={'original': {'start': '2017-01-03', 'end': '2026-06-09'},
                 'cash_start_2025': {'start': '2025-01-02', 'end': '2025-12-31'}})
    provider['config'].update(item_id='FSTA08-01', role='candidate', cohort='original')
    mandate = json.loads((root/'fsta-mandate.json').read_bytes())
    request = {'lane': bridge.LANE, 'execution': mandate['execution'], 'constraints': mandate['constraints'],
               'window': {'start': '2017-01-03', 'end': '2026-06-09'},
               'implementation_checks': True, 'require_dependency_modules': True,
               'mandate': {'purpose': 'engineering_fixture'}}
    path = root/('provider-'+version+'.json')
    write_json(path, provider)
    if (root/'request.json').exists():
        assert json.loads((root/'request.json').read_bytes()) == request
    else:
        write_json(root/'request.json', request)
    return {'definitions': len(specs), 'provider': bridge.reference(path),
            'runtime_unchanged': runtime_identity() == json.loads((destination/'packet.json').read_bytes())['runtime']}


class Guard:
    def __init__(self, provider):
        self.allowed = {provider['entrypoint']['sha256'], *[r['sha256'] for r in provider['dependency_modules'].values()]}
        self.files, self.rejected = set(), []

    def check(self, filename):
        path = filename.replace('\\', '/').lower()
        if ('/tools/' in path and '/site-packages/' not in path) or (
                '/objects/sha256/' in path and Path(path).name not in self.allowed):
            self.rejected.append(path)
            raise AssertionError('undeclared legacy source execution')
        if not path.startswith('<'):
            self.files.add(filename)

    def __call__(self, event, args):
        if event == 'exec':
            self.check(args[0].co_filename)

    def install(self):
        # No preloaded legacy module can evade the execution audit hook.
        for module in tuple(sys.modules.values()):
            if getattr(module, '__file__', None): self.check(module.__file__)
        sys.addaudithook(self)


def validate(root, provider_path):
    provider = json.loads(provider_path.read_bytes())
    request = json.loads((root/'request.json').read_bytes())
    guard = Guard(provider); guard.install()
    batch = {**provider, 'function': 'load'}
    packet, _, specs, bundles, measured = provider_call(batch, request, ROOT)
    original = json.loads((BASE.parent/'signal-readiness-20261105/final-signature-golds.json').read_bytes())
    golds = {r['item_id']: r['signatures'] for r in original['records'] if r['item_id'].startswith('FSTA')}
    count = 0
    for spec, bundle in zip(specs, bundles):
        actual = {r: signature(adapter.legacy_output(bundle, r)) for r in bundle.targets}
        assert actual == golds[spec.definition['item_id']], spec.definition['item_id']
        count += len(actual)
    actual = prepare(provider, request, ROOT, role='candidate')
    assert actual['details']['_implementation_check']['status'] == 'passed'
    return {'definitions': len(specs), 'role_payloads': count, 'goldens': 'exact targets/receipts/decisions/implementation',
            'actual_entry': actual['_dependency_receipt'], 'preparation': measured,
            'actual_preparation': actual['signal_preparation'], 'legacy_executions': 0,
            'source_guard': 'preloaded module inventory plus Python exec audit events; pinned static code closure',
            'executed_source': sorted(guard.files), 'rejected': guard.rejected}


def representative(root, provider_path):
    """Fail after the durable account, then finish via the existing retry path."""
    provider = json.loads(provider_path.read_bytes())
    guard = Guard(provider); guard.install()
    request = json.loads((root/'request.json').read_bytes())
    reference_account = next(s for s in selected() if s['item_id'] == 'FSTA08-01')['accounts']['candidate']
    store = CentralStore()
    prior = root/'original-account'
    directory = prior/'accounts'/reference_account['account_id']
    directory.mkdir(parents=True, exist_ok=True)
    with store.batch_connections():
        manifest_path = store.resolve(reference_account['manifest_sha256'])
        manifest = json.loads(manifest_path.read_bytes())
        assert manifest['identity'] == reference_account['identity']
        paths = store.resolve_many(r['sha256'] for r in manifest['tables'].values())
        for name, record in manifest['tables'].items():
            target = directory/record['file']
            if not target.exists(): shutil.copyfile(paths[record['sha256']], target)
            assert file_hash(target) == record['sha256']
        if not (directory/'manifest.json').exists(): shutil.copyfile(manifest_path, directory/'manifest.json')
    counts = {'prepare': 0, 'replay': 0}
    def build():
        counts['prepare'] += 1
        result = prepare(provider, request, ROOT, role='candidate')
        replay = result['adapter'].replay
        def counted(*a, **kw):
            counts['replay'] += 1
            return replay(*a, **kw)
        result['adapter'].replay = counted
        return result
    options = dict(root=root/'representative', reference_root=prior, reference_account=reference_account,
                   cost=1., delay=1, store=store,
                   computation_files={**runtime_identity(), 'provider': canonical_hash(provider)},
                   bindings={'provider': bridge.reference(provider_path), 'request': bridge.reference(root/'request.json')})
    freeze_tree = store.freeze_tree
    def interrupted(*a, **kw):
        raise OSError('intentional engineering interruption after durable account and full comparison')
    failure_path = root/'representative-interruption.json'
    if not failure_path.exists():
        store.freeze_tree = interrupted
        try:
            validate_delivery(build, **options)
            raise AssertionError('interruption did not execute')
        except OSError as error:
            write_json(failure_path, {'error': str(error), 'counts': dict(counts)})
        finally:
            store.freeze_tree = freeze_tree
    before = dict(counts)
    receipt = validate_delivery(build, **options)
    after = dict(counts)
    assert after['replay'] == before['replay'], 'resume replayed a successful account'
    repeat = validate_delivery(build, **options)
    assert repeat == receipt and counts == after, 'completed representative did not reuse its receipt'
    return {'receipt': receipt, 'counts': counts, 'resume_new_replays': after['replay']-before['replay'],
            'completed_repeat_preparations': counts['prepare']-after['prepare'],
            'reference_account': reference_account['account_id'], 'legacy_executions': 0, 'rejected': guard.rejected}


def annual(root, provider_path):
    from quant_research.runner import account_identity, execute_account
    provider = json.loads(provider_path.read_bytes())
    provider['config']['cohort'] = 'cash_start_2025'
    request = json.loads((root/'request.json').read_bytes())
    request['window'] = {'start': '2025-01-02', 'end': '2025-12-31'}
    guard = Guard(provider); guard.install()
    prepared = prepare(provider, request, ROOT, role='candidate')
    account, targets, details = (prepared[k] for k in ('adapter', 'targets', 'details'))
    identity = account_identity(account, targets, details, cost=1., delay=1, withdrawal=False,
                                computation_files={**runtime_identity(), 'provider': canonical_hash(provider)})
    name = canonical_hash(identity)
    output = RunStore(root/'annual-account')
    _, result = execute_account(account, output, output, name, identity, targets, details,
                                cost=1., delay=1, withdrawal=False)
    tables, manifest = output.load_account(name, identity, required=True)
    first = tables['daily_equity'].iloc[0]
    assert account.initial_cash == 100_000_000 and first.nav == 1. and first.cash_weight == 1.
    assert tables['holdings'][tables['holdings'].trade_date.eq(first.trade_date)].empty
    assert manifest['audit']['status'] == 'passed'
    continuous = json.loads((root/'representative/representative.json').read_bytes())['account_refs'][0]
    prior, _ = RunStore(continuous['root']).load_account(continuous['account_id'], continuous['identity'], required=True)
    assert len(prior['holdings'][prior['holdings'].trade_date.eq(first.trade_date)]) > 0
    return {'account': result, 'sessions': len(tables['daily_equity']), 'source_support': account.preflight(targets, details),
            'first_day_cash_cny': 100_000_000, 'first_day_holdings': 0, 'continuous_account_had_holdings': True,
            'independent_cash_start': True, 'legacy_executions': 0, 'rejected': guard.rejected,
            'prepare': prepared['signal_preparation']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'validate', 'representative', 'annual'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--attempt', required=True)
    parser.add_argument('--provider', type=Path)
    args = parser.parse_args()
    engineering_output(args.root/'check')
    result_path = args.root/(args.action+'-'+args.attempt+'.json')
    if result_path.exists(): parser.error('attempt output already exists')
    monitor, finished, peaks = ProcessMemory(), threading.Event(), []
    def sample():
        while not finished.is_set():
            peaks.append(monitor.read())
            finished.wait(.1)
    thread = threading.Thread(target=sample, daemon=True); thread.start()
    wall, cpu = time.perf_counter(), time.process_time()
    result = {'status': 'failed', 'action': args.action, 'attempt': args.attempt}
    try:
        with read_evidence_operation():
            result.update(freeze(args.root) if args.action == 'freeze' else
                          globals()[args.action](args.root, args.provider or args.root/'provider.json'))
        result['status'] = 'passed'
    except Exception:
        result['error'] = traceback.format_exc()
    finally:
        finished.set(); thread.join()
        result.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu,
                      peak_process_tree_rss=max((p[0] for p in peaks), default=None), memory_samples=len(peaks))
        scope = json.loads((args.root/'scope.json').read_bytes())
        if result['peak_process_tree_rss'] is None or result['peak_process_tree_rss'] > scope['process_tree_rss_bytes']:
            result['status'] = 'failed'; result['resource_error'] = 'memory budget exceeded or unavailable'
        write_json(result_path, result)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
