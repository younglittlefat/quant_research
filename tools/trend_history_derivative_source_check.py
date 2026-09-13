"""Compare recovered native futures prices and identities with NAS old books."""
from pathlib import Path
import argparse
import json
import shutil

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from trend_early_definitions import file_ref


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--selection',required=True)
    parser.add_argument('--sources',required=True);parser.add_argument('--out',required=True)
    args=parser.parse_args();root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    selection=json.loads(Path(args.selection).read_text(encoding='utf-8'))
    sources=json.loads(Path(args.sources).read_text(encoding='utf-8'))
    mapping_ref=sources['sources']['I11']['mapping']['ref'];assert file_ref(mapping_ref['path'])==mapping_ref
    current=pd.read_parquet(mapping_ref['path']).rename(columns={'trade_date':'execution_date','close':'current_close',
        'mapping_ts_code':'current_contract','multiplier':'current_multiplier'})
    assert not current.duplicated(['execution_date','root_code']).any()
    selected=[d for d in selection['definitions'] if d['selected'] and d['category']=='native_derivatives']
    store=CentralStore();checks=[];legacy_refs=[];multipliers=[];intents=[]
    for iteration in [11,12,13]:
        definitions=[d for d in selected if d['legacy_round']==iteration];definition=definitions[0]
        target=next(d for d in definition['target_documents'] if d['logical_name']=='artifact_paths/derivative_target_positions')['local_ref']
        assert file_ref(target['path'])==target
        old=pd.read_csv(target['path'],float_precision='round_trip')
        old=old[old.root_code.notna()].copy();old.execution_date=pd.to_datetime(old.execution_date)
        old.formation_date=pd.to_datetime(old.formation_date)
        matched=old.merge(current,on=['execution_date','root_code'],how='left',validate='many_to_one')
        matched['missing_current_quote']=matched.current_contract.isna()
        matched['changed_contract']=~matched.mapping_ts_code.eq(matched.current_contract)&~matched.missing_current_quote
        matched['price_difference']=(matched.execution_price-matched.current_close).abs()
        path=root/f'I{iteration}-target-source-comparison.parquet';matched.to_parquet(path,index=False)
        old_trade=store.legacy_document(definition['legacy_run_id'],'artifact_paths/derivative_trade_ledger')
        assert 'path' in old_trade and 'sha256' in old_trade
        original_path=Path(old_trade['path']);assert file_ref(original_path)['sha256']==old_trade['sha256']
        frozen=root/f'I{iteration}-original-derivative-trades.csv';shutil.copyfile(original_path,frozen)
        legacy_refs.append(dict(run_id=definition['legacy_run_id'],logical_name='artifact_paths/derivative_trade_ledger',ref=file_ref(frozen),
            source_sha256=old_trade['sha256']))
        trades=pd.read_csv(frozen,float_precision='round_trip')
        trades=trades[trades.root_code.notna()].copy()
        valid=trades[trades.multiplier.notna()&trades.multiplier.gt(0)][['root_code','ts_code','multiplier']].drop_duplicates()
        valid['original_round']=iteration;multipliers.append(valid)
        checks.append(dict(round=iteration,rows=len(matched),missing_current_quotes=int(matched.missing_current_quote.sum()),
            changed_mapping_rows=int(matched.changed_contract.sum()),price_cells_above_1e_9=int(matched.price_difference.gt(1e-9).sum()),
            max_price_difference=float(matched.price_difference.max()),comparison_ref=file_ref(path),target_ref=target))
        ids={d['definition_id'] for d in definitions}
        intents.append(matched[matched.item_id.isin(ids)].assign(original_round=iteration))
    multiplier_frame=pd.concat(multipliers,ignore_index=True)
    assert multiplier_frame.groupby('ts_code').multiplier.nunique().le(1).all(),'archived contract multipliers disagree'
    multiplier_frame.to_parquet(root/'archived-positive-multipliers.parquet',index=False)
    unique=multiplier_frame[['ts_code','multiplier']].drop_duplicates().rename(columns={'ts_code':'current_contract','multiplier':'archived_multiplier'})
    proposed=current.merge(unique,on='current_contract',how='left',validate='many_to_one')
    good=proposed.current_multiplier.notna()&proposed.current_multiplier.gt(0)
    known=proposed.archived_multiplier.notna()
    assert (proposed.loc[good&known,'current_multiplier']-proposed.loc[good&known,'archived_multiplier']).abs().lt(1e-10).all()
    proposed['proposed_multiplier']=proposed.current_multiplier.where(good,proposed.archived_multiplier)
    proposed['multiplier_evidence']=np.where(good,'existing_contract_basic',np.where(known,'same_contract_archived_consumption','unresolved'))
    proposed.to_parquet(root/'proposed-mapping.parquet',index=False)
    intent=pd.concat(intents,ignore_index=True).drop(columns=['current_multiplier'])
    intent=intent.merge(proposed[['execution_date','root_code','proposed_multiplier','multiplier_evidence']],
        on=['execution_date','root_code'],how='left',validate='many_to_one')
    summaries=[]
    for definition in selected:
        item=definition['definition_id'];frame=intent[intent.item_id==item]
        if frame.empty:
            summaries.append(dict(definition_id=item,kind='option_structure',status='requires_option_structure_and_shared_book_admission'))
            continue
        active=frame.target_weight.abs()>1e-12
        unresolved=frame.proposed_multiplier.isna()|frame.proposed_multiplier.le(0)|frame.missing_current_quote|frame.changed_contract|frame.price_difference.gt(1e-9)
        summaries.append(dict(definition_id=item,kind='futures_weights',active_target_cells=int(active.sum()),
            unresolved_active_cells=int((active&unresolved).sum()),
            unresolved_roots=sorted(frame.loc[active&unresolved,'root_code'].unique().tolist()),
            first_formation=str(frame.formation_date.min().date()),last_execution=str(frame.execution_date.max().date()),
            status='requires_source_repair' if (active&unresolved).any() else 'historical_consumed_quotes_match_not_execution_admitted'))
    body=dict(status='source_comparison_preparation_not_admitted',checks=checks,definition_checks=summaries,
        original_trade_refs=legacy_refs,proposed_mapping_ref=file_ref(root/'proposed-mapping.parquet'),
        multiplier_evidence_ref=file_ref(root/'archived-positive-multipliers.parquet'),
        current_mapping_ref=mapping_ref,source_snapshot_ref=file_ref(args.sources),code_ref=file_ref(__file__),
        multiplier_recovery_rows=int((~good&known).sum()),unresolved_multiplier_rows=int(proposed.proposed_multiplier.isna().sum()),
        candidate_returns_computed=0,provider_api_calls=0,
        boundary='Historical target execution prices and mappings are compared to current source rows. Positive archived multipliers apply only to the exact same contract identity and remain a proposed repair; missing contracts/roots are never guessed. Old target quantities and old PnL are not reused as a100000-CNY result. Recent source horizons, first-vintage, future-contract cash settlement and option funding remain unadmitted.')
    (root/'comparison.json').write_text(json.dumps(body,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(checks=checks,multiplier_recovery_rows=body['multiplier_recovery_rows'],
        unresolved_multiplier_rows=body['unresolved_multiplier_rows'],definition_status_counts=pd.Series([s['status'] for s in summaries]).value_counts().to_dict()),indent=2))


if __name__=='__main__':main()
