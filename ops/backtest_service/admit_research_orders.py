"""Form a registered study and install its immutable order admission in an engineering release."""
import argparse
import json
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research_backtest_service.admission import publish_once
from quant_research_backtest_service.protocol import PlanRegistry, canonical_bytes, parse_json, plan_filename, require, token

from quant_research.adapters.order_timing import task_timer, stage
from quant_research.adapters.storage import ResearchTiming

from .form_stock_orders import freeze_projection
from .form_trend_orders import freeze


def reference(path):
    data = path.read_bytes()
    return {'sha256': sha256(data).hexdigest(), 'bytes': len(data)}


def store_for(settings):
    require(settings['environment'] == 'engineering', 'order_admission_needs_engineering_release')
    return CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])


def archive_order_inputs(store, files, *, io_workers=1):
    """Register the consumed files and read back each distinct digest and size."""
    if io_workers > 1:
        refs = [{"path": str(p.resolve(strict=True)), "sha256": digest} for p, digest in files.items()]
        store.archive_evidence(refs, Path.cwd(), io_workers=io_workers)
    else:
        objects = [store.stage_object(path, digest) for path, digest in files.items()]
        store.register_objects(objects)
        sizes = {r["sha256"]: r["byte_size"] for r in objects}
        store.resolve_many(sizes, expected_sizes=sizes)


def immutable(path, value):
    publish_once(path, canonical_bytes(value))


def source_objects(value):
    """CAS references in the registered runtime, including optional market extensions."""
    if isinstance(value, dict):
        if set(value) == {'sha256', 'bytes'}:
            yield value
        else:
            for child in value.values():
                yield from source_objects(child)
    elif isinstance(value, list):
        for child in value:
            yield from source_objects(child)


def trend_sources(store, runtime):
    refs = list(source_objects(runtime))
    registry = runtime.get('trend_attribution', {}).get('registry_ref')
    if registry is not None:
        path = store.resolve_many([registry['sha256']], expected_sizes={registry['sha256']:registry['bytes']})[registry['sha256']]
        # The frozen registry identifies its source history. The original reader
        # opens the label table itself when reconstructing episode attribution.
        manifest = parse_json(path.read_bytes())
        if 'labels_ref' in manifest:
            refs.append(manifest['labels_ref'])
    sizes = {ref['sha256']: ref['bytes'] for ref in refs}
    return store.resolve_many(sizes, expected_sizes=sizes)


def publish_spec(release, output, admission, rows):
    digest = sha256(canonical_bytes(admission)).hexdigest()
    directory = release / 'order-admissions'
    directory.mkdir(exist_ok=True)
    immutable(directory / (digest + '.json'), admission)
    result = output / 'admitted-spec.json'
    immutable(result, {k: admission[k] for k in ('trial_id', 'task_id', 'lane')} |
              {'accounts': rows, 'use_admitted_inputs': True, 'admission_sha256': digest})
    return result


def prepare(args, *, timer=None, store=None, stock_report_passives=False):
    mark = ResearchTiming.mark()
    require(token(args.order_trial), 'invalid_order_trial_id')
    source, target, output = (path.resolve() for path in (args.source_release, args.release, args.output))
    settings = parse_json((target / 'installation.json').read_bytes())
    old = parse_json((source / 'installation.json').read_bytes())
    store = store if store is not None else store_for(settings)
    original = store if target == source else store_for(old)
    binary = target / 'qr-backtest.exe'
    require(reference(binary)['sha256'] == settings['build_sha256'], 'installed_order_binary_differs')
    formed_study = getattr(args, 'formed_study_sha256', None)
    if formed_study is not None:
        from .formed_research_orders import external_study
        require(not (args.trial_id or args.definition_sha256 or args.candidate or args.cohort),
                'formed_study_selects_its_own_matrix')
        study, proof_ref, cutoff, rows = external_study(original, store, formed_study, output / 'formation', binary, trial=args.order_trial, observed_start=mark, timer=timer,
                                                       **({"stock_report_passives": True} if stock_report_passives else {}))
        admission = {k: study[k] for k in ('formation_contract', 'task_id', 'lane', 'strategy_ref', 'market_ref', 'accounts')}
        if 'source_execution' in study:
            admission['source_execution'] = study['source_execution']
        admission.update(schema='qr-research-order-admission-v2', trial_id=args.order_trial, principal='research',
                         build_sha256=settings['build_sha256'], formation_ref=proof_ref,
                         clock=dict(information_cutoff=cutoff, execution_phase='open', timezone='Asia/Shanghai'))
        return publish_spec(target, output / 'formation', admission, rows)
    require(args.trial_id and args.definition_sha256, 'registered_trial_and_definition_required')
    plan = PlanRegistry([], plan_dir=source / 'plans').get(args.trial_id, args.definition_sha256, 'research')
    require(plan['build_sha256'] == old['build_sha256'], 'registered_order_source_build_differs')
    timer = task_timer(plan['task_id'], plan['lane'], args.order_trial)
    with stage(timer, 'order_form', observed_start=mark):
        return _form_registered(args, plan, source, target, output, binary, settings, original, store, timer)


def _form_registered(args, plan, source, target, output, binary, settings, original, store, timer):
    runner, execution = plan['runner'], plan['execution']
    if runner == "trend_stock_round_v1":
        from .formed_research_orders import external_study
        study, proof, cutoff, rows = external_study(original,store,execution["formed_study_ref"]["sha256"],
            output/"formation",binary,trial=args.order_trial,timer=timer)
        require(study["task_id"]==plan["task_id"] and study["lane"]==plan["lane"] and
                study["formation_contract"]==runner and rows and
                [{k:r[k] for k in ("role","cohort","scenario")} for r in rows]==plan["accounts"],
                "registered_stock_study_matrix_differs")
        admission={k:study[k] for k in ("formation_contract","task_id","lane","strategy_ref","market_ref","accounts","source_execution")}
        admission.update(schema="qr-research-order-admission-v2",trial_id=args.order_trial,principal="research",
            build_sha256=settings["build_sha256"],formation_ref=proof,clock=dict(information_cutoff=cutoff,
            execution_phase="open",timezone="Asia/Shanghai"))
        return publish_spec(target,output/"formation",admission,rows)
    destination = output / 'formation'
    output.mkdir(parents=True, exist_ok=False)
    argv = [binary]
    stock = runner in ('fire_historical_cost', 'dividend_search')
    if runner != 'dividend_search' and (args.candidate or args.cohort):
        raise ValueError('A role or cohort subset requires an active dividend study')
    if runner == 'trend_round':
        source_tree = source / 'src'
        require(source_tree.is_dir(), 'registered_trend_formation_source_unavailable')
        repo = Path(__file__).resolve().parents[2]
        env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(source_tree),str(repo))), PYTHONDONTWRITEBYTECODE='1')
        if timer:
            env['QR_RESEARCH_CONTEXT'] = json.dumps(timer.context)
        strategy = original.resolve(execution['definition_ref']['sha256'])
        market = original.resolve(execution['runtime_ref']['sha256'])
        runtime_sources = trend_sources(original, parse_json(market.read_bytes()))
        subprocess.run([sys.executable,'-s','-B','-m','ops.backtest_service.form_trend_orders',
                        '--plan',source/'plans'/plan_filename(args.trial_id,args.definition_sha256),
                        '--source-release',source,'--rust',binary,'--output',destination,'--trial',args.order_trial],
                       cwd=repo, env=env, check=True)
    elif runner in ('aer_reconstruction','dividend_core_satellite'):
        if runner == 'aer_reconstruction':
            argv += ['form-aer-orders']
            strategy = Path(execution['formation_ref']['path'])
            market = Path(execution['market_plan_ref']['path'])
            for path, ref in ((strategy, execution['formation_ref']), (market, execution['market_plan_ref'])):
                require(reference(path)['sha256'] == ref['sha256'], 'registered_order_source_changed')
        else:
            argv += ['form-dividend-core-orders']
            strategy = original.resolve(execution['definition_ref']['sha256'])
            market = output / 'market.json'
            freeze(market, execution['sources'])
        with stage(timer, 'order_native_formation'):
            subprocess.run([*argv, source, args.trial_id, args.definition_sha256, destination], check=True)
    elif stock:
        projection = output / 'projected-stock-input.json'
        with stage(timer, 'order_signals'):
            digest = freeze_projection(plan, original, projection, candidate=args.candidate, cohort=args.cohort)
        with stage(timer, 'order_native_formation'):
            subprocess.run([*argv,'form-stock-orders',projection,digest,destination], check=True)
        market = output / 'market.json'
        if runner == 'dividend_search':
            strategy = original.resolve(execution['definition_ref']['sha256'])
            freeze(market, {k: execution[k] for k in ('input_zip_sha256','packet_sha256')})
        else:
            from quant_research.continuity.contracts import verify_ref
            from quant_research_backtest_service.historical_replay import _catalog_execution
            from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
            with historical_catalog_scope(_catalog_execution(execution)):
                strategy = verify_ref(execution['independent_signal_source_ref'], Path(execution['workspace']))
            freeze(market, {k: execution[k] for k in ('plan_ref','archive_catalog_ref')})
    else:
        raise ValueError(f'Unsupported order formation contract {runner}')

    spec = parse_json((destination/'spec.json').read_bytes())
    bindings = parse_json((destination/'bindings.json').read_bytes())
    proof = destination/'formation.json'
    inputs = {destination / row['input_file'] for row in spec['accounts']}
    cutoffs = []
    for path in inputs:
        data = parse_json(path.read_bytes())
        cutoffs.append(data['account']['sessions'][-1])
    files = {strategy,market,proof,*inputs,*destination.rglob('*.parquet')}
    if runner == 'trend_round':
        files.update(runtime_sources.values())
    if runner == 'dividend_search':
        files.add(original.resolve(execution['freeze_ref']['sha256']))
    with stage(timer, 'order_input_archive'):
        objects = [store.stage_object(path, reference(path)['sha256']) for path in files]
        store.register_objects(objects)
        sizes = {ref['sha256']: ref['byte_size'] for ref in objects}
        store.resolve_many(sizes, expected_sizes=sizes)
    admission = dict(schema='qr-research-order-admission-v2', formation_contract=runner, trial_id=args.order_trial,
                     task_id=plan['task_id'], lane=plan['lane'], principal='research', build_sha256=settings['build_sha256'],
                     strategy_ref=reference(strategy), market_ref=reference(market), formation_ref=reference(proof),
                     accounts=bindings, clock=dict(information_cutoff=max(cutoffs),execution_phase='open',timezone='Asia/Shanghai'))
    if runner in ('trend_round','dividend_search'):
        admission['source_execution'] = execution
    return publish_spec(target, destination, admission, spec['accounts'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .routing import daily_release
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-release', type=Path, help='Installation holding the frozen input (default: target)')
    parser.add_argument('--release', type=Path, help='Target installation (default: daily four-lane Rust service)')
    parser.add_argument('--trial-id')
    parser.add_argument('--definition-sha256')
    parser.add_argument('--formed-study-sha256', help='Operator-selected CAS declaration of a new study with preformed orders')
    parser.add_argument('--order-trial', required=True)
    parser.add_argument('--candidate', help='Select a complete candidate/Base/control comparison for engineering acceptance')
    parser.add_argument('--cohort', help='Select one active dividend cohort for engineering acceptance')
    args = parser.parse_args()
    if args.release is None:
        args.release = daily_release()
    if args.source_release is None:
        args.source_release = args.release
    print(prepare(args))


if __name__ == '__main__':
    main()
