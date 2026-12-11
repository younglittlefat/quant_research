"""Bind the explicitly requested benchmark extensions and diagnostic accounts to R89."""
import argparse
import json
from pathlib import Path

from ops.backtest_service.admit_research_orders import immutable, reference, store_for
from quant_research.adapters.central import CentralStore
from quant_research_backtest_service.daily import daily_release


def prepare(root, purpose, cohort):
    main=root/'phase2b-studies'
    dest=root/'phase2b-companions'/purpose/cohort
    dest.mkdir(parents=True,exist_ok=True)
    files={}
    def ref(path):
        result=reference(path)
        files[result['sha256']]=path
        return result
    def save(name,value):
        path=dest/(name+'.json')
        immutable(path,value)
        return ref(path)
    def read(path):
        return json.loads(path.read_bytes())
    parent=read(main/(cohort+'-study.json'))
    market=read(main/(cohort+'-market.json'))
    parent_targets=read(root/'formation-targets'/(cohort+'.json'))
    extra={}
    if purpose=='incumbent_extension':
        inputs=root/'phase2b-incumbents'
        historic='continuous' if cohort=='continuous_2020' else cohort
        candidates=['t43']
        bases=['family_mix']
        controls={'t43':['cash']}
        grids=dict(t43=read(inputs/(historic+'-t43.json')),cash={},family_mix={})
        extra.update(native_config_ref=ref(inputs/'family-mix.json'),native_market_ref=ref(inputs/'family-mix-signal-market.parquet'),
                     historical_receipt=ref(root/('phase2b-incumbent-verified-'+historic+'.json')))
        market['empty_account_quote_symbol']='510300.SH'
    else:
        inputs=root/('phase2b-neighborhood' if purpose=='parameter_neighborhood' else 'phase2b-exclusion')
        grids=read(inputs/'continuous_2020.json')
        candidates=list(grids)
        bases=['Passive-Top20-Liq-5']
        controls={role:[role[:7]] for role in candidates}
        grids.update({role:parent_targets[role] for role in set(bases)|{p[0] for p in controls.values()}})
        extra['variants_ref']=ref(inputs/'declaration.json')
        extra['parent_targets_ref']=ref(root/'formation-targets'/(cohort+'.json'))
    parent_protocol=read(root/'protocol-freeze.json')
    protocol=save('protocol',dict(purpose=purpose,task_id=parent['task_id'],source_sha256=parent_protocol['source_sha256'],
                                  parent_protocol_ref=ref(root/'protocol-freeze.json'),candidate_ids=candidates,
                                  base_roles=bases,controls=controls,**extra))
    candidate_map={r:r for r in candidates}
    strategy=save('strategy',dict(schema='dynamic_etf_formed_trend_v1',candidate_id=purpose,roles={r:r for r in grids},
                                  candidates=candidate_map,controls=controls,protocol_ref=protocol,
                                  parent_strategy_ref=parent['strategy_ref'],
                                  source_code=ref(Path(__file__).with_name('incumbent_inputs.py' if purpose=='incumbent_extension'
                                                                          else 'neighborhood.py' if purpose=='parameter_neighborhood' else 'event_exclusion.py'))))
    frozen=save('target-grid',grids)
    inventory=save('target-manifest',dict(files={cohort+'.json':dict(sha256=frozen['sha256'],byte_size=frozen['bytes'])}))
    formation=save('formation',dict(targets=frozen,target_manifest=inventory))
    runtime=save('market',market)
    rows=[dict(role=r,cohort=cohort,scenario=s) for r in grids for s in ('normal','cost','delay')]
    study=save('study',dict(**{k:parent[k] for k in ('schema','task_id','lane','formation_contract')},
                           accounts=rows,matrix_ref=save('matrix',rows),candidate_roles=candidates,base_roles=bases,
                           control_roles=sorted({r for peers in controls.values() for r in peers}),
                           strategy_ref=strategy,market_ref=runtime,formation_ref=formation,
                           source_execution=dict(parent['source_execution'],candidate=purpose,definition_ref=strategy,runtime_ref=runtime)))
    for store in (CentralStore(),store_for(read(daily_release()/'installation.json'))):
        items=[store.stage_object(path,digest) for digest,path in files.items()]
        store.register_objects(items)
        sizes={x['sha256']:x['byte_size'] for x in items}
        store.resolve_many(sizes,expected_sizes=sizes)
    print(purpose,cohort,study,flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('purpose',choices=('incumbent_extension','parameter_neighborhood','event_exclusion'))
    cli.add_argument('cohort')
    args=cli.parse_args()
    prepare(args.root,args.purpose,args.cohort)
