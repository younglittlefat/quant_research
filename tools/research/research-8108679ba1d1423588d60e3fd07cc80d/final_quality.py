from common import *
import json,subprocess
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('final_quality_and_failure_inventory'):
 cmds=[]
 for p in sorted(ART.glob('*.command.json')):
  x=read_json(p);cmds.append({'label':p.name[:-13],'exit_code':x['exit_code'],'start':x['start'],'end':x['end'],'command_ref':ref(p),'stdout_ref':x['stdout_ref'],'stderr_ref':x['stderr_ref']})
 fails=[x for x in cmds if x['exit_code']!=0]
 frozen=read_json(ART/'frozen-designs.json');refs=[]
 for d in frozen['definitions'][1:]:
  p=ART/'candidates'/d['item_id']/'registered-plan.json';r=read_json(p)
  for x in r['data_refs']:
   if x['path'].startswith(str(CODE)) and Path(x['path']).name in ('provider.py','group_check.py','analyze.py','mechanism_audit.py','multi_control_evaluation.py','test_boundaries.py','runner.py','review.py','common.py'):
    assert file_hash(Path(x['path']))==x['sha256'];refs.append(x)
 z=subprocess.run(['git','-C',str(ROOT),'diff','--name-only','--','src','tools/aer_development_evaluation.py','tools/aer_a12_decomposition.py','tools/closeout.py'],capture_output=True,text=True,encoding='utf8');assert z.returncode==0 and not z.stdout.strip();matrix=read_json(REPORT/'receipts/economic-matrix.json');assert len(matrix['rows'])==5
 receipts={n:ref(REPORT/'receipts'/n) for n in ('qa-before-first-account-v2.json','qa-before-06.json','qa-final-compile.json','rejected-01-capital.json')}
 out={'run_id':RUN,'base_commit':'470ba83cf226b07cdd92bb43a9f7545a9fa3f514','environment':'initial conda run -n mxd_yolo3 python -c import sys,cv2 exit0; quantitative Python is D:/git/quant-research/.venv/Scripts/python.exe -B inside mxd_yolo3, explicit worktree PYTHONPATH/UTF8/no-bytecode','recorded_commands':cmds,'failures_retained':fails,'failure_scope':'bootstrap same-name SHA collision resolved by SHA-directory v2; analyze and setup06 syntax corrected before their accounts with source snapshots retained; frozen01 matched new_trade capital fail zero accounts/N0; all original logs retained','qa_receipts':receipts,'economic_public_code_unchanged':True,'frozen02_to05_source_refs_unchanged':list({x['sha256']:x for x in refs}.values()),'no_unchanged_test_rerun':'5 provider boundary tests and06 three new Decimal direction tests passed; later prose/source metadata and final assembly compile only','compile_qa_ref':receipts['qa-final-compile.json'],'new_account_role_paths':matrix['actual_new_role_paths'],'reused_account_role_paths':matrix['actual_reused_role_paths'],'formal_unique_ids':matrix['formal_unique_account_ids'],'history_scope_note02_ref':ref(REPORT/'candidates/AER254-02/history-scope-note.md'),'old_qa_source_preservation':'Freeze06 metadata-only predecessor byte snapshot included under artifacts freeze06-before-source-metadata.py; syntax originals preserved; support resolves all historic QA refs by original SHA.'}
 write_json(REPORT/'receipts/final-quality-and-failure-inventory.json',out);print(json.dumps({'commands':len(cmds),'failed':len(fails),'formal_role_paths':matrix['formal_role_paths'],'public_economic_changed':False}))
