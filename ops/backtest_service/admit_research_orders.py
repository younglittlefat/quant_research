"""Form a registered study and install its immutable order admission in an engineering release."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research_backtest_service.admission import publish_once
from quant_research_backtest_service.protocol import PlanRegistry, canonical_bytes, parse_json, plan_filename, require

from .form_stock_orders import freeze_projection
from .form_trend_orders import freeze


def reference(path):
    data = path.read_bytes()
    return {'sha256': sha256(data).hexdigest(), 'bytes': len(data)}


def store_for(settings):
    require(settings['environment'] == 'engineering', 'order_admission_needs_engineering_release')
    return CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])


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


def prepare(args):
    source, target, output = (path.resolve() for path in (args.source_release, args.release, args.output))
    settings = parse_json((target / 'installation.json').read_bytes())
    old = parse_json((source / 'installation.json').read_bytes())
    store, original = store_for(settings), store_for(old)
    binary = target / 'qr-backtest.exe'
    require(reference(binary)['sha256'] == settings['build_sha256'], 'installed_order_binary_differs')
    plan = PlanRegistry([], plan_dir=source / 'plans').get(args.trial_id, args.definition_sha256, 'research')
    require(plan['build_sha256'] == old['build_sha256'], 'registered_order_source_build_differs')
    runner, execution = plan['runner'], plan['execution']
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
        subprocess.run([sys.executable,'-s','-B','-m','ops.backtest_service.form_trend_orders',
                        '--plan',source/'plans'/plan_filename(args.trial_id,args.definition_sha256),
                        '--source-release',source,'--rust',binary,'--output',destination,'--trial',args.order_trial],
                       cwd=repo, env=env, check=True)
        strategy = original.resolve(execution['definition_ref']['sha256'])
        market = original.resolve(execution['runtime_ref']['sha256'])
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
        subprocess.run([*argv, source, args.trial_id, args.definition_sha256, destination], check=True)
    elif stock:
        projection = output / 'projected-stock-input.json'
        digest = freeze_projection(plan, original, projection, candidate=args.candidate, cohort=args.cohort)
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
        source_sizes = {ref['sha256']:ref['bytes'] for ref in source_objects(parse_json(market.read_bytes()))}
        files.update(original.resolve_many(source_sizes, expected_sizes=source_sizes).values())
    if runner == 'dividend_search':
        files.add(original.resolve(execution['freeze_ref']['sha256']))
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
    admission_sha = sha256(canonical_bytes(admission)).hexdigest()
    directory = target / 'order-admissions'
    directory.mkdir(exist_ok=True)
    immutable(directory / (admission_sha+'.json'), admission)
    result = destination/'admitted-spec.json'
    immutable(result, {**spec, 'trial_id':args.order_trial, 'use_admitted_inputs':True, 'admission_sha256':admission_sha})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source-release','release','output'):
        parser.add_argument('--'+name, type=Path, required=True)
    for name in ('trial-id','definition-sha256','order-trial'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--candidate', help='Select a complete candidate/Base/control comparison for engineering acceptance')
    parser.add_argument('--cohort', help='Select one active dividend cohort for engineering acceptance')
    print(prepare(parser.parse_args()))


if __name__ == '__main__':
    main()
