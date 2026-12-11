from common import *
import py_compile
s=(CODE/'zero_precision.py').read_text(encoding='utf-8-sig')
s=s.replace("a=read_json(rp/'analysis.json');note=", "a=read_json(rp/'analysis.json');zz=[z for z in old['rows'] if z['role']=='information' and z['positive_target_zero_holding_days']>0];oldnote='；'.join(z['scenario']+'/'+z['instrument']+f\"正目标零仓{z['positive_target_zero_holding_days']}日：\"+str(z['reason_days']) for z in zz) or '候选必要源载体无正目标零仓日';newnote='；'.join(z['scenario']+'/'+z['instrument']+f\"全部零仓{z['zero_holding_days']}=无正目标{z['no_positive_target_zero_days']}+正目标零仓{z['positive_target_zero_holding_days']}日，正目标子集原因\"+str(z['positive_target_reason_days']) for z in rows if z['role']=='information' and z['positive_target_zero_holding_days']>0) or '候选源载体没有正目标零仓日';a['cost_and_exposure']=a['cost_and_exposure'].replace(oldnote,newnote);note=")
s=s.replace('-v2','-v3').replace('v2.json','v3.json').replace('v2.md','v3.md')
(CODE/'zero_precision_v3.py').write_text(s,encoding='utf8',newline='\n');py_compile.compile(str(CODE/'zero_precision_v3.py'),cfile=str(ART/'zero_precision_v3.pyc'),doraise=True)
print('new denominator template prepared; will run only after main batch finishes')
