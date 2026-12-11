"""Archive the additional R89 execution inputs and select the nine formed studies."""
import argparse
import json
from pathlib import Path

import pandas as pd

from ops.backtest_service.admit_research_orders import immutable, reference, store_for
from quant_research.adapters.central import CentralStore
from quant_research_backtest_service.daily import daily_release
from quant_research_signals.dynamic_etf import cohort_sessions


def bind(root):
    central = CentralStore()
    service = store_for(json.loads((daily_release()/'installation.json').read_bytes()))
    dest = root/'phase2b-studies'
    dest.mkdir(exist_ok=True)
    paths = {}

    def pin(path):
        ref = reference(path)
        paths[ref['sha256']] = path
        return ref

    def save(name, value):
        path = dest/name
        immutable(path,value)
        return pin(path)

    protocol_ref = pin(root/'protocol-freeze.json')
    protocol = json.loads((root/'protocol-freeze.json').read_bytes())
    assert protocol_ref['sha256'] == '8c90f0233221a5f7e1d466ebe93a9fd624577b16ede4e917857125436199a7a2'
    task = protocol['task_id']
    candidates, controls = protocol['candidate_ids'], protocol['direct_controls']
    passives = [f'{p}-{g}' for p in protocol['passives'] for g in protocol['grids']]
    roles = candidates + controls + passives
    checkpoint = json.loads((root/'r89-formation-checkpoint.json').read_bytes())
    code = {}
    for item in checkpoint['files']:
        path = Path(item['path'])
        if path.name == 'form_cohorts.py' or (path.parent.name in ('quant_research_signals','quant_research_signal_runtime')
                                             and path.name != 'dynamic_etf_market.py'):
            code[path.parent.name+'/'+path.name] = pin(path)
            assert code[path.parent.name+'/'+path.name]['sha256'] == item['sha256']
    for path in (Path('src/quant_research_signal_runtime/dynamic_etf_market.py'),
                 Path('src/quant_research_signal_runtime/dynamic_etf_execution.py'),
                 Path(__file__).with_name('opening_terms.py')):
        code[path.parent.name+'/'+path.name] = pin(path)
    strategy = save('strategy.json',dict(schema='dynamic_etf_formed_trend_v1',candidate_id='R89',
        candidates={c:c for c in candidates}, controls={c:[q] for c,q in zip(candidates,controls)},
        roles={r:r for r in roles}, protocol_ref=protocol_ref,python_sources=code))
    packet = pin(central.resolve(protocol['source_sha256']))
    common = dict(packet=packet,splits=pin(root/'split-rights/events.json'),
                  cash=pin(root/'cash-row-evidence/accepted-original-rows.json'),
                  opening=pin(root/'phase2b-execution-terms/opening.json'),
                  payments=pin(root/'phase2b-cash-supplement/cash-terms.json'),
                  original_split_bundle=pin(root/'split-rights/artifact_bundle.json'),
                  original_cash_bundle=pin(root/'cash-row-evidence/artifact_bundle.json'),
                  cash_supplement=pin(root/'phase2b-cash-supplement/artifact_bundle.json'),
                  sse=pin(root/'phase2b-opening-sources/artifact_bundle.json'),
                  sz=pin(root/'sz-notice-bundle.zip'),
                  post_split_cash=[dict(symbol='159922.SZ',ex_date='20241202',
                                        basis=dict(ratio='2.5',rounding='ceil'))])
    target_manifest = pin(root/'formation-targets/artifact_bundle.json')
    studies = {}
    for cohort, dates in cohort_sessions(pd.read_parquet(root/'close.parquet',columns=[]).index).items():
        frozen = pin(root/'formation-targets'/(cohort+'.json'))
        fresh = pin(root/'phase2b-formation/formation-targets'/(cohort+'.json'))
        assert fresh == frozen
        market = save(cohort+'-market.json',dict(**common,sessions=dates.strftime('%Y-%m-%d').tolist()))
        formation = save(cohort+'-targets.json',dict(targets=frozen,target_manifest=target_manifest))
        matrix = [dict(role=r,cohort=cohort,scenario=s) for r in roles for s in ('normal','cost','delay')]
        execution = dict(schema='trend_round_v1',cohort=cohort,candidate='R89',runtime_ref=market,
                         definition_ref=strategy,initial_cash=100000,cost_policy='trend_live_daily_20261204',
                         opening_policy='trend_observed_open_v1')
        studies[cohort] = save(cohort+'-study.json',dict(schema='qr-formed-research-study-v1',task_id=task,
              lane='trend_following',formation_contract='trend_round',matrix_ref=save(cohort+'-matrix.json',matrix),
              strategy_ref=strategy,market_ref=market,formation_ref=formation,accounts=matrix,
              candidate_roles=candidates,base_roles=passives,control_roles=controls,source_execution=execution))
    index = save('studies.json',studies)
    for store in (central,service):
        objects = [store.stage_object(path,digest) for digest,path in paths.items()]
        store.register_objects(objects)
        sizes = {r['sha256']:r['byte_size'] for r in objects}
        store.resolve_many(sizes,expected_sizes=sizes)
    print(index,studies,flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    bind(parser.parse_args().root)
