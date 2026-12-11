from common import *
from quant_research.adapters.storage import read_json,write_json
import json
rows=[]
for d in sorted((OUT/'history/legacy-supplement').glob('*/database-projection.json')):
 b=read_json(d);s=json.dumps(b,ensure_ascii=False);contexts=[]
 for word in ('共偏度','coskew','少数股东','minority','递延所得税','deferred_tax','营运','投资现金','取得子公司'):
  i=0;count=0
  while count<8:
   j=s.find(word,i)
   if j<0:break
   contexts.append({'word':word,'context':s[max(0,j-400):j+1000]});i=j+len(word);count+=1
 print('READ CURRENT CONTENT',b.get('run_id'),b.get('logical_name'),'bodykeys',list(b.get('body',{})),'contexts',contexts,flush=True)
 rows.append({'path':str(d),'run_id':b.get('run_id'),'logical_name':b.get('logical_name'),'contexts':contexts})
write_json(OUT/'history-projection-read.json',{'rows':rows,'boundary':'read actual content projection; source capture snippets are not strategy definitions; unknown old frozen bytes and truncated retrieval coverage remain'})
