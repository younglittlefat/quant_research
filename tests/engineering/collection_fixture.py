"""Freeze an isolated, real FIRE65 performance fixture from historical evidence.

Never writes a research session or central event. Base replay/audit/readback and
exact golden comparison justify the new runtime admission before formal collect.
"""
import argparse
from copy import deepcopy
from pathlib import Path
import time


def main():
    p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,required=True);p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    from quant_research.adapters.storage import read_json, write_json, RunStore
    from quant_research.adapters.placement import apply
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.representative import compare_account_tables
    from quant_research.core.experiment import canonical_hash
    from quant_research.runner import execute_account, account_identity, frame_identity
    from quant_research_signal_runtime import fire_provider
    from quant_research_signal_runtime.provider import reference
    from quant_research_signal_runtime.release import runtime_paths, freeze_release, verify_release
    apply();started=time.perf_counter()
    assert not a.output.exists();a.output.mkdir()
    body=read_json(a.root/'task-frozen.json')
    original=Path(r'\\FNOS\backtesting_archive\quant_research\research\research-selected-history-fire-20261112')
    config=read_json(original/'inputs/batch-ready-declaration.json')['items']['FIRE65-01']['provider_input']
    release=freeze_release(a.workspace, runtime_paths(a.workspace) | set((a.workspace/'src/quant_research_signal_runtime').glob('*.py')) | set((a.workspace/'src/quant_research_signals').glob('*.py')))
    verify_release(release,a.workspace,required_paths=runtime_paths(a.workspace))
    write_json(a.output/'source-release.json',release)
    # Engineering preparation first. No admission claims are carried forward.
    config.pop('execution_admission_ref',None);config['source_release']=release
    engineering=fire_provider.freeze_declaration(config,workspace=a.workspace,destination=a.output/'engineering-provider')['providers']
    specs=[s for s in body['comparisons'] if s.get('item_id')=='FIRE65-01']
    spec=next(s for s in specs if s['window']['start'].startswith('2023'))
    frozen=read_json(Path(spec['plan_ref']['path']).parent.parent/'request.json')
    cohort=next(k for k,v in config['cohorts'].items() if v['window']==spec['window'])
    request=deepcopy(frozen['request']);request['mandate']['purpose']='engineering_fixture'
    provider=engineering[cohort]['base']
    prepared=prepare(provider,request,a.workspace,role='base')
    engine,targets,details=(prepared[k] for k in ('adapter','targets','details'))
    identity=account_identity(engine,targets,details,cost=1.,delay=1,withdrawal=False)
    account_id=canonical_hash(identity);store=RunStore(a.output/'representative');events=RunStore(a.output/'observations')
    _,actual=execute_account(engine,store,events,account_id,identity,targets,details,cost=1.,delay=1,withdrawal=False)
    current,_=store.load_account(account_id,identity,required=True)
    ref=spec['accounts']['deployed:normal'];previous,old_manifest=RunStore(spec['account_root']).load_account(ref['account_id'],ref['identity'],required=True)
    comparison=compare_account_tables(current,previous,account_id=account_id,identity=identity,reference_id=ref['account_id'],reference_identity=ref['identity'])
    write_json(a.output/'representative-comparison.json',{'comparison':comparison,'account':actual,'reference':ref,'targets':frame_identity(targets),'audit':actual['audit']})
    admission={'schema':'signal_fire_execution_admission_v1','admission_kind':'engineering_execution_equivalence','status':'passed','lane':'bank_fire_cashflow','runtime':runtime_identity(),'source_release':release,'provider_sha256':provider['entrypoint']['sha256'],'evidence_refs':[reference(a.output/'representative-comparison.json')],'scope':'one Base exact replay; readonly FIRE65 collection fixture; no research adoption'}
    write_json(a.output/'execution-admission.json',admission)
    config['execution_admission_ref']=reference(a.output/'execution-admission.json')
    formal=fire_provider.freeze_declaration(config,workspace=a.workspace,destination=a.output/'formal-provider')['providers']
    # Preserve the original result and NI identities; only current preparation
    # provenance is rebound in the explicit engineering copy of each request/plan.
    copies=[];mapping=[]
    for s in specs:
        s=deepcopy(s);old_plan=read_json(s['plan_ref']['path']);f=read_json(Path(s['plan_ref']['path']).parent.parent/'request.json')
        cohort=next(k for k,v in config['cohorts'].items() if v['window']==s['window'])
        providers={role:formal[cohort][old['config']['role']] for role,old in f['providers'].items()}
        request=deepcopy(f['request']);target=request['mandate']['target']
        # Existing Base metadata is scientific contract, preserved around new bytes.
        old_base=request['mandate']['benchmarks'][target]
        base={**old_base,**providers[target]};providers[target]=base
        request['mandate']['benchmarks'][target]=base
        request['runtime']=runtime_identity()
        request['mandate_sha256']=canonical_hash(request['mandate'])
        f.update(providers=providers,request=request)
        plan=deepcopy(old_plan);plan['evaluation_inputs']['providers']={role:canonical_hash(v) for role,v in providers.items()}
        plan['evaluation_inputs']['mandate_sha256']=canonical_hash(request['mandate'])
        folder=a.output/'campaign'/cohort;write_json(folder/'request.json',f);write_json(folder/'bank_fire_cashflow/plan.json',plan)
        s['plan_ref']=reference(folder/'bank_fire_cashflow/plan.json');copies.append(s)
        mapping.append({'cohort':cohort,'original_plan':old_plan['evaluation_inputs'],'fixture_plan':plan['evaluation_inputs'],'account_root':s['account_root'],'accounts_unchanged':s['accounts']==next(x['accounts'] for x in specs if x['window']==s['window'])})
    body['comparisons']=copies
    write_json(a.output/'task.json',body);write_json(a.output/'bindings.json',mapping)
    write_json(a.output/'preparation.json',{'seconds':time.perf_counter()-started,'source_release':reference(a.output/'source-release.json'),'central_writes':0,'representative':reference(a.output/'representative-comparison.json')})
    print(a.output)

if __name__=='__main__':main()
