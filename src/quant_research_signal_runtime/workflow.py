"""Public signal batches over the existing research task and native runner."""
from contextlib import nullcontext
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from quant_research.adapters.storage import RunStore, file_hash, read_json
from quant_research.adapters.storage import collection_reuse, observe_machine_operation
from quant_research.continuity import session
from quant_research.continuity.contracts import require, runtime_identity, verify_ref
from quant_research.continuity.execution import prepare
from quant_research.continuity.period_coverage import cohorts, load_plan
from quant_research.runner import AccountWorkers, run_campaign
from quant_research_signal_runtime.provider import LANE, reference
from quant_research_signal_runtime.reporting import review_facts, source_observation


def task(ledger, run_id):
    if getattr(ledger, 'store', None):
        body, _ = ledger.store.get('research_session', ledger.central_lane+'/'+run_id)
    else:
        body, _, _ = session.load_session(ledger, materialize_accounts=False)
    lane = getattr(ledger, 'central_lane', None) or ledger.status()['state']['lane']
    require(body['run_id'] == run_id and body['lane'] == lane, 'batch task identity differs')
    return session.materialize_session_body(body, ledger.workspace)


def period_windows(body, workspace):
    period, _ = load_plan(body['period_plan_ref'], workspace, lane=body['lane'], started_at=body['started_at'])
    windows = {name: {'start': days[0], 'end': days[-1]} for name, days in cohorts(period).items()}
    return period, windows


def period_items(body, period, workspace):
    """Resolve historical canonical identities to their original public item labels."""
    if body.get('scope') != 'historical_supplement':
        return period.get('strategy_ids') or list(dict.fromkeys(
            row['item_id'] for row in body.get('comparisons', []) if row.get('kind') == 'campaign'))
    inventory = read_json(verify_ref(period['historical_inventory_ref'], workspace))
    labels = {row['candidate_id']: (row.get('experiment', {}).get('item_id') or row.get('original_id'))
              for row in inventory['strategies']}
    selected = [labels[cid] for cid in period['strategy_ids']]
    require(all(selected) and len(set(selected)) == len(selected),
            'historical batch needs distinct resolved original item labels')
    return selected


def _research_paths(ledger, body, paths):
    if getattr(ledger, 'store', None):
        from quant_research.core.nas_paths import resolved_nas_unc
        root = resolved_nas_unc(ledger.store.archive_root/'quant_research'/'research'/body['run_id'])
        require(root is not None, 'research archive must resolve to NAS')
        for value in paths:
            path = resolved_nas_unc(value)
            require(path is not None and path != root and path.is_relative_to(root),
                    'batch output must belong to its NAS research task')


def _verify_task_release(ledger):
    if getattr(ledger, 'store', None):
        from quant_research_signal_runtime.release import verify_release, runtime_paths
        mandate = ledger.mandate(ledger.status()['state'])
        provider = mandate['benchmarks'][mandate['target']]
        config = provider['config']
        packet = read_json(verify_ref(config.get('manifest_ref') or config['packet_ref'], ledger.workspace))
        return verify_release(packet.get('source_release', {}), ledger.workspace,
                              required_paths=runtime_paths(ledger.workspace),
                              entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))


def comparisons(body, windows, item_ids):
    """One registered terminal attempt per item/window, following recovery links."""
    rows = [row for row in body.get('comparisons', []) if row.get('item_id') in item_ids]
    replaced = {row['recovery_of'] for row in rows if row.get('recovery_of')}
    result = {}
    for item in item_ids:
        for cohort, window in windows.items():
            attempts = [row for row in rows if row['item_id'] == item and row['window'] == window]
            leaves = [row for row in attempts if row['comparison_id'] not in replaced]
            require(len(leaves) <= 1, 'ambiguous registered cohort attempts', item=item, cohort=cohort)
            result[item, cohort] = leaves[0] if leaves else None
    require(all(row['window'] in windows.values() for row in rows), 'comparison outside frozen period matrix')
    return result


def _completed(spec, workspace):
    if spec is None or not Path(spec['result_path']).is_file():
        return False
    from quant_research.continuity.campaign_delivery import final_result
    refs = final_result(spec, workspace)
    require(set(refs) == set(spec['accounts']), 'completed campaign role inventory differs')
    cache = RunStore(Path(spec['account_root']))
    for role, ref in refs.items():
        require(ref['account_id'] == spec['accounts'][role]['account_id'] and
                ref['identity'] == spec['accounts'][role]['identity'], 'completed account identity differs')
        _, manifest = cache.load_account(ref['account_id'], ref['identity'], required=True)
        require(file_hash(cache.root/'accounts'/ref['account_id']/'manifest.json') == ref['manifest_sha256'] and
                manifest['audit']['status'] == 'passed', 'completed account audit or manifest changed')
    return True


@observe_machine_operation('batch_inspect')
def inspect_batch(ledger, *, run_id, item_ids=None):
    from quant_research_signal_runtime.reporting import current_comparison

    body = task(ledger, run_id)
    period, windows = period_windows(body, ledger.workspace)
    items = item_ids or period_items(body, period, ledger.workspace)
    require(items and len(set(items)) == len(items), 'distinct batch items required')
    rows, accounts = [], set()
    for (item, cohort), spec in comparisons(body, windows, items).items():
        current = current_comparison(body, spec, getattr(ledger, 'store', None), cohort=cohort) if spec else None
        if current is not None:
            completed = True
            ids = {role: row['account_id'] for role, row in current[1]['accounts'].items()}
            result_ref = body['service_supersessions'][spec['comparison_id']]['result_ref']
        else:
            completed = _completed(spec, ledger.workspace)
            ids = {role: row['account_id'] for role, row in spec['accounts'].items()} if spec else {}
            result_ref = reference(spec['result_path']) if completed else None
        accounts.update(ids.values())
        rows.append({'item_id': item, 'cohort': cohort, 'window': windows[cohort],
                     'status': 'completed' if completed else 'pending',
                     'comparison_id': spec['comparison_id'] if spec else None,
                     'result_ref': result_ref,
                     'account_ids': ids,
                     'recovery_of': spec.get('recovery_of') if spec else None})
    return {'run_id': run_id, 'task_status': body['status'], 'period_plan_ref': body['period_plan_ref'],
            'rows': rows, 'unique_accounts': len(accounts), 'account_replays': 0}


@observe_machine_operation('batch_market')
def assemble_batch_market(ledger, *, run_id, input_ref, output):
    """Materialize an explicitly reviewed source scope before freezing its provider."""
    from quant_research_signal_runtime.market import assemble_market
    from quant_research_signal_runtime.release import freeze_release, runtime_paths

    body = task(ledger, run_id)
    require(body['status'] == 'active', 'source assembly needs an active task')
    _research_paths(ledger, body, [output])
    release = freeze_release(ledger.workspace, runtime_paths(ledger.workspace))
    result = assemble_market(read_json(verify_ref(input_ref, ledger.workspace)), output)
    RunStore(Path(output)).freeze('source-release.json', release)
    return result



def _verify_existing_base(path, config, workspace):
    import pandas as pd
    from quant_research.continuity.contracts import environment_identity
    from . import aer_deployed

    require(path.is_file() and not path.is_symlink(), 'Existing AER Base manifest is not a regular output')
    ref = reference(path)
    manifest = aer_deployed.load_base(ref, workspace=workspace)
    require(all(manifest.get(field) == config.get(field) for field in
                ('source_ref', 'calendar_ref', 'validation_ref', 'c889_policy_ref')),
            'Existing AER Base source, calendar, policy or validation differs')
    batch_path = aer_deployed._verified_ref(manifest['batch_result_ref'], workspace)
    identity = read_json(batch_path)['identity']
    days = [pd.Timestamp(day).strftime('%Y-%m-%d') for day in config['dates']]
    require(days and days == sorted(set(days)) and
            identity['dates_sha256'] == sha256(json.dumps(days, separators=(',', ':')).encode()).hexdigest() and
            (identity['first_date'], identity['last_date'], identity['dates_count']) == (days[0], days[-1], len(days)),
            'Existing AER Base dates differ')
    require(identity['environment'] == environment_identity(), 'Existing AER Base environment differs')
    return ref


@observe_machine_operation('base_stream')
def prepare_base_stream(ledger, *, input_ref, run_id=None, destination=None):
    """Prepare or verify the native AER Base through its original validated entry."""
    from quant_research.continuity.owner_lock import exclusive_owner
    from quant_research.core.nas_paths import resolved_nas_unc
    from . import aer_base_admissions, aer_deployed
    if run_id is not None:
        body = task(ledger, run_id)
        require(body['status'] == 'active' and body['lane'] == 'adaptive_etf_rotation',
                'native AER Base preparation needs its active task')
    else:
        require(getattr(ledger, 'central_lane', None) == 'adaptive_etf_rotation' and destination is None,
                'task-free Base lookup needs AER and no output destination')
    config = read_json(verify_ref(input_ref, ledger.workspace))
    if 'native_base_ref' in config:
        require(run_id is not None and set(config) == {'native_base_ref'} and destination is None,
                'use the frozen Base reference alone within its active task')
        ref = config['native_base_ref']
        aer_deployed.load_base(ref, workspace=ledger.workspace)
        return {'native_base_ref': ref, 'stream_mode': 'validated_reuse'}
    require({'source_ref', 'dates', 'calendar_ref', 'validation_ref'} <= set(config)
            <= {'source_ref', 'dates', 'calendar_ref', 'validation_ref', 'c889_policy_ref'},
            'supply the native Base generation inputs')
    admitted = aer_base_admissions.find(config, store=getattr(ledger, 'store', None), workspace=ledger.workspace)
    if admitted is not None:
        return admitted
    require(run_id is not None and destination, 'No approved C889 Base match; generation needs its active task and destination')
    nas_root = resolved_nas_unc(destination)
    root = nas_root or Path(destination)
    _research_paths(ledger, body, [root])
    owner = (exclusive_owner(root/'base-writer.lock', metadata={'purpose': 'aer_base_manifest', 'run_id': run_id})
             if nas_root is not None else nullcontext())
    manifest_path = root/'base-manifest.json'
    stream = root/'stream'
    with owner:
        if manifest_path.exists() or manifest_path.is_symlink():
            mode = 'verify_existing_base'
            ref = _verify_existing_base(manifest_path, config, ledger.workspace)
        else:
            mode = ('verify_existing_stream' if (stream/'decisions.jsonl').is_file() else
                    'resume' if (stream/'stream.partial.json').is_file() else 'cold')
            ref = aer_deployed.freeze_base(**config, destination=root, workspace=ledger.workspace)
    return {'native_base_ref': ref, 'stream_mode': mode, 'dates_count': len(config['dates'])}


@observe_machine_operation('batch_freeze')
def freeze_batch(ledger, *, run_id, input_ref, destination):
    """Freeze declarative specs and committed dependencies before generating targets."""
    from . import role_batch
    if read_json(verify_ref(input_ref, ledger.workspace)).get('schema') == role_batch.SCHEMA:
        return role_batch.freeze(ledger, run_id=run_id, input_ref=input_ref, destination=destination)
    from quant_research_signal_runtime import adapter, provider
    from quant_research_signal_runtime.release import freeze_release, runtime_paths
    from quant_research_signals.model import SignalSpec
    import sys

    body = task(ledger, run_id)
    require(body['status'] == 'active', 'freeze a batch in its active research task')
    config = read_json(verify_ref(input_ref, ledger.workspace))
    require(set(config['base_metadata']) <= {'strategy_id', 'reference_refs'},
            'Base metadata cannot override frozen executable dependencies')
    require(set(config['base_config']) <= {'item_id', 'role', 'match_experiment'} and
            config['base_config'].get('role') == 'control' and config['base_config'].get('match_experiment') is True,
            'Base configuration must bind the actual control and candidate Source')
    _research_paths(ledger, body, [destination, config['output_root'], config['account_cache']])
    period, windows = period_windows(body, ledger.workspace)
    selected = config['item_ids']
    require(selected and len(selected) == len(set(selected)) and
            (not period.get('strategy_ids') or set(selected) == set(period['strategy_ids'])),
            'batch items differ from frozen period denominator')
    from quant_research.adapters.admission import assess_feasibility
    for item in selected:
        card = read_json(verify_ref(config['feasibility_refs'][item], ledger.workspace))
        checking = dict(card)
        if checking.get('decision') == 'proceed_historical' and checking.get('effective_events') is None:
            checking['decision'] = 'bounded_probe'
        assess_feasibility(checking, workspace=ledger.workspace)
    view = adapter.read_inputs(config['references'], config['formats'], config['limitations'])
    binding = adapter.specification_identity(view, shared_preparation=True)
    specs = []
    for declaration in config['specifications']:
        declaration = dict(declaration)
        declaration['mechanism'] = provider._function(declaration['mechanism'])
        declaration['preparation'] = provider._function(declaration.get('preparation'))
        specs.append(SignalSpec(**declaration, **binding))
    require(set(selected) <= {spec.definition['item_id'] for spec in specs}, 'missing candidate specification')
    paths = runtime_paths(ledger.workspace) | {Path(sys.modules[name].__file__) for name in binding['code_files']}
    release = freeze_release(ledger.workspace, paths)
    root = Path(destination)
    require(not root.exists(), 'batch destination already exists')
    market_ref = config.get('market_ref')
    if market_ref is not None and 'bytes' not in market_ref:
        market_ref = provider.reference(verify_ref(market_ref, ledger.workspace))
    frozen = provider.freeze(specs, view, snapshot_root=config['snapshot_root'], scope=config['scope'],
                             destination=root/'provider', source_refs=config['source_refs'],
                             cohorts=windows, required_instruments=config.get('required_instruments', ()),
                             market_ref=market_ref, source_release=release)
    frozen['config'].update(config['base_config'])
    frozen.update(config['base_metadata'])
    store = RunStore(root)
    store.freeze('provider.json', frozen)
    plan = {'run_id': run_id, 'lane': LANE, 'item_ids': selected,
            'provider_ref': reference(root/'provider.json'), 'period_plan_ref': body['period_plan_ref'],
            'input_ref': input_ref, 'source_release': release,
            'feasibility_refs': config['feasibility_refs'],
            'output_root': config['output_root'], 'account_cache': config['account_cache']}
    store.freeze('batch.json', plan)
    return {'plan_ref': reference(root/'batch.json'), 'provider_ref': reference(root/'provider.json')}


DECLARATION_ONLY = ('code_files', 'input_hashes', 'environment')
CANDIDATE_DEFINITION = ('mechanism', 'formula', 'formula_key', 'hypothesis', 'historical_delta', 'comparison', 'round_number')
DRAFT_KEYS = {'market_result_ref', 'base_item', 'candidates', 'scope', 'source_refs', 'template_provider_ref',
              'template_item', 'feasibility_common', 'output_root', 'account_cache'}


def _declaration(spec):
    return {key: deepcopy(value) for key, value in spec.items() if key not in DECLARATION_ONLY}


@observe_machine_operation('batch_freeze_template')
def freeze_template(ledger, *, run_id, input_ref, destination, batch_destination):
    """Assemble batch-freeze inputs from a researcher draft and an assembled source scope.

    The draft holds the scientific content: each candidate's declaration,
    definition and feasibility card, the Base item and the budget basis. This
    function copies the shared executable fields from the template provider,
    takes every input reference with bytes from the assembled market snapshot
    and refuses a candidate whose hypothesis or formula fields were left as the
    template's. The result passes the batch-freeze check before it is returned.
    """
    from datetime import datetime, timezone
    from quant_research_signal_runtime import batch_inputs

    body = task(ledger, run_id)
    require(body['status'] == 'active', 'freeze inputs need an active task')
    draft = read_json(verify_ref(input_ref, ledger.workspace))
    require(not set(draft) - DRAFT_KEYS, 'unknown freeze draft keys', keys=sorted(set(draft) - DRAFT_KEYS))
    root = Path(destination)
    research = root.parent
    output_root, account_cache = draft.get('output_root', str(research/'campaigns')), draft.get('account_cache', str(research/'account-cache'))
    _research_paths(ledger, body, [destination, batch_destination, output_root, account_cache])
    require(not root.exists(), 'freeze input directory already exists; keep the earlier attempt')
    if draft.get('template_provider_ref'):
        provider = read_json(verify_ref(draft['template_provider_ref'], ledger.workspace))
    else:
        mandate = ledger.mandate(ledger.status()['state'])
        provider = mandate['benchmarks'][mandate['target']]
    packet = read_json(verify_ref(provider['config']['packet_ref'], ledger.workspace))
    specs = {row['definition']['item_id']: row for row in packet['specifications']}
    base_item = draft['base_item']
    require(base_item in specs, 'Base item is not in the template provider', item=base_item)
    template = specs[draft.get('template_item', base_item)]
    market_path = verify_ref(draft['market_result_ref'], ledger.workspace)
    market = read_json(market_path)
    manifest = read_json(Path(market['snapshot_root'])/'manifest.json')
    missing = sorted(set(packet['references']) - set(manifest['entries']))
    require(not missing, 'assembled snapshot lacks template inputs', inputs=missing)
    budget = draft.get('scope', {})
    require(str(budget.get('budget_basis', '')).strip(), 'scope.budget_basis must freeze this round budget')
    candidates = draft.get('candidates') or []
    items = [row.get('item_id') for row in candidates]
    require(items and len(set(items)) == len(items) and base_item not in items, 'distinct candidate items other than Base required')
    specifications, cards, drafts = [_declaration(specs[base_item])], {}, {}
    common = draft.get('feasibility_common', {})
    for row in candidates:
        item = row['item_id']
        unknown = set(row) - {'item_id', 'declaration', 'definition', 'feasibility'}
        require(not unknown, 'unknown candidate keys', item=item, keys=sorted(unknown))
        declaration = _declaration(template)
        declaration.update(deepcopy(row.get('declaration', {})))
        require(row.get('declaration', {}).get('mechanism'), 'candidate declaration needs its mechanism', item=item)
        written = row.get('definition', {})
        absent = [key for key in CANDIDATE_DEFINITION if key not in written]
        copied = [key for key in ('formula', 'formula_key', 'hypothesis', 'historical_delta')
                  if key in written and written[key] == template['definition'].get(key)]
        require(not absent and not copied, 'write every candidate definition field; none may repeat the template',
                item=item, missing=absent, repeated=copied)
        declaration['definition'].update(deepcopy(written), item_id=item)
        specifications.append(declaration)
        drafts[item] = {**deepcopy(common), **deepcopy(row.get('feasibility', {}))}
    store = RunStore(root)  # Only after every candidate passed, so a rejected draft leaves no directory.
    for item, card in drafts.items():
        store.freeze(item+'-feasibility.json', card)
        cards[item] = reference(root/(item+'-feasibility.json'))
    scope = deepcopy(packet['scope'])
    scope.update(deepcopy(budget), frozen_at=datetime.now(timezone.utc).isoformat())
    snapshot = Path(market['snapshot_root'])
    config = {'references': {key: reference(snapshot/manifest['entries'][key]['file']) for key in packet['references']},
              'formats': packet['formats'], 'limitations': packet['limitations'], 'snapshot_root': market['snapshot_root'],
              'source_refs': [*draft.get('source_refs', []), market['source_review_ref'], reference(market_path)],
              'market_ref': market['market_ref'], 'scope': scope, 'specifications': specifications, 'item_ids': items,
              'base_config': {'item_id': base_item, 'role': 'control', 'match_experiment': True},
              'base_metadata': {key: provider[key] for key in ('strategy_id', 'reference_refs') if key in provider},
              'feasibility_refs': cards, 'output_root': output_root, 'account_cache': account_cache}
    store.freeze('batch-configuration.json', config)
    entry = {'run_id': run_id, 'input_ref': reference(root/'batch-configuration.json'), 'destination': str(batch_destination)}
    store.freeze('freeze-input.json', entry)
    checked = batch_inputs.check('batch-freeze', entry, ledger.workspace)
    require(not checked['errors'], 'generated freeze input failed its own check', errors=checked['errors'])
    return {'freeze_input': str(root/'freeze-input.json'), 'input_ref': entry['input_ref'], 'items': items,
            'base_item': base_item, 'warnings': checked['warnings']}


def refreeze_batch_provider(workspace, *, plan_ref, destination):
    """Freeze a batch's provider again from its own frozen input under the current committed code.

    Used to re-admit a lane after a financial-identity change (EP-7). Specifications, inputs,
    snapshot, scope, cohorts, market and source references are the batch's own; only the
    runtime, environment, release and code bindings may differ, and anything else refuses.
    Returns the provider and the packet fields that differ.
    """
    from quant_research_signal_runtime import adapter, provider as signal_provider
    from quant_research_signal_runtime.release import freeze_release, runtime_paths
    from quant_research_signals import aer, native, operators, pit, preparation, trend, equity, fire, sector, holdouts  # noqa: F401
    from quant_research_signals.model import SignalSpec

    workspace = Path(workspace)
    plan = read_json(verify_ref(plan_ref, workspace))
    old = read_json(verify_ref(plan['provider_ref'], workspace))
    old_packet = read_json(verify_ref(old['config']['packet_ref'], workspace))
    config = read_json(verify_ref(plan['input_ref'], workspace))
    view = adapter.read_inputs(config['references'], config['formats'], config['limitations'])
    binding = adapter.specification_identity(view, shared_preparation=True)
    specs = []
    for declaration in config['specifications']:
        declaration = dict(declaration)
        declaration['mechanism'] = signal_provider._function(declaration['mechanism'])
        declaration['preparation'] = signal_provider._function(declaration.get('preparation'))
        specs.append(SignalSpec(**declaration, **binding))
    paths = runtime_paths(workspace) | {Path(sys.modules[name].__file__) for name in binding['code_files']}
    release = freeze_release(workspace, paths)
    market_ref = config.get('market_ref')
    if market_ref is not None and 'bytes' not in market_ref:
        market_ref = signal_provider.reference(verify_ref(market_ref, workspace))
    root = Path(destination)
    require(not root.exists(), 'refreeze destination already exists')
    frozen = signal_provider.freeze(specs, view, snapshot_root=config['snapshot_root'], scope=config['scope'],
                                    destination=root/'provider', source_refs=config['source_refs'],
                                    cohorts=old_packet['cohorts'], required_instruments=config.get('required_instruments', ()),
                                    market_ref=market_ref, source_release=release)
    frozen['config'].update(config['base_config'])
    frozen.update(config['base_metadata'])
    RunStore(root).freeze('provider.json', frozen)
    packet = read_json(root/'provider'/'packet.json')
    differing = sorted(k for k in set(old_packet) | set(packet) if old_packet.get(k) != packet.get(k))
    require(set(differing) <= {'runtime', 'environment', 'source_release', 'specifications'},
            'refrozen packet differs beyond its runtime binding', fields=differing)
    unbound = lambda rows: [{k: v for k, v in row.items() if k not in binding} for row in rows]
    require(unbound(packet['specifications']) == unbound(old_packet['specifications']),
            'refrozen specifications differ beyond their code and input binding')
    require({k: v for k, v in frozen['config'].items() if k != 'packet_ref'} ==
            {k: v for k, v in old['config'].items() if k != 'packet_ref'} and
            all(frozen.get(k) == old.get(k) for k in config['base_metadata']),
            'refrozen Base configuration differs')
    return frozen, differing


@observe_machine_operation('batch_validate')
def validate_batch(ledger, *, plan_ref, request_ref, output, reference_root, reference_account, cost=1., delay=1):
    """Validate the frozen Base through the existing seven-step account delivery."""
    from quant_research.continuity.representative import validate_delivery
    from quant_research.core.experiment import canonical_hash
    from quant_research_signal_runtime.release import verify_release, runtime_paths
    from quant_research_signal_runtime.observation import Guard

    plan = read_json(verify_ref(plan_ref, ledger.workspace))
    body = task(ledger, plan['run_id'])
    _research_paths(ledger, body, [output])
    require(body['status'] == 'active' or (Path(output)/'representative.json').is_file(),
            'closed task cannot acquire a new representative account')
    provider = read_json(verify_ref(plan['provider_ref'], ledger.workspace))
    request = read_json(verify_ref(request_ref, ledger.workspace))
    if plan.get('schema') == 'signal_role_batch_v1':
        from . import role_batch
        require(provider['function'] == 'prepare_base', 'representative must use the actual Base dispatcher')
        require(reference_account['identity'].get('account_window') == request['window'] and
                reference_account['identity']['initial_cash'] == request['execution']['initial_cash'],
                'representative reference cohort or capital differs from the request')
        verify_release(plan['source_release'], ledger.workspace, required_paths=runtime_paths(ledger.workspace),
                       entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))
        role_batch.execution_guard(plan, ledger.workspace).install()
        return validate_delivery(lambda: prepare(provider, request, ledger.workspace, role=request['mandate']['target']),
            root=output, reference_root=reference_root, reference_account=reference_account,
            cost=cost, delay=delay, store=getattr(ledger, 'store', None),
            computation_files={**runtime_identity(), 'provider': canonical_hash(provider)},
            bindings={'provider': plan['provider_ref'], 'request': request_ref})
    require(provider['config']['role'] == 'control', 'representative must use the frozen Base')
    require(reference_account['identity'].get('account_window') == request['window'] and
            reference_account['identity']['initial_cash'] == request['execution']['initial_cash'],
            'representative reference cohort or capital differs from the request')
    packet = read_json(verify_ref(provider['config']['packet_ref'], ledger.workspace))
    market = read_json(verify_ref(packet['market_ref'], ledger.workspace))
    item = request.get('experiment', {}).get('item_id', provider['config'].get('item_id'))
    matches = [row for row in market['cohorts'].values() if row['window'] == request['window']]
    require(len(matches) == 1 and item in matches[0]['locked_source_refs'],
            'representative definition lacks its exact market scope')
    require(reference_account['identity']['sources']['locked_valuation_source'] ==
            matches[0]['locked_source_refs'][item]['sha256'],
            'representative reference uses a different definition-scoped source')
    verify_release(plan['source_release'], ledger.workspace, required_paths=runtime_paths(ledger.workspace),
                   entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))
    Guard(provider).install()
    with session.session_scope(ledger):
        return validate_delivery(lambda: prepare(provider, request, ledger.workspace, role='base'),
            root=output, reference_root=reference_root, reference_account=reference_account,
            cost=cost, delay=delay, store=ledger.store,
            computation_files={**runtime_identity(), 'provider': canonical_hash(provider)},
            bindings={'provider': plan['provider_ref'], 'request': request_ref})


def _reference_match(account, window, initial_cash, source_sha):
    identity = account.get('identity', {})
    return (identity.get('account_window') == window and identity.get('initial_cash') == initial_cash and
            identity.get('sources', {}).get('locked_valuation_source') == source_sha)


@observe_machine_operation('batch_representative_template')
def representative_template(ledger, *, run_id, plan_ref, reference_run_id, destination, output,
                            reason, authorization_ref, cohort='continuous', cost=1., delay=1):
    """Write the batch-validate input, Base request, mandate and revision input for a frozen batch.

    The reference account is located instead of chosen by hand. Among the
    validated accounts of the reference task exactly one must pass the checks
    batch-validate applies: the request cohort, its capital and the frozen
    market's definition-scoped valuation source of the Base item.
    """
    from quant_research_signal_runtime import batch_inputs

    plan = read_json(verify_ref(plan_ref, ledger.workspace))
    if plan.get('schema') == 'signal_role_batch_v1':
        from . import role_batch
        return role_batch.representative_template(ledger, run_id=run_id, plan_ref=plan_ref,
            reference_run_id=reference_run_id, destination=destination, output=output, reason=reason,
            authorization_ref=authorization_ref, cohort=cohort, cost=cost, delay=delay)
    require(plan['run_id'] == run_id, 'batch plan belongs to another task')
    body = task(ledger, run_id)
    require(body['status'] == 'active', 'representative inputs need an active task')
    _research_paths(ledger, body, [destination, output])
    root = Path(destination)
    require(not root.exists(), 'representative input directory already exists; keep the earlier attempt')
    provider = read_json(verify_ref(plan['provider_ref'], ledger.workspace))
    require(provider['config']['role'] == 'control', 'representative must use the frozen Base')
    packet = read_json(verify_ref(provider['config']['packet_ref'], ledger.workspace))
    require(cohort in packet['cohorts'], 'unknown cohort for this provider', cohort=cohort)
    window = packet['cohorts'][cohort]
    item = provider['config']['item_id']
    definition = next((row['definition'] for row in packet['specifications']
                       if row['definition']['item_id'] == item), None)
    require(definition is not None, 'frozen Base definition is missing from the provider', item=item)
    market_path = verify_ref(packet['market_ref'], ledger.workspace)
    market = read_json(market_path)
    assembled = read_json(Path(market_path).parent/'result.json')
    require(assembled['market_ref']['sha256'] == packet['market_ref']['sha256'],
            'market assembly result belongs to another market')
    scoped = [row for row in market['cohorts'].values() if row['window'] == window]
    require(len(scoped) == 1 and item in scoped[0]['locked_source_refs'],
            'representative definition lacks its exact market scope', item=item)
    sources = {name: ref['sha256'] for name, ref in scoped[0]['locked_source_refs'].items()}
    state = ledger.status()['state']
    mandate = deepcopy(ledger.mandate(state))
    mandate['benchmarks'][mandate['target']] = provider
    mandate['valuation_policy_refs'].update(assembled['valuation_policy_refs'])
    request = {'lane': mandate['lane'], 'window': window, 'execution': mandate['execution'],
               'constraints': mandate['constraints'], 'mandate': mandate, 'runtime': runtime_identity(),
               'experiment': definition, 'implementation_checks': True, 'require_dependency_modules': True}
    reference_body = task(ledger, reference_run_id)
    require(reference_body.get('validation_ref'), 'reference task has no validation receipt', run_id=reference_run_id)
    receipt = read_json(verify_ref(reference_body['validation_ref'], ledger.workspace))
    accounts = receipt.get('account_refs', [])
    cash = mandate['execution']['initial_cash']
    matches = [account for account in accounts if _reference_match(account, window, cash, sources[item])]
    if len(matches) != 1:
        seen = [{'account_id': account.get('account_id'),
                 'account_window': account.get('identity', {}).get('account_window'),
                 'initial_cash': account.get('identity', {}).get('initial_cash'),
                 'source_matches_items': sorted(name for name, sha in sources.items() if sha ==
                     account.get('identity', {}).get('sources', {}).get('locked_valuation_source'))}
                for account in accounts]
        require(False, 'reference task has no single validated account for this Base cohort and source; '
                'a source matching another item means that item is the reference Base', item=item,
                window=window, matches=len(matches), accounts=seen)
    account = matches[0]
    store = RunStore(root)
    store.freeze('candidate-mandate.json', mandate)
    store.freeze('base-request.json', request)
    validation = {'plan_ref': plan_ref, 'request_ref': reference(root/'base-request.json'), 'output': str(output),
                  'reference_root': account['root'],
                  'reference_account': {key: value for key, value in account.items() if key != 'root'},
                  'cost': cost, 'delay': delay}
    store.freeze('representative-input.json', validation)
    store.freeze('revise-input.json', {'mandate': mandate, 'reason': reason, 'authorization_ref': authorization_ref})
    checked = batch_inputs.check('batch-validate', validation, ledger.workspace)
    require(not checked['errors'], 'generated representative input failed its own check', errors=checked['errors'])
    return {'representative_input': str(root/'representative-input.json'),
            'revise_input': str(root/'revise-input.json'), 'reference_account': account['account_id'],
            'reference_validation_ref': reference_body['validation_ref'], 'item_id': item, 'window': window}


class _FSTABatch:
    """FSTA's binding for the lane-neutral cohort batch (execution skeleton 3b-2).

    The batch stages live in ``quant_research.continuity.cohort_batch``; this names only what
    FSTA freezes: its packet's definitions, the true-Base provider bound to each candidate and
    cohort, the feasibility card and its source observation probe."""

    def __init__(self, ledger, plan, provider, definitions, windows):
        self.ledger, self.plan, self.provider = ledger, plan, provider
        self.definitions, self.windows, self.mandate = definitions, windows, None
        self._units = {}

    def verify(self):
        from quant_research_signal_runtime.release import verify_release, runtime_paths
        return verify_release(self.plan['source_release'], self.ledger.workspace,
                              required_paths=runtime_paths(self.ledger.workspace),
                              entry_file=getattr(sys.modules.get('__main__'), '__file__', ''))

    def _original(self, spec):
        return read_json(verify_ref(spec['plan_ref'], self.ledger.workspace))

    def check_registered(self, key, spec):
        original_plan = self._original(spec)
        original_definitions = {row['item_id']: row for row in original_plan['experiments']}
        require(original_definitions.get(key[0]) == self.definitions[key[0]],
                'registered batch definition differs from requested definition', item=key[0])
        require(original_plan['delivery_contract']['base_provider'] == self.provider,
                'registered batch provider differs from requested provider', item=key[0])

    def completed(self, spec):
        return _completed(spec, self.ledger.workspace)

    def reference(self, path):
        return reference(path)

    def classification(self, key, spec):
        return self._original(spec)['feasibility'][key[0]]['classification']

    def request(self, item, cohort):
        candidate = deepcopy(self.provider)
        candidate['config'].update(item_id=item, role='candidate', cohort=cohort)
        candidate['config'].pop('match_experiment', None)
        mandate = self.mandate
        request = {'lane': LANE, 'window': self.windows[cohort], 'execution': mandate['execution'],
                   'constraints': mandate['constraints'], 'mandate': mandate, 'runtime': runtime_identity(),
                   'experiment': self.definitions[item], 'implementation_checks': True,
                   'require_dependency_modules': True}
        return candidate, request

    def root(self, key, spec):
        return Path(spec['plan_ref']['path']).parent.parent if spec else Path(self.plan['output_root'])/key[0]/key[1]

    def unit(self, key):
        candidate, request = self.request(*key)
        card = read_json(verify_ref(self.plan['feasibility_refs'][key[0]], self.ledger.workspace))
        self._units[key] = (candidate, request, card)
        return {'provider': candidate, 'request': request}, [candidate, request, str(self.ledger.workspace), 'candidate']

    def options(self, key, spec):
        recovery = (self._original(spec) if spec else {}).get('execution_recovery_ref')
        return {'account_cache': self.plan['account_cache'], **({'execution_recovery_ref': recovery} if recovery else {})}

    def prepare(self, key, store):
        import uuid
        candidate, request, card = self._units.pop(key)
        prepared = prepare(candidate, request, self.ledger.workspace, role='candidate')
        observation = source_observation(prepared)
        events = observation['full_history_distinct_nonconstant_source_formations']
        require(card.get('effective_events') in (None, events), 'declared source observation count differs')
        card = {**card, 'effective_events': events}
        # Preparation times vary across retries. Keep each probe as separate evidence.
        store.freeze('probe-'+uuid.uuid4().hex+'.json', observation)
        store.freeze('feasibility.json', card)
        return prepared['adapter'], card


@collection_reuse()
@observe_machine_operation('batch_dispatch')
def run_batch(ledger, *, plan_ref, item_ids=None, dry_run=False):
    """Continue registered native campaigns and preserve their success records.

    ``dry_run`` runs every check up to the dispatch barrier through the actual
    entry, including the frozen release and, with two account processes, the
    worker's own preparation; it computes no account and writes nothing central.
    """
    from . import role_batch
    if read_json(verify_ref(plan_ref, ledger.workspace)).get('schema') == role_batch.SCHEMA:
        return role_batch.run(ledger, plan_ref=plan_ref, item_ids=item_ids, dry_run=dry_run)
    from quant_research.continuity import cohort_batch
    from quant_research_signal_runtime.observation import Guard, observe_process
    from quant_research.adapters import placement
    import uuid

    placed = placement.apply()  # EP-1, recorded with the dispatch result
    plan = read_json(verify_ref(plan_ref, ledger.workspace))
    body = task(ledger, plan['run_id'])
    _research_paths(ledger, body, [plan['output_root'], plan['account_cache']])
    _, windows = period_windows(body, ledger.workspace)
    require(plan['period_plan_ref'] == body['period_plan_ref'], 'batch period identity differs')
    selected = item_ids or plan['item_ids']
    require(selected and len(set(selected)) == len(selected) and set(selected) <= set(plan['item_ids']),
            'unknown or repeated batch selection')
    provider = read_json(verify_ref(plan['provider_ref'], ledger.workspace))
    packet = read_json(verify_ref(provider['config']['packet_ref'], ledger.workspace))
    require(packet['cohorts'] == windows, 'provider lacks the complete frozen cohorts')
    definitions = {entry['definition']['item_id']: entry['definition'] for entry in packet['specifications']}
    require(set(plan['item_ids']) <= set(definitions), 'batch candidate missing from provider')
    matrix = comparisons(body, windows, selected)
    binding = _FSTABatch(ledger, plan, provider, definitions, windows)
    pending, registered = cohort_batch.settle(ledger, body, matrix, binding, dry_run=dry_run)
    if not pending:
        return {'run_id': body['run_id'], 'status': 'completed', 'dispatched_cohorts': 0,
                ('cohorts_to_register' if dry_run else 'registered_cohorts'): registered}
    require(body['status'] == 'active', 'closed task has incomplete batch accounts')
    state = ledger.status()['state']
    ledger._preflight(state)
    mandate = ledger.mandate(state)
    require(mandate['benchmarks'][mandate['target']] == provider, 'batch provider differs from true Base')
    binding.mandate = mandate

    processes = packet['scope'].get('concurrency', 1)
    if dry_run:
        entry = getattr(sys.modules.get('__main__'), '__file__', '')
        verified = binding.verify()
        worker_pid = None
        if processes > 1:
            candidate, request = binding.request(*pending[0])
            with AccountWorkers(processes, [candidate, request, str(ledger.workspace), 'candidate']) as workers:
                worker_pid = workers.check()  # the worker prepared under its own entry and release check
        return {'run_id': body['run_id'], 'status': 'dry_run_ready', 'pending_cohorts': [list(key) for key in pending],
                'cohorts_to_register': registered, 'account_processes': processes, 'worker_ready_pid': worker_pid,
                'entry_file': entry, 'release': verified, 'placement': placed,
                'accounts_computed': 0, 'central_writes': 0}
    guard = Guard(provider)
    guard.install()
    observation_path = Path(plan['output_root'])/'observations'/(uuid.uuid4().hex+'.json')
    with session.session_scope(ledger):
        measured = cohort_batch.dispatch(pending, matrix, binding, processes=processes,
                                         observe=lambda: observe_process(output=observation_path),
                                         budget_bytes=packet['scope']['process_tree_rss_bytes'],
                                         workers=AccountWorkers, campaign=run_campaign)
    return {'run_id': body['run_id'], 'status': 'completed', 'dispatched_cohorts': len(pending),
            'measurement': measured, 'placement': placed, 'old_tools_executions': len(guard.rejected)}


@collection_reuse()
@observe_machine_operation('batch_collect')
def collect_batch(ledger, *, run_id, output, item_ids=None):
    from quant_research_signal_runtime.reporting import (
        collect_comparison, collect_attempt, collect_annual_evidence, collect_current_comparison, current_comparison,
    )

    body = task(ledger, run_id)
    if getattr(ledger, 'store', None):
        from quant_research.core.nas_paths import resolved_nas_unc
        destination = resolved_nas_unc(output)
        archive = resolved_nas_unc(ledger.store.archive_root/'quant_research')
        require(destination is not None and archive is not None, 'metric output must resolve to NAS')
        if destination.is_relative_to(archive/'research'/run_id):
            _verify_task_release(ledger)
        else:
            require(destination.is_relative_to(archive/'tests'), 'metric output leaves research and engineering roots')
    period, windows = period_windows(body, ledger.workspace)
    known = period_items(body, period, ledger.workspace)
    selected = item_ids or known
    require(selected and len(set(selected)) == len(selected) and set(selected) <= set(known),
            'unknown or repeated metric selection')
    rows = comparisons(body, windows, selected)
    result = {'run_id': run_id, 'period_plan_ref': body['period_plan_ref'], 'items': {}, 'prior_attempts': []}
    if body.get('scope') == 'historical_supplement':
        result['unexecuted_cohorts'] = [{'item_id': item, 'cohort': cohort, 'window': windows[cohort]}
                                      for (item, cohort), spec in rows.items() if spec is None]
        rows = {key: spec for key, spec in rows.items() if spec is not None}
        require(rows, 'cannot collect a supplement without registered comparisons')
    started = time.perf_counter()
    current_comparisons = {}
    for (item, cohort), spec in rows.items():
        require(spec is not None, 'cannot collect missing cohort', item=item, cohort=cohort)
        current = current_comparison(body, spec, getattr(ledger, 'store', None), cohort=cohort)
        if current is not None:
            current_comparisons[item, cohort] = current
            metrics = collect_current_comparison(spec, *current, body['service_supersessions'][spec['comparison_id']])
        elif Path(spec['result_path']).is_file():
            metrics = collect_comparison(spec, period, ledger.workspace, cohort=cohort)
        else:
            metrics = collect_attempt(spec, body['deliveries'], period, ledger.workspace)
        result['items'].setdefault(item, {})[cohort] = metrics
    terminal_ids = {spec['comparison_id'] for spec in rows.values()}
    for spec in body.get('comparisons', []):
        if spec.get('item_id') in selected and spec['comparison_id'] not in terminal_ids:
            result['prior_attempts'].append(collect_attempt(spec, body['deliveries'], period, ledger.workspace))
    annual = (collect_annual_evidence(rows, ledger.workspace, current_comparisons=current_comparisons)
              if current_comparisons else collect_annual_evidence(rows, ledger.workspace))
    if annual:
        result['annual_evidence'] = annual
    seconds = time.perf_counter()-started
    path = Path(output)
    reused = path.is_file()
    if reused:
        previous = read_json(path)
        expected = {key: value for key, value in previous.items() if key != 'seconds'}
        # Older collections had no superseded-attempt inventory.
        expected.setdefault('prior_attempts', [])
        require(expected == result, 'saved batch collection differs from current evidence')
        return {'result_ref': reference(path), 'items': len(selected), 'cohorts': len(rows),
                'seconds': seconds, 'reused': True}
    result['seconds'] = seconds
    RunStore(path.parent).freeze(path.name, result)
    return {'result_ref': reference(path), 'items': len(selected), 'cohorts': len(rows),
            'seconds': seconds, 'reused': False}


def _review_delivery_id(entry):
    status = entry.get('status', 'completed')
    require(status in ('completed', 'blocked'), 'invalid review delivery status')
    suffix = ':blocked' if status == 'blocked' else ''
    return entry['comparison_id']+':economic-review'+suffix


@collection_reuse()
@observe_machine_operation('batch_review')
def register_reviews(ledger, *, run_id, input_ref):
    """Register researcher-written analyses through the original economic review API."""
    body = task(ledger, run_id)
    request = read_json(verify_ref(input_ref, ledger.workspace))
    require(request['run_id'] == run_id, 'review input belongs to another task')
    require(request['reviews'] and len({_review_delivery_id(row) for row in request['reviews']}) == len(request['reviews']),
            'review selection must contain distinct comparison statuses')
    registered = {row['item_id']: row for row in body.get('deliveries', [])}
    if any(_review_delivery_id(entry) not in registered for entry in request['reviews']):
        _research_paths(ledger, body, [entry['output'] for entry in request['reviews']])
        _verify_task_release(ledger)
    if request.get('report_path'):
        lines = ['# '+request['title'], '', request['introduction'], '']
        for entry in request['reviews']:
            lines.extend(['## '+entry['label'], ''])
            for field, value in entry['analysis'].items():
                lines.extend(['### '+field, '', value, ''])
            lines.extend(['账户结果 SHA '+entry['result_ref']['sha256'], ''])
        text = '\n'.join(lines)
        report = Path(request['report_path'])
        if report.exists():
            require(report.read_text(encoding='utf-8') == text, 'frozen research report changed')
        else:
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(text, encoding='utf-8')
        for entry in request['reviews']:
            require('report_ref' not in entry, 'choose one explicit report source')
            entry['report_ref'] = reference(report)
    proposals, pending_reviews = [], []
    for entry in request['reviews']:
        identifier = _review_delivery_id(entry)
        status = entry.get('status', 'completed')
        previous = registered.get(identifier)
        if previous:
            require(previous['result_ref'] == entry['result_ref'] and
                    previous['classification'] == entry['classification'] and previous['status'] == status,
                    'reviewed delivery input changed')
            old_review = read_json(verify_ref(previous['economic_review_ref'], ledger.workspace))
            require(old_review['analysis'] == entry['analysis'] and old_review['report_ref'] == entry['report_ref'] and
                    old_review['evidence_refs'] == entry['evidence_refs'],
                    'registered economic review changed')
            continue
        require(body['status'] == 'active', 'completed task cannot acquire new reviews')
        pending_reviews.append({key: entry[key] for key in
            ('comparison_id', 'report_ref', 'analysis', 'evidence_refs', 'output')})
        proposals.append({'item_id': identifier, 'comparison_id': entry['comparison_id'],
                          'classification': entry['classification'], 'status': status,
                          'result_ref': entry['result_ref']})
    if pending_reviews:
        for proposal, review in zip(proposals, session.economic_reviews(ledger, reviews=pending_reviews)):
            proposal['economic_review_ref'] = review
    rows = session.record_deliveries(ledger, deliveries=proposals) if proposals else []
    return {'run_id': run_id, 'registered': len(rows), 'reused': len(request['reviews'])-len(rows)}


@observe_machine_operation('batch_review_template')
def review_template(ledger, *, run_id, collection_ref, output_root, destination, item_ids=None, report_path=None):
    """Write a batch-review draft from registered results; researchers write every analysis section.

    Identities, classifications, result and evidence references come from the
    task and the saved collection. Analysis stays empty, so batch-review rejects
    an unedited draft. Superseded attempts are counted for a separate blocked review.
    """
    from quant_research.adapters.storage import write_json
    from quant_research.continuity.delivery import ANALYSIS_FIELDS

    body = task(ledger, run_id)
    _research_paths(ledger, body, [output_root, destination])
    _, windows = period_windows(body, ledger.workspace)
    collection = read_json(verify_ref(collection_ref, ledger.workspace))
    require(collection['run_id'] == run_id and collection['period_plan_ref'] == body['period_plan_ref'],
            'collection belongs to another task or period plan')
    selected = item_ids or list(collection['items'])
    require(selected and len(set(selected)) == len(selected) and set(selected) <= set(collection['items']),
            'review draft items must be distinct collected items')
    delivered = {row['item_id']: row for row in body.get('deliveries', [])}
    reviews = []
    for (item, cohort), spec in comparisons(body, windows, selected).items():
        if body.get('scope') == 'historical_supplement' and spec is None:
            require({'item_id': item, 'cohort': cohort, 'window': windows[cohort]} in
                    collection.get('unexecuted_cohorts', []),
                    'supplement collection omitted its missing cohort')
            continue
        require(spec is not None and Path(spec['result_path']).is_file(),
                'cannot draft a review for a missing or incomplete cohort', item=item, cohort=cohort)
        metrics = collection['items'][item].get(cohort)
        require(metrics is not None and metrics['comparison_id'] == spec['comparison_id'],
                'collection lacks the registered comparison', item=item, cohort=cohort)
        result_ref = reference(spec['result_path'])
        require(metrics['result_ref'] == result_ref, 'collected result differs from the saved result', item=item, cohort=cohort)
        campaign = delivered.get(spec['comparison_id'])
        require(campaign is not None and campaign['status'] == 'completed' and
                campaign['result_ref']['sha256'] == result_ref['sha256'],
                'register the completed campaign with batch-run before drafting its review', item=item, cohort=cohort)
        reviews.append({'label': f'{item} {cohort}', 'comparison_id': spec['comparison_id'], 'status': 'completed',
                        'classification': campaign['classification'], 'result_ref': result_ref,
                        'analysis': {field: '' for field in ANALYSIS_FIELDS}, 'evidence_refs': [collection_ref],
                        'output': str(Path(output_root)/item/cohort/'economic-review.json'),
                        'facts': review_facts(metrics)})
        annual = collection.get('annual_evidence', {}).get(item)
        if annual:
            reviews[-1]['facts']['annual_primary_evidence'] = {
                'judgment': annual['judgment'], 'deployment_allowed': annual['deployment_allowed'],
                'failed_checks': sorted(k for k, passed in annual['checks'].items() if not passed),
                'qualification': annual['qualification'],
                'comparisons': {role: {variant: {k: row[k] for k in
                    ('weighted', 'sessions', 'worst_annual_drawdown', 'continuous')}
                    for variant, row in variants.items()} for role, variants in annual['comparisons'].items()}}
    draft = {'run_id': run_id, 'reviews': reviews}
    if report_path is not None:
        draft.update(report_path=str(report_path), title='', introduction='')
    path = Path(destination)
    require(not path.exists(), 'review draft already exists; keep the researcher-edited file')
    write_json(path, draft)
    prior = [row for row in collection.get('prior_attempts', []) if row]
    return {'draft_ref': reference(path), 'reviews': len(reviews),
            'sections_to_write': len(reviews)*len(ANALYSIS_FIELDS), 'superseded_attempts': len(prior)}
