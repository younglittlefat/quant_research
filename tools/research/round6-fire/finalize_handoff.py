"""Leave the original FIRE task open with precise remaining reference work."""
from pathlib import Path
import json
import shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT=Path(__file__).resolve().parents[3]
REPORT=ROOT/'reports/round6-fire'
ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
ledger.decide({'mode':'waiting_data',
    'reason':'Round6研究N/M/R=5/5/5且经济复盘100%，但12身份全矩阵未达。部署Base156/156、511010国债96/156；Top10旧排名存在资金/费用/日期/未执行容量差异，不可直接冻结名单。所有已有账户已复盘归档，不成功closeout。',
    'next_action':'从已登记BFI33/34目标账定点恢复，确认形成/成交日期，冻结透明同cohort候选池并合法原生执行后排序；解决国债10个cohort首日期初全额与1%ADV冲突；复用已完成账户。',
    'resume_condition':'旧目标账和策略身份/日期/费用语义恢复且排序池、共同合法执行口径冻结后继续Top10；国债有合法全覆盖载体或用户明确批准经济口径变更后补60缺格。原任务继续，不init/reset；生产不变。'})
body,path,_=session.load_session(ledger)
progress=session.task_progress(ledger)
write_json(REPORT/'receipts/task-progress-final.json',progress)
state=ledger.status()['state']
write_json(REPORT/'receipts/final-state.json',{
    'run_id':body['run_id'],'session_status':body['status'],'lane_mode':state['mode'],
    'active_version':state['active_version'],'lease':state['lease'],'trials':len(state['trials']),
    'started_at':body['started_at'],'timing_path':body['timing_path'],
    'runtime_location':body['runtime_location'],'next_action':state['next_action'],
    'resume_condition':state['resume_condition'],'N':progress['N'],'M':progress['M'],'R':progress['R'],
    'economic_review_rate':progress['economic_review_rate'],'candidate_gate_ready':progress['ready'],
    'whole_reference_goal_complete':False,'closeout_called':False})
logs=[]
for name in session.task_logs(body,path):
    p=Path(name)
    if p.is_file():
        obj=ledger.store.stage_object(p);ledger.store.register_objects([obj])
        assert file_hash(ledger.store.resolve(obj['sha256']))==obj['sha256']
        new=str(p).replace(str(ROOT),'D:\\git\\quant-research') if p.is_relative_to(ROOT) else str(p)
        logs.append({'original_path':str(p),'sha256':obj['sha256'],'bytes':p.stat().st_size,
                     'main_path':new,'mapping_needed':new!=str(p)})
        if p.name=='timing-links.jsonl':
            shutil.copyfile(p,REPORT/'receipts/timing-links.original.jsonl')
write_json(REPORT/'receipts/clock-handoff.json',{'run_id':body['run_id'],'logs':logs,
    'instruction':'Preserve original main timing.jsonl; append relocated worker links on main after copy-by-SHA. Keep the original link bytes archived; do not reset or infer missing time.'})
print(json.dumps(read_json(REPORT/'receipts/final-state.json'),ensure_ascii=False),flush=True)
