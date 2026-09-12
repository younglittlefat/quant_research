"""Bind reconstructed original controls to passing candidate anchors and contracts."""
from pathlib import Path
import re
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_extended_event_targets import target_frame
from trend_history_targets import save_policy

ROOT=Path(__file__).resolve().parents[1]
PREP=ROOT/'artifacts/trend-history-capital-v1/input-preparation-final'
PREFIXES=['mapped-feature-formula-prefix-v1/I14',*[f'mapped-feature-formula-prefix-v2/I{i}' for i in range(15,19)],
    'mapped-feature-formula-prefix-v3/I19',*[f'macro-event-option-formula-prefix-v1/I{i}' for i in [21,23,24,32]],
    'mapped-feature-formula-prefix-v5/I22','constituent-formula-prefix-v1/I34',
    'constituent-formula-prefix-v2/I35','constituent-formula-prefix-v2/I36']


def main():
    started=time.perf_counter();folder=PREP/'original-control-reconstruction-v2'
    require(not folder.exists(),'Original control reconstruction already exists');folder.mkdir()
    shutil.copyfile(__file__,folder/Path(__file__).name)
    prior_ref=ref(PREP/'original-control-inventory-v1/inventory.json');prior=read_json(verify_ref(prior_ref,ROOT))
    manifest=read_json(verify_ref(prior['primary_manifest_ref'],ROOT))
    parents={r['definition_id']:r for r in manifest['records'] if r['role']=='candidate'}
    records={(r['parent'],r['definition_id']):r for r in prior['records']};blocked=[];sources=[]
    def add(did,name,target_ref,proof_ref,anchor_difference,control_difference=None):
        if (did,name) in records:return
        if anchor_difference>1e-10 or (control_difference is not None and control_difference>1e-10):
            blocked.append(dict(definition_id=did,control_id=name,reason='original_candidate_or_control_prefix_difference',
                candidate_difference=anchor_difference,control_difference=control_difference,proof_ref=proof_ref));return
        parent=parents[did];execution_refs=[r for r in parent['source_refs'] if r['path'].endswith('execution_contract.json.envelope.json')]
        require(len(execution_refs)==1,'Original execution contract ambiguous')
        execution_ref=execution_refs[0];execution=read_json(verify_ref(execution_ref,ROOT))['body']
        hashes=execution.get('child_contract_hashes')
        if hashes is not None:
            if not hashes.get(did) or hashes.get(name)!=hashes[did]:
                blocked.append(dict(definition_id=did,control_id=name,reason='same_original_execution_child_contract_not_proved',execution_contract_ref=execution_ref));return
        else:
            require(execution['execution_clock']=='next_open' and execution['lot_policy']=='100_share_round_lot_min_order_1000',
                'Accounting original execution policy differs')
        frame=target_frame(target_ref);original_parent=target_frame(parent['targets_ref'])
        require(set(frame.columns)==set(original_parent.columns),'Original control pool differs')
        require(frame.index.equals(original_parent.index),'Original control formation grid differs')
        # The old input pool order and same original execution contract apply
        # to both policies. Column reindexing preserves every named cell.
        symbols=parent['execution_policy']['symbol_order'];weights=frame.reindex(columns=symbols)
        require(np.array_equal(weights.reindex(columns=frame.columns).to_numpy(),frame.to_numpy()),'Column permutation changed weights')
        row=save_policy(folder,name,weights,symbols,[target_ref,proof_ref,execution_ref,*parent['source_refs']],role='control',parent=did)
        row.update(restoration_basis='Original native control formula on recovered original score/source/cache inputs, with a passing archived candidate anchor and the same original execution contract. Original archived control target equality is separately reported when available.',
            reconstruction_ref=proof_ref,original_candidate_prefix_difference=anchor_difference,
            original_control_prefix_difference=control_difference,original_control_target_equality_proved=control_difference is not None,
            same_original_execution_contract_ref=execution_ref)
        records[(did,name)]=row
    for name in PREFIXES:
        proof_ref=ref(PREP/name/'prefix.json');proof=read_json(verify_ref(proof_ref,ROOT));sources.append(proof_ref)
        for code_ref in proof['code_refs']:verify_ref(code_ref,ROOT)
        candidate_ids=set(proof['candidate_differences'])&set(parents)
        patterns={did:re.compile(r'(?<![A-Za-z0-9])'+re.escape(did)+r'(?![A-Za-z0-9])') for did in candidate_ids}
        if 'targets' not in proof:
            # The first I34 proof predates the reconstructed-target manifest;
            # its75 controls already exist in the exact original CSV inventory.
            for key in set(proof['all_candidate_control_differences'])-set(proof['candidate_differences']):
                matches=[did for did,pattern in patterns.items() if pattern.search(key)]
                require(len(matches)==1 and (matches[0],key) in records,'Prefix without target refs has an unrestored control')
            continue
        for row in proof['targets']:
            key=row['definition_id']
            if key in proof['candidate_differences']:continue
            matches=[did for did,pattern in patterns.items() if pattern.search(key)]
            if len(matches)!=1:continue
            did=matches[0]
            add(did,key,row['targets_ref'],proof_ref,proof['candidate_differences'][did],row.get('maximum_difference'))
    proof_ref=ref(PREP/'accounting-formula-prefix-v1/prefix.json');proof=read_json(verify_ref(proof_ref,ROOT));sources.append(proof_ref)
    for code_ref in proof['code_refs']:verify_ref(code_ref,ROOT)
    for row in proof['records']:
        did=row['definition_id']
        if did not in parents:continue
        for name,target_ref in row['all_targets'].items():
            if name!=did:add(did,name,target_ref,proof_ref,row['maximum_archived_target_difference'])
    values=list(records.values());by_parent={}
    for r in values:by_parent.setdefault(r['parent'],[]).append(r['definition_id'])
    result=dict(status='original_control_sources_and_formulas_prepared_not_admitted',records=values,blocked_reconstructions=blocked,
        control_ids_by_definition=by_parent,prior_inventory_ref=prior_ref,source_refs=sources,
        selection_ref=prior['selection_ref'],source_admission_ref=prior['source_admission_ref'],primary_manifest_ref=prior['primary_manifest_ref'],
        code_refs=[ref(folder/Path(__file__).name),ref(ROOT/'tools/trend_history_targets.py')],
        counts=dict(named_controls=len(values),definitions_with_controls=len(by_parent),unique_policies=len({r['policy_hash'] for r in values}),
            added_reconstructed_controls=len(values)-len(prior['records']),blocked_reconstructions=len(blocked)),
        seconds=time.perf_counter()-started,candidate_returns_computed=0,provider_calls=0,mysql_queries=0,
        boundary='Named archived controls and reconstructed native controls retain different evidence identities. Candidate anchors, original code/input refs, control equality where available and original execution-contract equality are mandatory. Unproven I19 precision and absent identities remain blocked. This is preparation for a separately registered research supplement, not control execution, candidate rerun, prospective evidence or promotion.')
    write_json(folder/'preparation.json',result);print(result['counts'],flush=True)


if __name__=='__main__':
    started=time.perf_counter()
    try:main()
    except BaseException as exc:
        folder=PREP/'original-control-reconstruction-v2'
        if folder.exists() and not (folder/'preparation.json').exists() and not (folder/'failure.json').exists():
            write_json(folder/'failure.json',dict(type=type(exc).__name__,reason=str(exc),seconds=time.perf_counter()-started,
                candidate_returns_computed=0,provider_calls=0,mysql_queries=0))
        raise
