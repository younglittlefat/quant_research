"""Archive completed FIRE evidence and verify from an unrelated directory."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import json
import shutil
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round6-fire'
REPORT=ROOT/'reports/round6-fire'
READBACK=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback')


def restore(store,bundle,kind):
    destination=READBACK/(kind+'-'+bundle['sha256'][:16])
    if destination.exists():
        manifest=read_json(store.resolve(bundle['sha256']))
        for name,row in manifest['files'].items():
            assert file_hash(destination/name)==row['sha256'],name
        return {'path':str(destination),'files':len(manifest['files']),'manifest_sha256':bundle['sha256'],'existing_exact_readback':True}
    return store.restore_tree(bundle['sha256'],destination)


def artifacts(store):
    frozen=OUT/'frozen-runtime'
    for root in (ROOT/'src/quant_research',ROOT/'tools/research/round6-fire'):
        for p in sorted(root.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and p.name!='artifact_bundle.json':
                target=frozen/p.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True)
                if target.exists() and file_hash(target)!=file_hash(p):
                    raise RuntimeError('frozen runtime changed; use an explicit successor: '+str(p))
                if not target.exists():shutil.copyfile(p,target)
    objects=[]
    for ref in read_json(OUT/'target-recovery/code-refs.json'):
        p=Path(ref['path']);obj=store.stage_object(p,expected=ref['sha256']);objects.append(obj)
        target=frozen/'legacy-definition-code'/p.relative_to('D:/git/backtesting')
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():shutil.copyfile(p,target)
    store.register_objects(objects)
    bundle=store.freeze_tree(OUT);back=restore(store,bundle,'artifacts')
    destination=Path(back['path']);checked={}
    for kind in ('base','treasury'):
        count=0
        s=RunStore(destination/(kind+'-matrix'))
        for r in read_json(destination/(kind+'-matrix')/'results.json'):
            if r['status']=='completed':
                s.load_account(r['account']['account_id'],r['account']['identity'],required=True);count+=1
        checked[kind]=count
    s=RunStore(destination/'new-research-v2/_accounts');seen=set()
    for p in (destination/'new-research-v2/bank_fire_cashflow/items').glob('*/result.json'):
        result=read_json(p)
        for ref in {**result['accounts'],**result['base_accounts']}.values():
            if ref['account_id'] not in seen:
                s.load_account(ref['account_id'],ref['identity'],required=True);seen.add(ref['account_id'])
    checked['new_research_unique_accounts']=len(seen)
    receipt={'bundle':bundle,'readback':back,'account_schema_hash_readback':checked,
             'original_task_not_closed':True,'observed_at_utc':datetime.now(timezone.utc).isoformat()}
    write_json(REPORT/'receipts/artifacts-archive.json',receipt)
    print(json.dumps(receipt,ensure_ascii=False),flush=True)


def reports(store):
    prior=read_json(REPORT/'receipts/artifacts-archive.json')
    sources=read_json(REPORT/'receipts/source-archive.json')
    bundle=store.freeze_tree(REPORT);back=restore(store,bundle,'reports')
    documents=[];objects=[]
    for p in sorted(REPORT.rglob('*')):
        if p.is_file() and p.name!='archive.json':
            obj=store.stage_object(p);obj['sources']=['quant-research:'+p.relative_to(ROOT).as_posix()];objects.append(obj)
            documents.append({'path':p.relative_to(ROOT).as_posix(),'sha256':obj['sha256'],'lane':'bank_fire_cashflow',
                'run_id':'round6-fire','status':'partial_reference_delivery_research_complete',
                'purpose':'FIRE100万元；5候选完整比较和100%经济复盘；Base156、国债96；Top10待修复，不结案'})
    index=[]
    for kind in ('base','treasury'):
        for row in read_json(OUT/(kind+'-matrix')/'results.json'):
            item={'identity':'bank_fire_i9a3_exdiv_reentry_margin_veto' if kind=='base' else '511010_initial_buy_hold',
                  'capital_cny':1_000_000,'cohort':row['cohort'],'scenario':row['scenario'],'status':row['status']}
            if row['status']=='completed':item.update({'account_id':row['account']['account_id'],'metrics':row['metrics']})
            else:item['reason']=row['reason']
            index.append(item)
            p=OUT/(kind+'-matrix')/'cells'/row['cohort']['cohort_id']/(row['scenario']+'.json')
            documents.append({'path':p.relative_to(ROOT).as_posix(),'sha256':file_hash(p),
                'lane':'bank_fire_cashflow','run_id':'round6-fire','strategy':item['identity'],
                'capital_cny':1_000_000,'cohort':row['cohort'],'scenario':row['scenario'],
                'status':row['status'],'purpose':'百万元真实参考账户或原容量失败，按策略/cohort/资本检索；非新候选'})
    for p in sorted((ROOT/'tools/research/round6-fire').glob('*.py')):
        obj=store.stage_object(p);obj['sources']=['quant-research:'+p.relative_to(ROOT).as_posix()];objects.append(obj)
        documents.append({'path':p.relative_to(ROOT).as_posix(),'sha256':obj['sha256'],
            'lane':'bank_fire_cashflow','run_id':'round6-fire','status':'frozen_reproduction_code',
            'purpose':'Round6 FIRE恢复/验证/回测/复盘/归档代码；正式账户绑定各自原代码SHA'})
    store.register_objects(objects)
    body={'schema':'round6_fire_partial_delivery.v1','run_id':'round6-fire','lane':'bank_fire_cashflow',
        'task_id':'research-45483c7bfbbf429a84db1d2fe63ee8b1','status':'incomplete_reference_matrix',
        'N':5,'M':5,'R':5,'economic_review_rate':1.,'qualified_replacements':0,
        'matrix':{'base':{'completed':156,'planned':156},'treasury':{'completed':96,'planned':156},'top10':{'completed':0,'planned':1560}},
        'reference_index':index,'artifact_bundle':prior['bundle'],'artifact_readback':prior['readback'],
        'original_v3_source_bundle':sources['source_bundle'],'source_readback':sources['readback'],
        'report_bundle':bundle,'report_readback':back,'documents':documents,'production_changes':0,
        'research_closeout_called':False,'observed_at_utc':datetime.now(timezone.utc).isoformat()}
    revision=store.put('operational_review','round6-fire',body)
    saved,actual=store.get('operational_review','round6-fire')
    assert saved==body and actual==revision
    receipt={'artifact_bundle':prior['bundle'],'report_bundle':bundle,'readbacks':{'artifacts':prior['readback'],'reports':back},
             'source_bundle':sources['source_bundle'],'source_readback':sources['readback'],
             'mysql_kind':'operational_review','mysql_key':'round6-fire','mysql_revision':revision,'mysql_readback_passed':True,
             'documents':len(documents),'research_closeout_called':False,'original_task_remains_incomplete':True}
    write_json(REPORT/'receipts/archive.json',receipt)
    obj=store.stage_object(REPORT/'receipts/archive.json');store.register_objects([obj])
    assert file_hash(store.resolve(obj['sha256']))==obj['sha256']
    print(json.dumps({**receipt,'receipt_sha256':obj['sha256']},ensure_ascii=False),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['artifacts','reports']);args=p.parse_args()
    globals()[args.phase](CentralStore())
