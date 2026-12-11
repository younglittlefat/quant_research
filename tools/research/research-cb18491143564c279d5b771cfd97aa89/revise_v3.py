from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,file_hash
s=CentralStore();refs=[]
for p in (Path(__file__).with_name('sources_v2.py'),Path(__file__).with_name('source_audit_v2.py'),OUT/'source-audit-v2.json'):
    digest=file_hash(p);dest=OUT/'direction-v2-source-preserved'/digest/p.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());assert file_hash(dest)==digest
    s.stage_object(p,expected=digest);refs.append({'path':str(p),'sha256':digest,'preserved':str(dest)})
write_json(OUT/'direction-v2-source-preservation.json',{'references':refs,'zero_targets':True,'zero_candidate_accounts':True,'reason':'Replace rejected payroll denominator candidate with daily credit borrowing/repayment correlation; original source correction kept.'})
t=Path(__file__).with_name('sources_v2.py').read_text(encoding='utf8')
t=t.replace("'payroll_sales_response'","'loan_coupling'").replace("balance=mat(margin,'rzye')","balance={k:mat(margin,k) for k in ('rzye','rzmre','rzche')}")
t=t.replace("if key==KEYS[2] else day","if key in (KEYS[2],KEYS[4]) else day").replace("b=balance[np.ix_(idx,js)];bp=balance[np.ix_(idx-1,js)]","b=balance['rzye'][np.ix_(idx,js)];bp=balance['rzye'][np.ix_(idx-1,js)]")
t=t.replace("    if key==KEYS[3]:keep&=(v&(gap<0)).sum(0)>=15", """    if key==KEYS[3]:keep&=(v&(gap<0)).sum(0)>=15
    if key==KEYS[4]:
        b=balance['rzye'][np.ix_(idx,js)];bp=balance['rzye'][np.ix_(idx-1,js)]
        new=balance['rzmre'][np.ix_(idx,js)];repay=balance['rzche'][np.ix_(idx,js)]
        v&=np.isfinite(b)&np.isfinite(bp)&(b>0)&(bp>0)&np.isfinite(new)&np.isfinite(repay)&(new>=0)&(repay>=0)
        pairs=v[1:]&v[:-1];keep&=(v.sum(0)>=90)&(pairs.sum(0)>=60);fields['pairs']=pairs
        br=np.where(v,new/bp,np.nan);rr=np.where(v,repay/bp,np.nan)
        for x in (br,rr,np.where(v,new,np.nan),np.where(v,repay,np.nan)):keep&=np.nanstd(x,axis=0)>0
        fields.update({'loan_borrow':new,'loan_repay':repay,'loan_borrow_rate':br,'loan_repay_rate':rr,'margin_change':np.where(v,b/bp-1,np.nan),'margin_balance':b,'margin_prior_balance':bp})""")
t=t.replace("'margin_cutoff_prior_session':key==KEYS[2]","'margin_cutoff_prior_session':key in (KEYS[2],KEYS[4])").replace("(KEYS[0],KEYS[2],KEYS[3])","(KEYS[0],KEYS[2],KEYS[3],KEYS[4])").replace("if key in (KEYS[1],KEYS[4]):return financial","if key==KEYS[1]:return financial")
Path(__file__).with_name('sources_v3.py').write_text(t,encoding='utf8')
t=Path(__file__).with_name('policy.py').read_text(encoding='utf8').replace('from sources import','from sources_v3 import')
t=t.replace("p['parent_raw']=np.nanmean(np.where(g<0,h,np.nan),axis=0)","p['parent_raw']=-np.nanvar(g+h,axis=0)")
start=t.index('        delta=p.p_income_revenue-p.prior_p_income_revenue')
end=t.index('    else:raise KeyError(key)',start)
t=t[:start]+"""        v=z['valid'];br=np.where(v,z['loan_borrow_rate'],np.nan);rr=np.where(v,z['loan_repay_rate'],np.nan)
        new=np.where(v,z['loan_borrow'],np.nan);repay=np.where(v,z['loan_repay'],np.nan)
        p['candidate_raw']=-corr(br,rr);p['control_raw']=-corr(new,repay)
        p['parent_raw']=-np.nanmean(np.minimum(br,rr),axis=0);p['extra_raw']=-np.nanmean(np.abs(z['margin_change']),axis=0)
"""+t[end:]
start=t.index('            elif key==KEYS[4]:');end=t.index("            assert available_at<=day",start)
t=t[:start]+"            elif not state['warmup']:available_at=max(available_at,day)\n"+t[end:]
Path(__file__).with_name('policy_v2.py').write_text(t,encoding='utf8')
print('v2 source originals preserved; sources_v3 and uncalled policy_v2 written',flush=True)
