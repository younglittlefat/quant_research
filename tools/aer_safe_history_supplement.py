"""Preserve the first catalog stop; supplement exact observed links without retries."""
from pathlib import Path
import argparse
import json
import re
import shutil

from aer_safe_history_source import ROOT, OUT, PREP, TRIAL, capture, parent_projection, ledger, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json

SUPP=ROOT/'artifacts/aer-safe-history-supplement-v1'
NEXT_PARENT='https://www.safe.gov.cn/safe/whxw/index_41.html'
NEXT_URL='https://www.safe.gov.cn/safe/whxw/index_42.html'
EXTRA=[('2025-12','https://www.safe.gov.cn/safe/2026/0115/27034.html','https://www.safe.gov.cn/safe/sjjd/index_3.html'),
       ('2022-12','https://www.safe.gov.cn/safe/2023/0117/22258.html','https://www.safe.gov.cn/safe/sjjd/index_17.html')]
TITLE=re.compile(r'国家外汇管理局公布(202[1-6])年(\d+)月(?:份)?(?:及全年)?银行结售汇和银行代客涉外收付款数据')


def supplement():
    s=CentralStore();l=ledger();st=l.status();calls=read_json(OUT/'network-calls.json')['calls'];v1=read_json(OUT/'original-selection.json')
    assert not SUPP.exists() and st['state']['trials'][TRIAL]['status']=='running'
    assert len(calls)==21 and all(c['kind']=='catalog' for c in calls) and calls[-1]['status']=='transport_failed'
    assert calls[-1]['url']=='https://www.safe.gov.cn/safe/sjjd/index_24.html' and len(v1['originals'])==46
    assert NEXT_URL in {r['url'] for r in read_json(parent_projection(NEXT_PARENT))['links']}
    added=[]
    for month,url,parent in EXTRA:
        matches=[r for r in read_json(parent_projection(parent))['links'] if r['url']==url];assert matches
        added.append({'month':month,'url':url,'parent':parent,'title':TITLE.search(matches[0]['text']).group(0)})
    SUPP.mkdir();shutil.copyfile(__file__,SUPP/'supplement-driver.py')
    write_json(SUPP/'plan.json',{'ledger_sha256':st['sha256'],'trial_id':TRIAL,'original_plan_hash':st['state']['trials'][TRIAL]['plan_hash'],
        'original_selection_ref':read_json(OUT/'original-selection-ref.json'),'terminal_catalog_failure':calls[-1],
        'newly_applied_existing_links':added,'supplement_seed':NEXT_URL,'supplement_parent':NEXT_PARENT,
        'scope_correction':'The first walk omitted the already retained page3 December2025 link and the actual December2022 title containing 及全年. Apply those two original links, then follow actual next-page links on the retained whxw route after the sjjd page24 transport failure. This is an explicit pre-request route/title supplement to the original source contract.',
        'preserved_limits':{'max_total_catalog_GETs':38,'max_total_original_GETs':52,'max_total_GETs':90,'new_budget_revision':False,'same_failed_URL_retry':False},
        'source_scope_unchanged':True,'candidate_designed':False,'old_selector_and_failure_preserved':True})
    bundle=s.freeze_tree(SUPP);write_json(OUT/'supplement-ref.json',bundle);shutil.copytree(SUPP,OUT/'provenance/supplement')
    wanted=set(read_json(PREP/'preflight.json')['missing_national_months']);found={r['month']:r for r in v1['originals']};found.update({r['month']:r for r in added})
    url=NEXT_URL;parent=NEXT_PARENT;duplicates=[]
    while wanted-set(found) and sum(c['kind']=='catalog' for c in read_json(OUT/'network-calls.json')['calls'])<38:
        c=capture(url,parent,'catalog')
        if not c.get('html_projection'):break
        links=read_json(OUT/c['html_projection'])['links']
        for r in links:
            m=TITLE.search(r['text'])
            if m:
                month=f'{m.group(1)}-{int(m.group(2)):02}'
                if month in wanted and re.fullmatch(r'https://www\.safe\.gov\.cn/safe/\d{4}/\d{4}/\d+\.html',r['url']):
                    row={'month':month,'url':r['url'],'parent':url,'title':m.group(0)}
                    if month in found and found[month]['url']!=r['url']:duplicates.append({'existing':found[month],'alternative':row})
                    else:found.setdefault(month,row)
        if wanted<=set(found):break
        next_links={r['url'] for r in links if '下一页' in r['text'] and '/safe/whxw/index_' in r['url']}
        if len(next_links)!=1:break
        parent=url;url=next_links.pop()
    v2={'originals':[found[m] for m in sorted(found)],'missing_months':sorted(wanted-set(found)),'duplicate_month_URLs':duplicates,
        'prior_selection_ref':read_json(OUT/'original-selection-ref.json'),'supplement_ref':bundle,'candidate_designed':False}
    for row in v1['originals']:assert next(r for r in v2['originals'] if r['month']==row['month'])==row
    write_json(OUT/'original-selection-v2.json',v2);obj=s.stage_object(OUT/'original-selection-v2.json');s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256']))==v2;write_json(OUT/'original-selection-v2-ref.json',obj)
    print(json.dumps({'selected_originals':len(found),'missing':v2['missing_months'],'duplicates':duplicates,'selection_ref':obj,'supplement_ref':bundle},ensure_ascii=False))


def originals():
    v2=read_json(OUT/'original-selection-v2.json');assert not v2['duplicate_month_URLs']
    assert not any(c['kind']=='monthly' for c in read_json(OUT/'network-calls.json')['calls'])
    for row in v2['originals']:capture(row['url'],row['parent'],'monthly',row['month'])


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['supplement','originals']);{'supplement':supplement,'originals':originals}[p.parse_args().action]()
