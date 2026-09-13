"""Recover effective early definitions and funding, without reading new returns."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import inspect
import json
from pathlib import Path
from types import SimpleNamespace


def file_ref(path):
    path=Path(path).resolve()
    return dict(path=str(path),sha256=sha256(path.read_bytes()).hexdigest())


def read_reference(reference):
    path=Path(reference['path'])
    assert file_ref(path)['sha256']==reference['sha256']
    return json.loads(path.read_text(encoding='utf-8'))


def merge_runtime(base,override):
    merged=deepcopy(base)
    for key,value in override.items():
        merged[key]=merge_runtime(merged[key],value) if isinstance(value,dict) and isinstance(merged.get(key),dict) else deepcopy(value)
    return merged


def effective_native(strategy,params,runtime):
    """Use the actual original command/argument/strategy construction path."""
    from strategies.catalog import load_strategy_class
    from web_api.backtests_modular.command_builder import _build_param_args
    from backtest_runner.config.argparser import create_argument_parser
    from backtest_runner.config.strategy_builder import build_strategy_instance
    from backtest_runner.processing.filter_builder import build_filter_params
    cls=load_strategy_class(strategy)
    argv=_build_param_args(SimpleNamespace(strategy=strategy,params=params,runtime_config=runtime))
    args=create_argument_parser().parse_args(['--strategy',strategy,*argv])
    assert not args.load_params and not args.optimize and not args.allow_short
    configured=build_strategy_instance(cls,args)
    values={name:getattr(configured,name) for name in dir(configured) if not name.startswith('_')
        and isinstance(getattr(configured,name),(bool,int,float,str))}
    values.update(build_filter_params(strategy,args) or {})
    assert all(hasattr(cls,key) for key in values)
    # Values omitted by the real CLI, or defaults that differ from its class,
    # must remain visible instead of silently activating requested-but-unused flags.
    requested=dict(params)
    for section,content in runtime.items():
        if section not in ('validation','cost'):
            assert isinstance(content,dict)
            requested.update(content)
    discrepancies={k:dict(requested=v,effective=values.get(k),supported=hasattr(cls,k))
        for k,v in requested.items() if values.get(k)!=v}
    dependencies={inspect.getfile(c) for c in cls.__mro__ if c.__module__.startswith(('strategies.','backtesting.'))}
    dependencies.update(inspect.getfile(f) for f in [_build_param_args,create_argument_parser,build_strategy_instance,build_filter_params])
    native_root=Path(inspect.getfile(cls)).resolve().parents[1]
    dependencies.add(str(native_root/'strategies/indicators.py'))
    dependencies.update(str(p) for p in (native_root/'strategies/filters').glob('*.py'))
    dependencies.add(str(native_root/'backtesting/_util.py'))
    dependencies.add(str(native_root/'backtest_runner/core/backtest_executor.py'))
    return dict(strategy=strategy,parameters=values,original_requested_params=params,
        original_requested_runtime=runtime,native_cli_argv=argv,
        request_effective_discrepancies=discrepancies,
        native_initial_cash=float(args.cash),native_exclusive_orders=True,
        native_terminal_finalization=True,code_refs=[file_ref(p) for p in sorted(dependencies)],
        code_boundary='Recovered effective configuration, replayed through the hash-bound current native construction path. The original run did not preserve a per-strategy code hash; exact historical source identity remains unverified.')


def compile_definition(definition):
    assert definition['selected'] and definition['category']=='early_equity_proxy_or_pool_backtest'
    request=definition['original_request']
    is_mix=request['backtest_strategy']=='family_mix_portfolio'
    logical='linked_family_mix_run' if is_mix else 'linked_backtest_run'
    references=[r for r in definition['original_refs'] if logical in Path(r['path']).name]
    assert len(references)==1
    body=read_reference(references[0])['body']
    assert body['price_mode']=='adj'
    effective=body['params_effective']
    symbols=definition['symbols']
    assert symbols and len(symbols)==len(set(symbols))
    if is_mix:
        mix=effective['family_mix_config']
        assert mix==request['family_mix_config']
        components=mix['components']
        live_components={c['component_id']:c for c in body['mix_components']}
        assert set(live_components)=={c['component_id'] for c in components}
        specs=[]
        for component in components:
            cid=component['component_id']
            assert component['strategy']==live_components[cid]['strategy']
            assert component['weight']==live_components[cid]['weight']
            runtime=merge_runtime(request.get('backtest_runtime_config') or {},component.get('runtime_config') or {})
            specs.append(dict(component_id=cid,weight=component['weight'],
                **effective_native(component['strategy'],component.get('params') or {},runtime)))
    else:
        assert effective['strategy']==request['backtest_strategy']
        mix=None
        specs=[dict(component_id='single_family',weight=1.,**effective_native(
            effective['strategy'],effective['params'],effective['runtime_config']))]
    assert all(s['weight']>0 for s in specs) and abs(sum(s['weight'] for s in specs)-1)<1e-9
    for spec in specs:
        spec['symbols']=symbols
        spec['subaccount_initial_cash']=100000.*spec['weight']/len(symbols)
        spec['identity']=sha256(json.dumps({k:v for k,v in spec.items() if k!='component_id'},sort_keys=True,separators=(',',':')).encode()).hexdigest()
    policy=mix.get('allocation_policy') if mix else None
    return dict(definition_id=definition['definition_id'],legacy_run_id=definition['legacy_run_id'],
        original_refs=definition['original_refs'],effective_source_ref=references[0],
        initial_cash=100000.,components=specs,allocation_policy=policy,
        requested_config=dict(params=request['backtest_params'],runtime_config=request['backtest_runtime_config']),
        recovered_effective_config=effective,
        effective_config_differs_from_request=(not is_mix and
            (effective['params']!=request['backtest_params'] or effective['runtime_config']!=request['backtest_runtime_config'])),
        funding='Original family fractions, then equal fixed initial currency across original-pool isolated sleeves.',
        status='needs_dynamic_funding_and_source_admission' if policy else 'needs_source_admission',
        mismatches=[dict(component_id=s['component_id'],values=s['request_effective_discrepancies'])
            for s in specs if s['request_effective_discrepancies']],
        historical_code_identity_qualified=False,returns_computed=False)


def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--selection',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    selection_path=Path(args.selection)
    selection=json.loads(selection_path.read_text(encoding='utf-8'))
    chosen=[d for d in selection['definitions'] if d['selected'] and d['category']=='early_equity_proxy_or_pool_backtest']
    records=[];failures=[]
    for d in chosen:
        try:records.append(compile_definition(d))
        except Exception as exc:
            failures.append(dict(definition_id=d['definition_id'],error=type(exc).__name__+': '+str(exc)))
    output=dict(schema='early_native_definition_preparation.v1',selection_ref=file_ref(selection_path),
        tool_ref=file_ref(__file__),selected=len(chosen),records=records,failures=failures,
        status_counts=dict(Counter(r['status'] for r in records)),
        discrepancy_count=sum(bool(r['mismatches']) for r in records),
        source_admitted=False,returns_computed=False,central_research_contract_frozen=False)
    path=Path(args.out);assert not path.exists(),'Preparation output is immutable; choose a new version'
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(output,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    temporary.replace(path)
    print(json.dumps({k:v for k,v in output.items() if k not in ('records','selection_ref','tool_ref')},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
