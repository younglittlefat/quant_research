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

import pandas as pd

from quant_research.adapters.central import CentralStore, read_evidence_operation
from quant_research.adapters.storage import RunStore, Snapshot, file_hash, write_json
from quant_research.continuity.contracts import runtime_identity, verify_ref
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


def freeze_base(root, *, cohort='continuous'):
    """Migrate the admitted real Base inputs; historical engineering only."""
    original = json.loads((root/'original_config_ref.json').read_bytes())
    snapshot = Snapshot(Path(original['snapshot_root'])/'fsta')
    sample = next(s for s in selected() if s['item_id'] == 'FSTA08-01')
    contract = json.loads((BASE/'inputs/FSTA08-01/contract.json').read_bytes())
    references = {name: bridge.reference(snapshot.root/snapshot.manifest['entries'][name]['file'])
                  for name in contract['references']}
    from composition_validate import LIMITS
    view = adapter.read_inputs(references, contract['formats'], LIMITS)
    catalog = json.loads((root/'target-catalog.json').read_bytes())
    sample = {**sample, 'definition': catalog['items']['08:FSTA08-01']['experiment']}
    spec = recipe(sample, contract, view, binding=adapter.specification_identity(view, shared_preparation=True))
    scope = json.loads((root.parent/'scope.json').read_bytes())
    continuation = json.loads((root/'scope.json').read_bytes())
    scope.update(max_rows=continuation['max_input_rows'], max_sessions=continuation['max_sessions'],
                 budget_basis=continuation['reason'], task_seconds=continuation['formal_task_budget_seconds'])
    from quant_research_signal_runtime import market
    market_ref = bridge.reference(root/'market-v2.json')
    market_body = json.loads(verify_ref(market_ref, ROOT).read_bytes())
    window = market_body['cohorts'][cohort]['window']
    version = canonical_hash({'entry': file_hash(bridge.__file__), 'market': file_hash(market.__file__),
        'runtime': runtime_identity(), 'market_ref': market_ref, 'cohort': cohort})[:12]
    provider = bridge.freeze([spec], view, snapshot_root=snapshot.root, scope=scope,
        destination=root/'providers'/version, source_refs=[original['target_catalog_ref'], market_ref],
        cohorts={cohort: window}, market_ref=market_ref)
    provider['config'].update(item_id='FSTA08-01', role='control', cohort=cohort)
    version_body = json.loads((root/'fsta-current-version.json').read_bytes())
    mandate = version_body['mandate']
    request = {'lane': bridge.LANE, 'execution': mandate['execution'], 'constraints': mandate['constraints'],
        'window': window, 'implementation_checks': True,
        'require_dependency_modules': True, 'mandate': {'purpose': 'engineering_fixture'}}
    descriptor = root/('base-provider-'+version+'.json')
    write_json(descriptor, provider)
    request_path = root/('base-request.json' if cohort == 'continuous' else 'base-request-'+cohort+'.json')
    if request_path.exists():
        assert json.loads(request_path.read_bytes()) == request
    else:
        write_json(request_path, request)
    return {'provider': bridge.reference(descriptor), 'cohort': request['window'],
            'definitions': 1, 'purpose': 'existing Base migration, no new research'}


def freeze_annual_base(root):
    return freeze_base(root, cohort='cash_start_2025')


def validate_base(root, provider_path, *, audit_saved=False, reference_account=None):
    provider = json.loads(provider_path.read_bytes())
    cohort = provider['config'].get('cohort', 'continuous')
    request_path = root/('base-request.json' if cohort == 'continuous' else 'base-request-'+cohort+'.json')
    request = json.loads(request_path.read_bytes())
    guard = Guard(provider); guard.install()
    result = prepare(provider, request, ROOT, role='base')
    account = result['adapter']
    catalog = json.loads((root/'target-catalog.json').read_bytes())
    item = catalog['items']['08:FSTA08-01']
    count = 0
    for role, direction in account.target_directions.items():
        if role not in account.bundles[account.keys[0]].targets:
            continue
        target, details = account.output(account.keys[0], role)
        for name, actual in [('targets', target), ('receipt', details['receipt'])]:
            row = item['directions'][str(direction)]
            saved = pd.read_parquet(verify_ref(catalog['files'][row['tables'][name]], ROOT))
            days = pd.to_datetime(saved.formation_date)
            saved = saved.loc[days.ge(account.calendar[0]) & days.lt(account.calendar[-2])].reset_index(drop=True)
            pd.testing.assert_frame_equal(actual, saved, check_exact=True)
        count += 1
    saved_audit = None
    if audit_saved:
        # The original successful Base remains the oracle. Recheck its saved
        # books with the current auditor; never replay it to manufacture a new
        # performance sample or a current seven-step representative receipt.
        if reference_account is None:
            old = json.loads((root/'continuous-actual-closeout.json').read_bytes())
            original = json.loads(verify_ref(old['result_ref'], ROOT).read_bytes())['accounts']['control']
        else:
            original = reference_account
        prior = root/'old-base-account'
        tables, manifest = RunStore(prior).load_account(original['account_id'], original['identity'], required=True)
        directory = prior/'accounts'/original['account_id']
        before = {p.name: file_hash(p) for p in directory.iterdir() if p.is_file()}
        def reject_replay(*args, **kwargs):
            raise AssertionError('saved Base verification must not replay')
        account.replay = reject_replay
        from quant_research.runner import frame_identity
        assert frame_identity(result['targets']) == original['identity']['targets']
        assert frame_identity(account.prices) == original['identity']['sources']['execution_panel']
        assert frame_identity(account.valuation_prices) == original['identity']['sources']['valuation_panel']
        audited = account.audit(tables, result['targets'], cost=1.)
        assert audited['status'] == 'passed'
        assert before == {p.name: file_hash(p) for p in directory.iterdir() if p.is_file()}
        saved_audit = {'account_id': original['account_id'], 'tables': sorted(tables),
            'audit': audited, 'saved_bytes_unchanged': True, 'replays': 0,
            'current_execution_frame': frame_identity(account.prices),
            'current_valuation_frame': frame_identity(account.valuation_prices)}
    return {'role_payloads_exact': count, 'sources': account.sources, 'sessions': len(account.calendar),
            'source_support': account.preflight(result['targets'], result['details']),
            'prepare': result['signal_preparation'], 'legacy_executions': 0, 'rejected': guard.rejected,
            'dependency_receipt': result['_dependency_receipt'], 'saved_account_audit': saved_audit,
            'runtime_identity': runtime_identity(), 'provider_ref': bridge.reference(provider_path)}


def audit_base(root, provider_path):
    return validate_base(root, provider_path, audit_saved=True)


def restore_base_reference(root, account, store):
    prior = root/'old-base-account'
    directory = prior/'accounts'/account['account_id']; directory.mkdir(parents=True, exist_ok=True)
    with store.batch_connections():
        manifest_path = store.resolve(account['manifest_sha256'])
        manifest = json.loads(manifest_path.read_bytes())
        assert manifest['identity'] == account['identity']
        paths = store.resolve_many(row['sha256'] for row in manifest['tables'].values())
        for row in manifest['tables'].values():
            target = directory/row['file']
            if not target.exists(): shutil.copyfile(paths[row['sha256']], target)
            assert file_hash(target) == row['sha256']
        if not (directory/'manifest.json').exists(): shutil.copyfile(manifest_path, directory/'manifest.json')
    return prior


def audit_annual_base(root, provider_path):
    comparison = json.loads((root/'old-2025-comparison.json').read_bytes())
    account = dict(comparison['accounts']['control'])
    review = json.loads((root/'old-2025-economic-review.json').read_bytes())
    manifests = {ref['sha256'] for ref in review['account_refs']
                 if Path(ref['path']).name == 'manifest.json' and Path(ref['path']).parent.name == account['account_id']}
    assert len(manifests) == 1
    account['manifest_sha256'] = next(iter(manifests))
    prior = restore_base_reference(root, account, CentralStore())
    result = validate_base(root, provider_path, audit_saved=True, reference_account=account)
    tables, _ = RunStore(prior).load_account(account['account_id'], account['identity'], required=True)
    first = tables['daily_equity'].iloc[0]
    assert first.nav == first.cash_weight == 1. and account['identity']['initial_cash'] == 100_000_000
    assert not tables['holdings'].trade_date.eq(first.trade_date).any()
    result['independent_cash_start'] = {'cash_cny': 100_000_000, 'nav': 1., 'holdings': 0}
    return result


def representative_base(root, provider_path):
    provider = json.loads(provider_path.read_bytes())
    request = json.loads((root/'base-request.json').read_bytes())
    old = json.loads((root/'continuous-actual-closeout.json').read_bytes())
    result = json.loads(verify_ref(old['result_ref'], ROOT).read_bytes())
    account = result['accounts']['control']
    assert account['identity'] == old['spec']['accounts']['control']['identity']
    store = CentralStore()
    prior = restore_base_reference(root, account, store)
    guard = Guard(provider); guard.install()
    counts = {'prepare': 0}
    def build():
        counts['prepare'] += 1
        return prepare(provider, request, ROOT, role='base')
    options = dict(root=root/'base-representative', reference_root=prior, reference_account=account,
        cost=1., delay=1, store=store,
        computation_files={**runtime_identity(), 'provider': canonical_hash(provider)},
        bindings={'provider': bridge.reference(provider_path), 'request': bridge.reference(root/'base-request.json')})
    receipt = validate_delivery(build, **options)
    before = counts['prepare']
    assert validate_delivery(build, **options) == receipt and counts['prepare'] == before
    return {'receipt': receipt, 'counts': counts, 'completed_repeat_preparations': 0,
            'reference_account': account['account_id'], 'legacy_executions': 0, 'rejected': guard.rejected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'validate', 'representative', 'annual', 'freeze_base', 'freeze_annual_base', 'validate_base', 'representative_base', 'audit_base', 'audit_annual_base'))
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
    result = {'status': 'failed', 'action': args.action, 'attempt': args.attempt,
              'harness_ref': bridge.reference(__file__)}
    try:
        with read_evidence_operation():
            result.update(globals()[args.action](args.root) if args.action in ('freeze', 'freeze_base', 'freeze_annual_base') else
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
