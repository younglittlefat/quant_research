from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
p=read_json(OUT/'designs.json');refs=[]
def visit(v):
    if isinstance(v,dict):
        if set(('path','sha256'))<=set(v):
            q=Path(v['path']);assert q.is_file()and file_hash(q)==v['sha256'],v;refs.append(v)
        else:
            for z in v.values():visit(z)
    elif isinstance(v,list):
        for z in v:visit(z)
visit(p);write_json(REPORT/'receipts/frozen-identity-final-check.json',{'run_id':RUN,'all_matched':True,'designs_ref':reference(OUT/'designs.json'),'verified_frozen_refs':refs,'scope':'Frozen definitions/source/plan/code refs still match exact localbytes after accounts/reports; helper reporting never modifies native books.'});print('FIRE76 frozen definition bytes still match',len(refs),flush=True)
