"""Restore frozen historical ETF weight intentions without portfolio returns."""
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.experiment import canonical_hash
from trend_history_inventory import ref


def save_policy(root,definition_id,frame,symbol_order,source_refs,*,role='candidate',parent=None):
    require(frame.index.is_unique and frame.index.is_monotonic_increasing,'invalid historical decision calendar',item=definition_id)
    require(not frame.isna().any().any() and np.isfinite(frame.to_numpy(float)).all(),'nonfinite historical targets',item=definition_id)
    require((frame.to_numpy(float)>=0).all() and (frame.sum(axis=1)<=1+1e-9).all(),'invalid historical gross',item=definition_id)
    policy={'minimum_order_notional':1000.,'symbol_order':symbol_order,'preserve_odd_lot_residue':True}
    identity={'formation_dates':frame.index.strftime('%Y-%m-%d').tolist(),'symbols':symbol_order,
        'weights':frame.to_numpy(float).tolist(),'execution_policy':policy}
    digest=canonical_hash(identity)
    file=root/'policies'/(digest+'.parquet');file.parent.mkdir(parents=True,exist_ok=True)
    if not file.exists():frame.rename_axis('formation_date').reset_index().to_parquet(file,index=False)
    return {'definition_id':definition_id,'role':role,'parent':parent,'policy_hash':digest,'targets_ref':ref(file),
        'source_refs':source_refs,'execution_policy':policy,'first_formation':str(frame.index[0].date()),
        'last_formation':str(frame.index[-1].date()),'source_end':'2025-12-01',
        'information_boundary':'Original frozen historical targets; first-vintage and unknown historical selection remain unqualified.',
        'normalization':'Original next-open weight sizing, 1000-CNY minimum ticket and source symbol priority retained. Official source-declared corporate actions, raw-bar execution guards and coherent receivables replace old accounting defects; differences from old headline results are not capital-only.'}


def equal_gross_targets(weights,formation_available):
    available=formation_available.reindex(index=weights.index,columns=weights.columns,fill_value=False).fillna(False).astype(bool)
    gross=weights.sum(axis=1);counts=available.sum(axis=1)
    require(not ((gross>0)&counts.eq(0)).any(),'positive gross has no known available control constituent')
    return available.mul(gross.div(counts.where(counts>0)).fillna(0.),axis=0)


def formation_availability(quotes):
    q=quotes.copy();q.trade_date=pd.to_datetime(q.trade_date)
    volume=q.volume_shares if 'volume_shares' in q else q.volume
    full_halt=q['full_session_halt'] if 'full_session_halt' in q else q.get('valuation_only',False)
    q['available']=q.close.gt(0)&np.isfinite(q.close)&volume.gt(0)&~full_halt
    return q.pivot(index='trade_date',columns='ts_code',values='available').fillna(False).astype(bool)


def prepare_primary(selection,root,workspace,quotes):
    selected=[d for d in selection['definitions'] if d['selected'] and d['category']=='frozen_etf_target_policy']
    grouped=defaultdict(list)
    for d in selected:grouped[d['legacy_run_id']].append(d)
    records=[];blocked=[]
    available=formation_availability(quotes)
    for rid,definitions in grouped.items():
        docs=definitions[0]['target_documents']
        sources=[d for d in docs if d['logical_name']=='artifact_paths/target_positions' and d['status']=='restored']
        if not sources:
            blocked.extend({'definition_id':d['definition_id'],'reason':'original_target_hash_unavailable','evidence':docs} for d in definitions)
            continue
        require(len(sources)==1,'ambiguous native target document',run=rid)
        reference=sources[0]['local_ref'];source=pd.read_csv(verify_ref(reference,workspace),float_precision='round_trip')
        source['formation_date']=pd.to_datetime(source.formation_date)
        for d in definitions:
            part=source[source.item_id.eq(d['definition_id'])]
            if part.empty:
                blocked.append({'definition_id':d['definition_id'],'reason':'candidate_has_no_frozen_target_grid','evidence':[reference]});continue
            require(not part.duplicated(['formation_date','ts_code']).any(),'duplicate candidate target cells',item=d['definition_id'])
            symbols=part.ts_code.drop_duplicates().tolist()
            weights=part.pivot(index='formation_date',columns='ts_code',values='target_weight').reindex(columns=symbols).sort_index()
            record=save_policy(root,d['definition_id'],weights,symbols,[reference,*d['original_refs']])
            records.append(record)
            equal=equal_gross_targets(weights,available)
            control=save_policy(root,'GROSS-EQUAL-'+d['definition_id'],equal,symbols,[reference],role='control',parent=d['definition_id'])
            control['definition']='Same candidate gross and formation dates; equal weight over original-pool members with an admitted positive-volume formation quote, with no future quote or selection-score lookup.'
            records.append(control)
    # The four original parents are recovered from the corrected final primary run.
    latest=max(selected,key=lambda d:d['legacy_round'])
    reference=next(d['local_ref'] for d in latest['target_documents'] if d['logical_name']=='artifact_paths/target_positions' and d['status']=='restored')
    source=pd.read_csv(verify_ref(reference,workspace),float_precision='round_trip');source.formation_date=pd.to_datetime(source.formation_date)
    for name in ['CleanRoomBaseV1-comparable-score-replay','I03-C03-frozen-reference','I06-C05-frozen-reference','I09-A01-frozen-reference']:
        part=source[source.item_id.eq(name)];require(not part.empty,'missing frozen parent',item=name)
        symbols=part.ts_code.drop_duplicates().tolist()
        weights=part.pivot(index='formation_date',columns='ts_code',values='target_weight').reindex(columns=symbols).sort_index()
        records.append(save_policy(root,name,weights,symbols,[reference],role='parent'))
        if name=='I03-C03-frozen-reference':
            original=next(d for d in selected if d['definition_id']=='I03-C03')
            record=save_policy(root,'I03-C03',weights,symbols,[reference,*original['original_refs']])
            record['recovery_basis']='The corrected final primary run explicitly preserves I03-C03 as a frozen reference; the earlier standalone CSV hash remains unavailable and is not silently replaced.'
            records.append(record)
            equal=equal_gross_targets(weights,available)
            records.append(save_policy(root,'GROSS-EQUAL-I03-C03',equal,symbols,[reference],role='control',parent='I03-C03'))
            blocked=[b for b in blocked if b['definition_id']!='I03-C03']
    write_json(root/'primary-policies.json',{'records':records,'blocked':blocked,
        'selected_definitions':len(selected),'ready_candidates':sum(r['role']=='candidate' for r in records),
        'unique_policies':len({r['policy_hash'] for r in records})})
    return records,blocked


def cohort_targets(record,cohort,sessions,workspace):
    weights=pd.read_parquet(verify_ref(record['targets_ref'],workspace)).set_index('formation_date')
    weights.index=pd.to_datetime(weights.index)
    require(cohort['end_date']<=record['source_end'],'cohort extends beyond frozen target source')
    dates=sessions[(sessions>=cohort['formation_start'])&(sessions<=cohort['end_date'])]
    require(len(dates)==cohort['expected_return_sessions']+1,'cohort calendar differs')
    expanded=weights.reindex(weights.index.union(dates)).sort_index().ffill().reindex(dates).fillna(0.)
    # Before the first historical formation, the original policy remains cash.
    # Later cohorts establish the last already-known target from an empty account.
    decisions=pd.DatetimeIndex(sorted({dates[0],*[d for d in weights.index if dates[0]<=d<dates[-1]]}))
    return expanded,decisions
