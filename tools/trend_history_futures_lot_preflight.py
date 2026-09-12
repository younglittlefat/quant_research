"""Conditional integer-lot checks against an already completed parent account.

This computes requested contracts only. It does not execute or report a new
candidate NAV; any future equivalence claim requires exact parent/source admission.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import argparse
import json
import zipfile

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref


def requests(weights,account,mapping,delay):
    dates=pd.DatetimeIndex(pd.to_datetime(account.trade_date))
    assert dates.is_unique and dates.is_monotonic_increasing and delay in [1,2]
    desired=weights.reindex(dates,fill_value=0.).shift(delay,fill_value=0.)
    panel=mapping.pivot(index='execution_date',columns='root_code',values='current_close').reindex(index=dates,columns=weights.columns)
    multiplier=mapping.pivot(index='execution_date',columns='root_code',values='proposed_multiplier').reindex(index=dates,columns=weights.columns)
    unit=panel*multiplier
    active=desired.abs()>1e-12
    unavailable=active&(~np.isfinite(unit)|unit.le(0))
    fractional=desired.abs().mul(account.reported_nav.to_numpy(),axis=0)/unit
    quantity=np.floor(fractional).where(active,0.)*np.sign(desired)
    return dict(active_cells=int(active.to_numpy().sum()),missing_active_cells=int(unavailable.to_numpy().sum()),
        requested_nonzero_cells=int((quantity.fillna(0.).abs()>0).to_numpy().sum()),
        maximum_fractional_contract=float(fractional.where(active).max().max()) if active.to_numpy().any() else 0.,
        conditional_no_contracts=not unavailable.to_numpy().any() and not (quantity.fillna(0.).abs()>0).to_numpy().any())


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--selection',required=True)
    parser.add_argument('--source-check',required=True);parser.add_argument('--parent-package',required=True)
    parser.add_argument('--out',required=True);args=parser.parse_args()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    selection=json.loads(Path(args.selection).read_text(encoding='utf-8'))
    check=json.loads(Path(args.source_check).read_text(encoding='utf-8'))
    reference=check['proposed_mapping_ref'];assert file_ref(reference['path'])==reference
    mapping=pd.read_parquet(reference['path'])
    ready={r['definition_id'] for r in check['definition_checks'] if r['status']=='historical_consumed_quotes_match_not_execution_admitted'}
    definitions=[d for d in selection['definitions'] if d['definition_id'] in ready]
    assert len(definitions)==33
    targets={}
    for definition in definitions:
        target=next(t for t in definition['target_documents'] if t['logical_name']=='artifact_paths/derivative_target_positions')['local_ref']
        if target['sha256'] not in targets:
            assert file_ref(target['path'])==target
            frame=pd.read_csv(target['path'],float_precision='round_trip')
            frame.formation_date=pd.to_datetime(frame.formation_date);targets[target['sha256']]=frame
    rows=[];account_refs=[]
    with zipfile.ZipFile(args.parent_package) as archive:
        package_manifest=json.loads(archive.read('bundle_manifest.json'))
        summary=json.loads(archive.read('summary.json'))
        assert summary['status']=='completed_and_audited' and summary['record']['definition_id']=='I09-A01-frozen-reference'
        assert summary['initial_cash']==100000.
        original_ref=summary['record']['targets_ref'];assert file_ref(original_ref['path'])==original_ref
        parent=pd.read_parquet(original_ref['path']).set_index('formation_date')
        parent_checks=[]
        for definition in [d for d in definitions if d['legacy_round'] in [11,13]][::15]:
            target=next(t for t in definition['target_documents'] if t['logical_name']=='artifact_paths/target_positions')['local_ref']
            assert file_ref(target['path'])==target
            frame=pd.read_csv(target['path'],float_precision='round_trip')
            frame=frame[frame.item_id=='I09-A01-frozen-reference'].copy();frame.formation_date=pd.to_datetime(frame.formation_date)
            frame=frame.pivot(index='formation_date',columns='ts_code',values='target_weight').reindex(columns=parent.columns)
            assert frame.index.equals(parent.index)
            parent_checks.append(dict(original_ref=target,maximum_target_difference=float((frame-parent).abs().max().max()),
                exactly_equal=frame.equals(parent)))
        for name in archive.namelist():
            if not name.endswith('/manifest.json'):continue
            assert sha256(archive.read(name)).hexdigest()==package_manifest['files'][name]
            manifest=json.loads(archive.read(name));identity=manifest['identity'];cohort=name.split('/')[0]
            assert identity['initial_cash']==100000. and manifest['audit']['status']=='passed'
            location=name.rsplit('/',1)[0]+'/daily_account.parquet';data=archive.read(location)
            assert sha256(data).hexdigest()==manifest['tables']['daily_account']['sha256']
            account=pd.read_parquet(BytesIO(data))
            variant='delay' if identity['delay']==2 else 'cost' if identity['cost']==2. else 'normal'
            account_refs.append(dict(cohort=cohort,variant=variant,path=location,sha256=sha256(data).hexdigest(),
                manifest_path=name,manifest_sha256=sha256(archive.read(name)).hexdigest()))
            for definition in definitions:
                target=next(t for t in definition['target_documents'] if t['logical_name']=='artifact_paths/derivative_target_positions')['local_ref']
                frame=targets[target['sha256']];frame=frame[frame.item_id==definition['definition_id']]
                weights=frame.pivot(index='formation_date',columns='root_code',values='target_weight').fillna(0.)
                record=requests(weights,account,mapping,identity['delay'])
                rows.append(dict(definition_id=definition['definition_id'],cohort=cohort,variant=variant,**record))
    assert len(account_refs)==45 and len(rows)==1485
    pd.DataFrame(rows).to_parquet(root/'conditional-lot-checks.parquet',index=False)
    body=dict(status='conditional_capital_preparation_not_execution',parent_package_ref=file_ref(args.parent_package),
        original_parent_target_checks=parent_checks,source_check_ref=file_ref(args.source_check),
        parent_account_refs=account_refs,check_ref=file_ref(root/'conditional-lot-checks.parquet'),code_ref=file_ref(__file__),
        definitions=len(definitions),definition_cohort_variants=len(rows),
        zero_contract_paths=sum(r['conditional_no_contracts'] for r in rows),
        maximum_fractional_contract=max(r['maximum_fractional_contract'] for r in rows),
        candidate_returns_computed=0,provider_api_calls=0,
        boundary='Requested integer contracts using an already completed100000-CNY frozen-reference account. This is conditional feasibility only, not a new derivative NAV or a formal equivalence result. Exact parent target/execution identity, source admission and original controls must be verified in a registered trial before reuse. No multiplier inference, sub-contract sizing or external funding is allowed.')
    (root/'preflight.json').write_text(json.dumps(body,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:body[k] for k in ['status','definitions','definition_cohort_variants','zero_contract_paths','maximum_fractional_contract','original_parent_target_checks']},indent=2))


if __name__=='__main__':main()
