"""Recover original route inputs and test their clocks; no account execution."""
from pathlib import Path
import argparse
import json
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref


def clock_fixture(features):
    calendar=pd.bdate_range('2020-01-01',periods=12)
    formations=calendar[[0,5,10]]
    symbols=[f'S{i:02}' for i in range(20)]
    opening=pd.DataFrame(100.,index=calendar,columns=symbols)
    closing=pd.DataFrame(100.,index=calendar,columns=symbols)
    baseline=features._shortfall_choices(opening,closing,formations,calendar)
    # Same-formation later symbols must not learn an earlier symbol's next close.
    shocked=closing.copy();shocked.loc[calendar[6],symbols[0]]=10000.
    changed=features._shortfall_choices(opening,shocked,formations,calendar)
    differences={}
    for name,left,right in zip(['mean_routes','q90_routes'],baseline,changed):
        differences[name]=[dict(formation=str(k[0].date()),symbol=k[1],side=k[2],before=left[k],after=right[k])
            for k in left if k[0]==formations[1] and left[k]!=right[k]]
    assert differences['mean_routes'],'clock fixture no longer reproduces the inspected original defect'
    return dict(purpose='synthetic clock-only check; no market return or candidate account',
        shock_date=str(calendar[6].date()),shock_symbol=symbols[0],decision_date=str(formations[1].date()),
        changed_same_formation_routes=differences,
        defect='Native shared shortfall history appends each symbol next-session outcomes before selecting routes for later symbols in the same formation.')


def main():
    from scripts.research.trend_following import trend_iter29_execution_routing_features as features
    from scripts.research.trend_following import trend_iter29_execution_routing_engine as engine
    parser=argparse.ArgumentParser()
    parser.add_argument('--selection',required=True)
    parser.add_argument('--extension',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args();started=time.perf_counter()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    selection=json.loads(Path(args.selection).read_text(encoding='utf-8'))
    definitions=[d for d in selection['definitions'] if d['selected'] and d['category']=='native_execution_routing']
    assert len(definitions)==15
    reference=definitions[0]['target_documents'][0]['local_ref']
    assert all(d['target_documents'][0]['local_ref']==reference for d in definitions)
    assert file_ref(reference['path'])==reference
    original=pd.read_csv(reference['path'],float_precision='round_trip')
    original.formation_date=pd.to_datetime(original.formation_date)
    extension=json.loads(Path(args.extension).read_text(encoding='utf-8'))
    for key in ['old_input_ref','new_input_ref']:
        assert file_ref(extension[key]['path'])==extension[key]
    old=pd.read_pickle(extension['old_input_ref']['path']);new=pd.read_pickle(extension['new_input_ref']['path'])
    parent=original.query("item_id == 'I09-A01-frozen-reference'").pivot(index='formation_date',columns='ts_code',values='target_weight')
    parent=parent.reindex(columns=old['symbols'])
    for definition in definitions:
        candidate=original[original.item_id==definition['definition_id']].pivot(index='formation_date',columns='ts_code',values='target_weight')
        pd.testing.assert_frame_equal(candidate.reindex(columns=old['symbols']),parent,check_exact=True)
    assert not parent.isna().any().any()
    old_context=features.build_feature_context(old,parent.index)
    locations=new['calendar'].get_indexer(parent.index)
    assert (locations>=0).all() and len(set(locations%5))==1
    formations=new['calendar'][locations[0]:-1:5]
    assert formations[formations<=parent.index[-1]].equals(parent.index)
    new_context=features.build_feature_context(new,formations)
    historical_checks={}
    for name,value in old_context.items():
        if isinstance(value,pd.DataFrame):
            candidate=new_context[name].reindex(index=value.index,columns=value.columns)
            pd.testing.assert_frame_equal(value,candidate,check_exact=True)
            historical_checks[name]=dict(cells=value.size,different_cells=0)
        elif isinstance(value,dict):
            assert all(new_context[name][k]==v for k,v in value.items())
            historical_checks[name]=dict(keys=len(value),different_values=0)
    pd.to_pickle(old_context,root/'original-context.pkl')
    pd.to_pickle(new_context,root/'extended-context.pkl')
    parent.reset_index().to_parquet(root/'original-parent-targets.parquet',index=False)
    result=dict(status='prepared_not_admitted',definition_ids=[d['definition_id'] for d in definitions],
        old_input_ref=extension['old_input_ref'],extended_input_ref=extension['new_input_ref'],
        original_target_document_ref=reference,original_parent_targets_ref=file_ref(root/'original-parent-targets.parquet'),
        original_context_ref=file_ref(root/'original-context.pkl'),extended_context_ref=file_ref(root/'extended-context.pkl'),
        historical_context_checks=historical_checks,original_target_formations=len(parent),
        extended_context_formations=len(formations),original_candidate_parent_equal_cells=parent.size*len(definitions),
        code_refs=[file_ref(__file__),file_ref(features.__file__),file_ref(engine.__file__)],
        clock_fixture=clock_fixture(features),candidate_returns_computed=0,provider_api_calls=0,
        seconds=time.perf_counter()-started,
        boundary='All15 original candidates share exact parent intentions but differ in child-order routes. Extended route context does not supply extended I09 parent intentions; recent candidate targets remain pending constituent/event source recovery. Existing historical source cache revision boundary, same-formation cross-symbol next-session leakage in adaptive shortfall routes, daily-bar intraday fill ambiguity and official corporate-action corrections remain explicit.')
    (root/'preparation.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(status=result['status'],definitions=len(definitions),
        original_target_formations=len(parent),extended_context_formations=len(formations),
        exact_parent_cells=result['original_candidate_parent_equal_cells'],
        clock_changed_routes={k:len(v) for k,v in result['clock_fixture']['changed_same_formation_routes'].items()},
        seconds=result['seconds']),indent=2))


if __name__=='__main__':main()
