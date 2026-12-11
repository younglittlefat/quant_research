from study import *
from quant_research.adapters.central import CentralStore
folder=REPORT/'candidates/FIRE72-01';s=CentralStore();refs=[]
for name in ('review.md','judgment.json'):
    p=folder/name;digest=reference(p)['sha256'];dest=OUT/'first-review-preserved'/digest/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());s.stage_object(p,expected=digest);refs.append(reference(p)|{'preserved':str(dest)})
j=read_json(folder/'judgment.json');j['mechanism']='高选Pearson(loss_left,log(CNY amount_right))；同期同号control是Pearson(loss_right,log(CNY amount_right))；同池旧F71 parent是-Pearson(log(CNY amount_left),loss_right)，只有extra是未取log的原始CNY金额左端均值。不是原始CNY金额Pearson。与旧父同时换时间箭头与符号；不证明因果/资金回补，前两共同暖机。'
write_json(folder/'judgment-amount-log-v2.json',j)
write_json(folder/'explanation-correction.json',{'reason':'Parent original-book acceptance passed; precise log amount versus raw CNY mean distinction added to first-review mechanism paragraph. Numerical conclusion and candidate accounts unchanged.','old_refs':refs,'revised_judgment_ref':reference(folder/'judgment-amount-log-v2.json'),'new_accounts':0,'full_old_review_preserved':True})
p=ROOT/'tools/research'/RUN/'summary.py';t=p.read_text(encoding='utf8').replace("j=read_json(REPORT/'candidates'/item/'judgment.json')","revision='-amount-log-v2' if item=='FIRE72-01' else '';j=read_json(REPORT/'candidates'/item/('judgment'+revision+'.json'))").replace("reference(REPORT/'candidates'/item/'review.md')","reference(REPORT/'candidates'/item/('review'+revision+'.md'))")
t=t.replace("for r in rows:lines.append(f\"| [{r['item_id']}](candidates/{r['item_id']}/review.md)","for r in rows:lines.append(f\"| [{r['item_id']}](candidates/{r['item_id']}/review{'-amount-log-v2' if r['item_id']=='FIRE72-01' else ''}.md)")
p.write_text(t,encoding='utf8');print('Original registered review andjudgment preserved; precise log-amount explanation linked, no account recompute',flush=True)
