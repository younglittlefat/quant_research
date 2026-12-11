from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from quant_research.continuity.session import prepare_session
s=CentralStore();h=read_json(OUT/'history.json');previous=h['previous_completed_task'];refs=[]
dest=OUT/'history/previous';dest.mkdir(parents=True,exist_ok=True)
def restore(ref,label):
    p=s.resolve(ref['sha256']);assert file_hash(p)==ref['sha256']
    d=dest/label;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes())
    refs.append({'label':label,'original':ref,'restored':str(d)})
    return read_json(p) if d.suffix=='.json' else p.read_text(encoding='utf-8')
for i in range(1,6):
    item=f'FIRE77-{i:02}';ds=[d for d in previous['deliveries'] if item in d['item_id'] and d.get('economic_review_ref')];d=ds[-1]
    m=restore(d['economic_review_ref'],item+'/economic-review.json');report=m.get('report_ref',m.get('report'))
    body=restore(report,item+'/review.md');print(item,'review bytes',len(body),flush=True)
for k in ('trials','campaigns'):
    print('PREVIOUS',k,previous.get(k),flush=True)
    for j,x in enumerate(previous.get(k,[])):
        if isinstance(x,dict):
            for z,r in x.items():
                if isinstance(r,dict) and r.get('sha256') and r.get('path'):
                    v=restore(r,f'{k}/{j}-{z}.json');print('ORIGINAL',k,j,z,v,flush=True)
restore({'path':'previouscloseout','sha256':'3ef3848e942d980036efcac7c1cf98458aeea1c00f5fce817c2faaab154f1a19'},'closeout.json')
write_json(OUT/'history-entry-originals.json',{'previous_run':previous['run_id'],'refs':refs,'previous_keys':list(previous),'selected_latest_delivery_per_item':True})
scope='本批第10/10轮FIRE78；至少五实质不同候选完整同cohort比较、全部已产生账户和失败尝试经济复盘；100万元、真实每日Base、1872继承参考、60会话形成及14槽、原科学门保持。收益前由历史与实际共同来源确定分工并经父审读。'
r=prepare_session(ledger(),resume=True,round_scope=scope)
write_json(REPORT/'scope.json',{'round_scope':scope});write_json(REPORT/'receipts/entry.json',{'run_id':RUN,'round_number':78,'branch':'codex/fire-ten-20261002-10','previous':previous['run_id'],'inherited':r['reference_inheritance'],'pre_task_time_unknown':True,'early_terminal_logs_not_saved':'initial worktree/reads/handoff/task outputs exist only in tool transcript; no fabricated raw logs'})
print('restored',len(refs),flush=True)
