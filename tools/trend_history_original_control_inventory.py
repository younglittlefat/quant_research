"""Inventory and restore explicitly named controls from original target CSVs."""
from collections import defaultdict
from pathlib import Path
import re
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_targets import save_policy

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'


def main():
    started=time.perf_counter();folder=OUT/'input-preparation-final/original-control-inventory-v1'
    require(not folder.exists(),'Original control inventory already exists');folder.mkdir()
    shutil.copyfile(__file__,folder/Path(__file__).name)
    pointer=read_json(OUT/'corrected-admission37-latest.json');gate=read_json(verify_ref(pointer['admission_ref'],ROOT))
    selection=read_json(verify_ref(gate['selection_ref'],ROOT))
    primary=read_json(verify_ref(gate['policy_manifest_ref'],ROOT))
    parents={r['definition_id']:r for r in primary['records'] if r['role']=='candidate'}
    groups=defaultdict(list)
    for item in selection['definitions']:
        if item['selected'] and item['category']=='frozen_etf_target_policy':groups[item['legacy_run_id']].append(item)
    records=[];blocked=[];runs=[]
    for run,items in groups.items():
        sources=[d['local_ref'] for d in items[0]['target_documents'] if d['logical_name']=='artifact_paths/target_positions' and d['status']=='restored']
        if not sources:
            blocked.extend(dict(definition_id=d['definition_id'],reason='original_run_target_table_not_restored',evidence_refs=d['original_refs']) for d in items)
            continue
        require(len(sources)==1,'Ambiguous original target table');source_ref=sources[0]
        frame=pd.read_csv(verify_ref(source_ref,ROOT),float_precision='round_trip');frame.formation_date=pd.to_datetime(frame.formation_date)
        all_names=set(frame.item_id.astype(str));selected={i['definition_id'] for i in items};unmapped=[];run_records=[]
        patterns={d:re.compile(r'(?<![A-Za-z0-9])'+re.escape(d)+r'(?![A-Za-z0-9])') for d in selected}
        for name,part in frame.groupby('item_id',sort=False):
            if name in selected or str(name).endswith('-frozen-reference') or name=='CleanRoomBaseV1-comparable-score-replay':continue
            matches=[d for d,p in patterns.items() if p.search(str(name))]
            if len(matches)!=1:
                unmapped.append(dict(original_policy_id=name,possible_parents=matches));continue
            parent=matches[0]
            if parent not in parents:
                blocked.append(dict(definition_id=parent,control_id=name,reason='parent_execution_policy_not_in37_admission',evidence_refs=[source_ref]));continue
            policy=parents[parent];symbols=part.ts_code.drop_duplicates().tolist()
            require(not part.duplicated(['formation_date','ts_code']).any(),'Duplicate original control target')
            weights=part.pivot(index='formation_date',columns='ts_code',values='target_weight').reindex(columns=symbols).sort_index()
            original_parent=pd.read_parquet(verify_ref(policy['targets_ref'],ROOT)).set_index('formation_date')
            if symbols!=policy['execution_policy']['symbol_order'] or not weights.index.equals(original_parent.index):
                blocked.append(dict(definition_id=parent,control_id=name,reason='control_symbol_order_or_formation_grid_differs_from_parent_requires_separate_execution_review',
                    evidence_refs=[source_ref,policy['targets_ref']]));continue
            row=save_policy(folder,str(name),weights,symbols,[source_ref,*policy['source_refs']],role='control',parent=parent)
            require(row['execution_policy']==policy['execution_policy'],'Control execution policy differs from parent')
            row['restoration_basis']='Exact named original control rows from the same archived target table, preserving original control symbol order and formation grid. No source-score regeneration or candidate outcome lookup.'
            row['parent_policy_ref']=policy['targets_ref'];records.append(row);run_records.append(str(name))
        runs.append(dict(legacy_run_id=run,source_ref=source_ref,selected_definitions=sorted(selected),
            restored_named_controls=run_records,unmapped_original_policy_names=unmapped))
        print(dict(run=run,controls=len(run_records),unmapped=len(unmapped)),flush=True)
    per_definition=[]
    for items in groups.values():
        for item in items:
            did=item['definition_id'];controls=[r for r in records if r['parent']==did]
            per_definition.append(dict(definition_id=did,restored_named_controls=[r['definition_id'] for r in controls],
                status='original_named_controls_prepared_not_execution_admitted' if controls else 'original_additional_controls_not_established_by_this_target_table_inventory',
                explicit_blocks=[b for b in blocked if b['definition_id']==did]))
    write_json(folder/'inventory.json',dict(status='original_named_control_targets_prepared_not_admitted',records=records,definitions=per_definition,
        runs=runs,blocked=blocked,selection_ref=gate['selection_ref'],source_admission_ref=pointer['admission_ref'],
        primary_manifest_ref=gate['policy_manifest_ref'],code_refs=[ref(folder/Path(__file__).name),ref(ROOT/'tools/trend_history_targets.py')],
        counts=dict(definitions=len(per_definition),definitions_with_named_controls=sum(bool(r['restored_named_controls']) for r in per_definition),
            named_controls=len(records),unique_policies=len({r['policy_hash'] for r in records})),seconds=time.perf_counter()-started,
        mysql_queries=0,provider_calls=0,candidate_returns_computed=0,
        boundary='This bounded target-table inventory does not establish that unmapped policies are irrelevant or that missing named controls never existed. Batch40 funded candidate/base/equal-gross results remain unchanged. A separately registered research control supplement must bind these exact targets, source and completed parent accounts before any control execution; it cannot re-evaluate candidates or reset the ledger.'))
    print(dict(definitions=len(per_definition),named_controls=len(records)),flush=True)


if __name__=='__main__':main()
