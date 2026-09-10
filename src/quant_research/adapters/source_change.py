"""Verify changes in the lane's consumed inputs, using the same current code twice."""
from pathlib import Path
import pandas as pd
from .storage import json_value
from ..core.experiment import EvidenceError, canonical_hash


def projection(adapter, key):
    """Lane-owned projections must bind only the active sample and consumed values."""
    if not hasattr(adapter,'source_projection'):
        raise EvidenceError('research_memory','lane must declare a source projection before data reopening')
    values, decisions = adapter.source_projection(key)
    hashes = {}
    for name,value in values.items():
        if isinstance(value,pd.DataFrame):
            # Stable across source row ordering; the projections have canonical indexes.
            hashes[name]=canonical_hash({'columns':list(value.columns),'dtypes':list(value.dtypes.astype(str)),
                'values':json_value(value.reset_index().to_dict('split'))})
        else:hashes[name]=canonical_hash(json_value(value))
    return hashes,pd.DatetimeIndex(decisions)


def verify_source_changes(adapter, decisions, reopening):
    from ..lanes.adapters import Context
    receipts={}
    for design,key in zip(adapter.specs,adapter.keys):
        proposal=(reopening or {}).get(design.item_id,{})
        if proposal.get('change_type') not in {'verified_source_correction','prospective_data'}:continue
        from ..core.admission import normalized_formula
        hits=[d for d in decisions if d['lane']==design.lane and (d['formula_key']==design.formula_key or normalized_formula(d['formula'])==normalized_formula(design.formula))]
        if not hits:continue
        roots=proposal.get('previous_snapshot_roots',{})
        evidence_paths={Path(ref['path']).resolve() for ref in proposal.get('evidence_refs',[])}
        current,current_dates=projection(adapter,key)
        comparisons=[]
        for hit in hits:
            if hit['item_id'] not in roots:
                raise EvidenceError('research_memory','data reopening needs the prior frozen snapshot root',previous=hit['item_id'])
            root=Path(roots[hit['item_id']])
            # The adapter is constructed with today's identical code on both sources.
            old=type(adapter)(adapter.lane,Context(root,initial_cash=adapter.initial_cash))
            if old.sources!=hit['source_identities']:
                raise EvidenceError('research_memory','prior source identity differs from published decision')
            for base,sources in [(root,old.sources),(adapter.context.root,adapter.sources)]:
                for name in sources:
                    if (base/name/'manifest.json').resolve() not in evidence_paths:
                        raise EvidenceError('research_memory','both verified manifests must be hashed evidence')
            before,old_dates=projection(old,key)
            changed=[name for name in sorted(set(before)|set(current)) if before.get(name)!=current.get(name)]
            if not changed:
                raise EvidenceError('research_memory','source hash changed but consumed fields/sample did not')
            if proposal['change_type']=='prospective_data' and not (len(current_dates) and len(old_dates) and current_dates.max()>old_dates.max()):
                raise EvidenceError('research_memory','prospective evidence needs new actual decision sessions')
            comparisons.append({'previous_item':hit['item_id'],'old_sources':old.sources,'new_sources':adapter.sources,
                'changed_projections':changed,'old_projection':before,'new_projection':current,
                'old_last_decision':str(old_dates.max()),'new_last_decision':str(current_dates.max())})
        receipts[design.item_id]={'status':'verified','comparisons':comparisons,
            'scope':'actual target/receipt and execution input projections; conservative necessity check, not proof of independent alpha'}
    return receipts
