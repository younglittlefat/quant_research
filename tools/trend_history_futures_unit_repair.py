"""Propose exchange-unit repairs and conditional lots without new candidate NAV."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import argparse
import json
import zipfile

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref
from trend_history_futures_lot_preflight import requests


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--preparation-root',required=True)
    parser.add_argument('--selection',required=True);parser.add_argument('--parent-package',required=True)
    parser.add_argument('--out',required=True);args=parser.parse_args()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    prep=Path(args.preparation_root);check_path=prep/'derivative-source-check-v1/comparison.json'
    check=json.loads(check_path.read_text(encoding='utf-8'))
    ref=check['proposed_mapping_ref'];assert file_ref(ref['path'])==ref
    original=pd.read_parquet(ref['path']);mapping=original.copy()
    evidence={
        'shfe':dict(ref=file_ref(prep/'futures-unit-primary-v1/shfe-2018.pdf'),page=3,
            publisher='Shanghai Futures Exchange',hosting='issuer',
            scope='2018 exchange monthly report contract and quote units; numeric units only'),
        'jm':dict(ref=file_ref(prep/'futures-unit-association-v1/dce-2018-association-copy.pdf'),page=11,
            image_ref=file_ref(prep/'futures-unit-association-v1/dce-2018-page11.png'),
            publisher='Dalian Commodity Exchange',hosting='Shenzhen Futures Association mirror',
            scope='Guide table3.1, printed page8; F/DCE JM001-2018 quality specification; publication date not inferred from file name'),
        'dce':dict(ref=file_ref(prep/'futures-unit-black-metals-v1/dce-i-2024-contract-copy.pdf'),
            pages=dict(J=9,JM=10,I=11),publisher='Dalian Commodity Exchange contract texts',hosting='Huatai Futures mirror',
            scope='J001-2021, JM003-2022 and I004-2021 quality specifications; numeric units corroborate existing positive contract data'),
    }
    units={'AL.SHF':(5.,'shfe'),'CU.SHF':(5.,'shfe'),'HC.SHF':(10.,'shfe'),
        'NI.SHF':(1.,'shfe'),'RB.SHF':(10.,'shfe'),'ZN.SHF':(5.,'shfe'),
        'JM.DCE':(60.,'jm'),'J.DCE':(100.,'dce'),'I.DCE':(100.,'dce')}
    repairs=[]
    for code,(unit,key) in units.items():
        chosen=mapping.root_code.eq(code);good=mapping.proposed_multiplier.gt(0)&mapping.proposed_multiplier.notna()
        assert mapping.loc[chosen&good,'proposed_multiplier'].eq(unit).all(),f'exchange unit conflicts: {code}'
        missing=chosen&~good
        mapping.loc[missing,'proposed_multiplier']=unit
        mapping.loc[missing,'multiplier_evidence']='exchange_unit_proposed:'+key
        repairs.append(dict(root_code=code,multiplier=unit,repaired_rows=int(missing.sum()),
            agreeing_existing_rows=int((chosen&good).sum()),evidence_key=key))
    assert mapping.drop(columns=['proposed_multiplier','multiplier_evidence']).equals(
        original.drop(columns=['proposed_multiplier','multiplier_evidence']))
    assert np.isfinite(mapping.proposed_multiplier).all() and mapping.proposed_multiplier.gt(0).all()
    mapping.to_parquet(root/'proposed-mapping.parquet',index=False)
    selection=json.loads(Path(args.selection).read_text(encoding='utf-8'))
    ids={d['definition_id'] for d in check['definition_checks'] if d['status']=='requires_source_repair'}
    definitions=[d for d in selection['definitions'] if d['definition_id'] in ids]
    assert ids=={'I11-C02','I11-C03','I11-C04','I11-C05'} and len(definitions)==4
    weights={};target_refs=[]
    for definition in definitions:
        target=next(t for t in definition['target_documents'] if t['logical_name']=='artifact_paths/derivative_target_positions')['local_ref']
        assert file_ref(target['path'])==target;frame=pd.read_csv(target['path'],float_precision='round_trip')
        frame=frame[frame.item_id.eq(definition['definition_id'])].copy()
        frame.formation_date=pd.to_datetime(frame.formation_date)
        weights[definition['definition_id']]=frame.pivot(index='formation_date',columns='root_code',values='target_weight').fillna(0.)
        target_refs.append(target)
    rows=[];account_refs=[]
    with zipfile.ZipFile(args.parent_package) as archive:
        package_manifest=json.loads(archive.read('bundle_manifest.json'));summary=json.loads(archive.read('summary.json'))
        assert summary['status']=='completed_and_audited' and summary['record']['definition_id']=='I09-A01-frozen-reference'
        assert summary['initial_cash']==100000.
        parent_ref=summary['record']['targets_ref'];assert file_ref(parent_ref['path'])==parent_ref
        parent=pd.read_parquet(parent_ref['path']).set_index('formation_date')
        etf_ref=next(t for t in definitions[0]['target_documents'] if t['logical_name']=='artifact_paths/target_positions')['local_ref']
        assert file_ref(etf_ref['path'])==etf_ref;etf=pd.read_csv(etf_ref['path'],float_precision='round_trip')
        etf=etf[etf.item_id.eq('I09-A01-frozen-reference')].copy();etf.formation_date=pd.to_datetime(etf.formation_date)
        etf=etf.pivot(index='formation_date',columns='ts_code',values='target_weight').reindex(columns=parent.columns)
        assert etf.equals(parent),'requires exact parent target identity'
        for name in archive.namelist():
            if not name.endswith('/manifest.json'):continue
            manifest_bytes=archive.read(name);assert sha256(manifest_bytes).hexdigest()==package_manifest['files'][name]
            manifest=json.loads(manifest_bytes);identity=manifest['identity']
            assert identity['initial_cash']==100000. and manifest['audit']['status']=='passed'
            location=name.rsplit('/',1)[0]+'/daily_account.parquet';data=archive.read(location)
            digest=sha256(data).hexdigest();assert digest==manifest['tables']['daily_account']['sha256']
            account=pd.read_parquet(BytesIO(data));variant='delay' if identity['delay']==2 else 'cost' if identity['cost']==2. else 'normal'
            cohort=name.split('/')[0];account_refs.append(dict(cohort=cohort,variant=variant,path=location,sha256=digest))
            for item,weight in weights.items():rows.append(dict(definition_id=item,cohort=cohort,variant=variant,
                **requests(weight,account,mapping,identity['delay'])))
    assert len(account_refs)==45 and len(rows)==180
    pd.DataFrame(rows).to_parquet(root/'conditional-lot-checks.parquet',index=False)
    body=dict(schema='trend_futures_unit_repair.v1',status='source_and_conditional_lots_preparation_not_admitted',
        code_ref=file_ref(__file__),lot_function_ref=file_ref(Path(__file__).with_name('trend_history_futures_lot_preflight.py')),
        source_check_ref=file_ref(check_path),selection_ref=file_ref(args.selection),evidence=evidence,repairs=repairs,
        target_refs=target_refs,parent_target_ref=parent_ref,exact_original_parent_target_ref=etf_ref,
        parent_package_ref=file_ref(args.parent_package),parent_account_refs=account_refs,
        proposed_mapping_ref=file_ref(root/'proposed-mapping.parquet'),lot_checks_ref=file_ref(root/'conditional-lot-checks.parquet'),
        repaired_rows=sum(r['repaired_rows'] for r in repairs),unresolved_unit_rows=0,price_or_contract_changes=0,
        definitions=4,paths=180,zero_contract_paths=sum(r['conditional_no_contracts'] for r in rows),
        missing_active_cells=sum(r['missing_active_cells'] for r in rows),
        maximum_fractional_contract=max(r['maximum_fractional_contract'] for r in rows),
        candidate_returns_computed=0,provider_api_calls=0,
        boundary='Only numeric trading/quotation units are reconstructed. Historical DCE unit continuity uses exchange-authored mirrored contracts and all existing positive source rows; direct DCE downloads failed and first-vintage provenance is not certified. Other dates, margins, ticks and delivery rules in old documents are not adopted. All quoted prices and contract identities are unchanged. Zero-order checks use already completed ETF parent NAV and remain conditional, not new candidate account results. No recent missing mapping or target dates are filled.')
    (root/'preparation.json').write_text(json.dumps(body,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:body[k] for k in ['status','repaired_rows','price_or_contract_changes','definitions','paths',
        'zero_contract_paths','missing_active_cells','maximum_fractional_contract']},indent=2))


if __name__=='__main__':main()
