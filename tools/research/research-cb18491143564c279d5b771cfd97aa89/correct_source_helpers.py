from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash,write_json
s=CentralStore();refs=[]
for name in ('financial_proof.py','history_loan_readback.py'):
    p=Path(__file__).with_name(name);sha=file_hash(p);dest=OUT/'failed-source-helpers-v1'/sha/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());s.stage_object(p,expected=sha);refs.append({'path':str(p),'sha256':sha,'preserved':str(dest)})
t=Path(__file__).with_name('financial_proof.py').read_text(encoding='utf8')
t=t.replace("on=['ts_code','end_date'],how='left',validate='many_to_one')","on=['ts_code','end_date'],how='left',validate='many_to_one',suffixes=('_inherited',''))")
Path(__file__).with_name('financial_proof_v2.py').write_text(t,encoding='utf8')
t=Path(__file__).with_name('history_loan_readback.py').read_text(encoding='utf8')
t=t.replace("original=s.resolve(sha);assert file_hash(original)==sha", "d=s.legacy_document(m['run_id'],e['logical_name']);original=Path(d['verified_path']);assert file_hash(original)==sha")
Path(__file__).with_name('history_loan_readback_v2.py').write_text(t,encoding='utf8')
write_json(OUT/'source-helper-failures.json',{'attempts':[{'helper':'financial_proof.py','error':'KeyError n_cashflow_act: inherited generic field caused merge suffixes. No proof file/no candidate accounts; explicit source suffix in v2.'},{'helper':'history_loan_readback.py','error':'Legacy SHA not registered as quant-research object; use owning central legacy_document resolver, do not infer missing original.'}],'old_helpers':refs,'targets_or_returns':False})
print('Two failed source helpers preserved; v2 correction scripts written',flush=True)
