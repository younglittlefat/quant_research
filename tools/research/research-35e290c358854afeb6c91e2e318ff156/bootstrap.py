from common import *
import shutil,json
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT)
s=session.prepare_session(l,resume=True,round_scope='2026-10-02连续十轮第7/10轮/AER251，从AER250接续。收益前历史/来源与五项草案交父审读，首项完整复盘再校准。至少五实质不同完整三情景候选及全部有账attempt六项复盘；真实Base/44ETF/50000/609曝光日/整手费用风险及原资格保持；根据实际历史调整2/2/1，独立经济驱动优先，N>=5/R=M/ready及NAS异目录回读后结案。')
assert s['previous_completed_run_id']=='research-387e53713dad4626bacb5eada2bcceba'
reading=session.stage_session(l,phase='exact_history_and_design');write_json(ART/'reading-span.json',reading)
store=CentralStore(); old=Path('D:/quant-research-cleanup/20261002/aer-ten-rounds/quant-research-aer-ten-20261002-06')/'artifacts/research-sessions/research-387e53713dad4626bacb5eada2bcceba'
with session.session_scope(l) as timer,timer.stage('reuse_verified_sources_and_verify_predecessor'):
 m=l.mandate(l.status()['state']);write_json(ART/'contract.json',m)
 names=['source-audit.json','full-source-inventory.json','current-nonprice-sources.json','selected-source-capability-v2.json','current-snapshot-manifest.json','restored-originals/return-library44.parquet','restored-originals/observed-components44.parquet','restored-originals/snapshot-etf-quotes.parquet','restored-originals/etf-basic.parquet','base-window-structure.json','actual-source-audit.json']
 rows=[]
 for name in names:
  p=old/name
  if not p.exists():continue
  sha=file_hash(p);src=store.resolve(sha);dest=ART/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest);assert file_hash(dest)==sha;rows.append({'name':name,'original':str(p),'ref':ref(dest)})
 from quant_research.continuity.session import task_progress
 h=l.handoff(compact=True)
 oldsession=read_json(old/'session.json');oldsession=oldsession.get('session',oldsession)
 assert oldsession['status']=='completed'
 oldprogress=read_json(old/'final-progress.json') if (old/'final-progress.json').exists() else None
 write_json(REPORT/'receipts/bootstrap.json',{'session':s,'predecessor_session':ref(old/'session.json'),'predecessor_status':oldsession['status'],'predecessor_progress':oldprogress,'handoff':h,'sources':rows})
 print(json.dumps({'run':RUN,'round_key':s['round_key'],'round_number':s['round_number'],'previous':s['previous_completed_run_id'],'predecessor':oldsession['status'],'lease':h['lease'],'pending':h['pending_trials'],'reading':reading,'sources':len(rows)},ensure_ascii=False))