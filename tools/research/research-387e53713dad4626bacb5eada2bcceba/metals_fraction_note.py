from common import *
import py_compile,json,pandas as pd
p=CODE/'finalize.py';s=p.read_text(encoding='utf8');needle="'03在546个ready形成日"
addition="'04原父目标同源精确重放0差；info对其三景净差-0.024/-0.048/-1.085pp，普通仅省约8元、成本/T2费用反增，未证明删OLS节费。527 ready中info生产企业份额.3/.7为313/214日，matched382/145日，两者份额都切换61次；两腿无序篮子不变（0次）与实际主导持仓普通34/成本36/T2 36次是不同数量。Base有效13/12达门但1pp功效约1.95%；matched有效10、功效51.6/56.0%，四门全false。', '', "
s=s.replace(needle,addition+needle);p.write_text(s,encoding='utf8',newline='\n');py_compile.compile(str(p),cfile=str(ART/'finalize.metals-note.pyc'),doraise=True)
rp=REPORT/'candidates/AER250-04';f=ART/'candidates/AER250-04';rows={}
for role in ('information','matched'):
 r=pd.read_parquet(f/('target-receipt-'+role+'.parquet'));r=r.loc[r.risk_ready];q=r.producer_fraction;rows[role]={'ready':len(r),'producer_fraction_days':{str(k):int(v) for k,v in q.value_counts().items()},'fraction_changes':int(max(0,q.ne(q.shift()).sum()-1)),'raw_receipt_ref':ref(f/('target-receipt-'+role+'.parquet'))}
write_json(rp/'fraction-state-summary.json',{'roles':rows,'note':'fraction changes are not unordered basket changes, native dominance switches or independent eventblocks; source-ready accounting only','exact_parent_replay_ref':ref(f/'exact-original-parent-replay.json')});print(json.dumps(rows))
