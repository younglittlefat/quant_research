from pathlib import Path
from datetime import datetime,timezone
import json,py_compile
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';A=R/'artifacts/research-sessions'/run;P=R/'reports'/run;C=R/'tools/research'/run;f=A/'candidates/AER245-05'
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R);s=l.status()['state'];old=read_json(A/'active-designs-v3.json');d=old['definitions'][3];assert d['trial_id'] not in s['trials'] and d['item_id']=='AER245-05' and not s['lease'];before=file_hash(f/'providers-final-v2.json')
reason='05 independent is exploration allocation prose, not a supported central mechanism classification. Prior known style family/negative precedent means variant is accurate. Failed at direction registration, zero trial/comparison/account/return. Original frozen economic formula, key, provider, targets and controls remain identical; this appended metadata correction precedes05 account/return.'
new=json.loads(json.dumps(old));new['definitions'][3]['classification']='variant';write_json(A/'active-designs-v4.json',new)
runner=(C/'runner-v3.py').read_text(encoding='utf-8-sig').replace('active-designs-v3.json','active-designs-v4.json').replace("direction-final-v2.json","direction-final-v3.json").replace("plan=read_json(folder/('plan-input-v3.json' if (folder/'plan-input-v3.json').exists() else 'plan-input-v2.json'))","plan=read_json(folder/'plan-input-v4.json')")
(C/'runner-v4.py').write_text(runner,encoding='utf-8')
review=(C/'review-v3.py').read_text(encoding='utf-8-sig').replace('active-designs-v3.json','active-designs-v4.json');(C/'review-v4.py').write_text(review,encoding='utf-8')
analyze=(C/'analyze-v3.py').read_text(encoding='utf-8-sig').replace('active-designs-v3.json','active-designs-v4.json').replace('f"三角色同609日','f"四角色同609日');(C/'analyze-v4.py').write_text(analyze,encoding='utf-8')
direction=read_json(f/'direction-final-v2.json');direction['classification']='variant';direction['difference']+=' '+reason
if 'selection_card' in direction:direction['selection_card']['classification']='variant'
write_json(f/'direction-final-v3.json',direction)
plan=read_json(f/'plan-input-v3.json');plan['selection_card']['classification']='variant';plan['memory_application']+=' '+reason;plan['data_refs'] += [session.reference(C/x) for x in ('runner-v4.py','review-v4.py','analyze-v4.py','classification-recovery.py')];plan['diagnostic_code_ref']=session.reference(C/'runner-v4.py');write_json(f/'plan-input-v4.json',plan)
assert file_hash(f/'providers-final-v2.json')==before
write_json(f/'classification-recovery.json',{'at':datetime.now(timezone.utc).isoformat(),'reason':reason,'original_direction_ref':session.reference(f/'direction-final-v2.json'),'new_direction_ref':session.reference(f/'direction-final-v3.json'),'original_plan_ref':session.reference(f/'plan-input-v3.json'),'new_plan_ref':session.reference(f/'plan-input-v4.json'),'error_ref':session.reference(A/'evaluation-05.stderr.log'),'candidate_provider_ref':session.reference(f/'providers-final-v2.json'),'zero_accounts':True,'zero_formal_trial':True,'zero_comparison':True,'candidate_formula_and_provider_unchanged':True,'no_target_recomputation':True})
(P/'candidates/AER245-05/registration-addendum.md').write_text(reason+'\n\n方向审读已覆盖本公式/控制；本修订仅中央元数据合法枚举，四角色复盘说明用新入口，不修改旧冻结provider、计划与v3脚本。\n',encoding='utf-8')
files=sorted(C.glob('*.py'));bad=[]
for p in files:
 raw=p.read_text(encoding='utf-8-sig');bad += [{'path':str(p),'index':i,'ord':ord(c)} for i,c in enumerate(raw) if ord(c)<32 and c not in '\n\r\t'];assert not bad;py_compile.compile(str(p),cfile=str(A/'compile-pre05-recovery'/(p.name+'.pyc')),doraise=True)
write_json(P/'receipts/qa-pre05-recovery.json',{'at':datetime.now(timezone.utc).isoformat(),'scan_files':len(files),'control_characters':bad,'py_compile':'passed','recovery_ref':session.reference(f/'classification-recovery.json'),'provider_byte_identity':before,'qa_scope':'Metadata enum and report rendering only. No public/economic formula/statistic change; original3+4 targeted passing tests reused, no account rerun.'})
print(json.dumps({'correction':'independent→variant','same_trial_id':d['trial_id'],'provider_identity':before,'compile_files':len(files)},ensure_ascii=False))
