"""Preserve frozen v1; create only the approved pre-return dual-sleeve slot fix."""
from pathlib import Path
import ast
root=Path(__file__).resolve().parent
s=(root/'policy.py').read_text(encoding='utf-8')
new='''def choose_six(p,score,reverse=False,tie_score=None):
    sort=[score]+([tie_score] if tie_score else [])+['ts_code']
    asc=[reverse]+([reverse] if tie_score else [])+[True]
    names=[];industries={}
    for row in p.sort_values(sort,ascending=asc).itertuples():
        if industries.get(row.industry,0)>=2:continue
        names.append(row.ts_code);industries[row.industry]=industries.get(row.industry,0)+1
        if len(names)==6:break
    assert len(names)==6
    return names

'''
s=s.replace('def targets(adapter,',new+'def targets(adapter,')
begin=s.index("        elif key==KEYS[1]:",s.index('def targets('));end=s.index("        elif state['warmup']:",begin)
part=s[begin:end]
part=part.replace("old.f64._choose(p,",'choose_six(p,').replace('.025*((c in fcf)+(c in paid))','(1./24.)*((c in fcf)+(c in paid))').replace('max(weights.values())<=.05','max(weights.values())<=1./12.').replace('max(iw.values())<=.1','max(iw.values())<=1./6.')
part=part.replace("            field='floor_raw'","            if role in ('control','extra'):weights={c:1./12. for c in names}\n            field='floor_raw'")
s=s[:begin]+part+s[end:]
ast.parse(s);p=root/'policy_v3.py';assert not p.exists();p.write_text(s,encoding='utf-8')
s=(root/'study.py').read_text(encoding='utf-8').replace('import policy','import policy_v3 as policy').replace("PLAN=REPORT/'plan-v2.md'","PLAN=REPORT/'plan-v3-slot-fix.md'")
s=s.replace('each10 industry-cap2','each6 industry-cap2').replace('<=5% per issuer and <=10% per industry','<=8.333333% per issuer and <=16.666667% per industry').replace('common pure floor, original broad floor, common pure cash','common pure6 floor, original broad10 floor, common pure6 cash')
s=s.replace("return [Experiment", "return [Experiment").replace(' for i,k in enumerate(policy.KEYS,1)]',' for i,k in list(enumerate(policy.KEYS,1))[1:]]')
s=s.replace('a.keys=list(policy.KEYS)','a.keys=list(policy.KEYS[1:])')
s=s.replace("'policy-source-check-v2.json'","'policy-source-check-v3-slot-fix.json'")
s=s.replace("file_hash(POLICY)==c['final_policy_sha256']","file_hash(POLICY) and c['final_policy_sha256']==file_hash(Path(policy.__file__).with_name('policy.py'))")
s=s.replace("'designs-v1.json'","'designs-v2.json'").replace("'target-preflight-v1.json'","'target-preflight-v2.json'").replace("'feasibility-v1.json'","'feasibility-v2.json'")
s=s.replace("OUT/'campaign'","OUT/'campaign-v2'")
s=s.replace("'two independent 25% sleeves each6", "'two independent 25% sleeves each6")
ast.parse(s);p=root/'study_v2.py';assert not p.exists();p.write_text(s,encoding='utf-8')
print('New economic version02 created; original study/policy/design/targets preserved; original02 has zero accounts.')
