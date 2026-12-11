"""Companion source-only income pages for cross-statement fiscal consistency."""
from pathlib import Path
import hashlib
import json
from urllib.error import URLError

import source_capture as common

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d'
ENDPOINT='income_vip'
common.FIELDS[ENDPOINT]='ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,revenue,total_revenue,operate_profit,oper_cost,n_income_attr_p'

def main():
    directory=OUT/'provider-income'
    directory.mkdir(parents=True,exist_ok=True)
    manifest={'kind':'source_only','endpoint':ENDPOINT,'periods':common.PERIODS,'fields':common.FIELDS[ENDPOINT],
              'target_generation_called':False,'returns_observed':False,'pages':[],'errors':[]}
    for period in common.PERIODS:
        seen=set()
        for page in range(common.MAX_PAGES):
            offset=page*common.PAGE_LIMIT
            path=directory/f'{ENDPOINT}-{period}-{offset:05d}.json'
            if path.exists():
                body=path.read_bytes();response=json.loads(body)
            else:
                try:
                    body,response=common.call(ENDPOINT,period,offset)
                except (URLError,TimeoutError) as exc:
                    manifest['errors'].append({'period':period,'offset':offset,'error':repr(exc)})
                    break
                if response.get('code')!=0:
                    manifest['errors'].append({'period':period,'offset':offset,'code':response.get('code'),'message':response.get('msg')})
                    break
                path.write_bytes(body)
            data=response.get('data') or {}
            fields=data.get('fields') or []
            items=data.get('items') or []
            signature=hashlib.sha256(json.dumps(items,sort_keys=True).encode()).hexdigest()
            if items and signature in seen:
                manifest['errors'].append({'period':period,'offset':offset,'error':'repeated page'})
                break
            seen.add(signature)
            manifest['pages'].append({'period':period,'offset':offset,'path':str(path),'rows':len(items),
                  'fields':fields,'sha256':hashlib.sha256(body).hexdigest()})
            print(ENDPOINT,period,offset,len(items),flush=True)
            if not items:break
        else:
            manifest['errors'].append({'period':period,'error':'max_pages without empty terminator'})
    dest=OUT/'provider-income-manifest-v2.json'
    assert not dest.exists()
    dest.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'manifest':str(dest),'pages':len(manifest['pages']),'errors':manifest['errors']},ensure_ascii=False))
    if manifest['errors']:raise RuntimeError('income capture incomplete')

if __name__=='__main__':main()
