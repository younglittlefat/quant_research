from common import *
import json
p=CODE/'analyze.py';s=p.read_text(encoding='utf8');line=next(z for z in s.splitlines() if z.startswith('  changes={'));change=line.strip()
for j in range(5):change=change.replace('P.KINDS['+str(j)+']:', 'P.KINDS['+str(j)+']:lambda:')
helper='\ndef judgment_change(kind,gaps,pp):\n '+change+'\n return changes[kind]()\n'
s=s.replace("assert set(NOTES)==set(P.KINDS)","assert set(NOTES)==set(P.KINDS)"+helper).replace(line+'\n','').replace("changes[D['kind']]","judgment_change(D['kind'],gaps,pp)");(CODE/'analyze_v2.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'review.py').read_text(encoding='utf8').replace("refs.append(session.reference(ROOT/'tools/research'/RUN/'analyze.py'))","refs += [session.reference(ROOT/'tools/research'/RUN/n) for n in ('analyze.py','analyze_v2.py','test_decision_branches_v2.py')]\n  refs.append(session.reference(REPORT/'receipts/analysis-repair-qa.json'))")
(CODE/'review_v2.py').write_text(s,encoding='utf8',newline='\n')
write_json(ART/'analysis-repair-input.json',{'original_analysis_ref':ref(p),'new_analysis_ref':ref(CODE/'analyze_v2.py'),'original_review_ref':ref(CODE/'review.py'),'new_review_ref':ref(CODE/'review_v2.py'),'failure_log_ref':ref(ART/'analysis-1.stderr.txt'),'failure_command_ref':ref(ART/'analysis-1.command.json'),'affected_layer':'economic prose rendering only; eager dict evaluated unrelatedkindcontrols','accounts_recomputed':0,'provider_ref_preserved':ref(CODE/'provider.py'),'original_first_qa_ref':ref(REPORT/'receipts/qa-before-first-account.json')})
