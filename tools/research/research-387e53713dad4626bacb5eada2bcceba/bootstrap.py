from common import *
import shutil,json
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT)
s=session.prepare_session(l,resume=True,round_scope='第6/10轮从AER249接续，收益前精确历史/来源核验并由父读草案；围绕每日Base未决弱点或不同风险溢价/分散/资本逻辑开展至少5个实质不同的完整三情景候选。真实44ETF Base、50000空仓、609曝光cohort、原风险/费用/整手/实施与科学门保持；全部有账attempt六项复盘、N>=5/R=M/ready及NAS回读后结案。默认2/2/1仅为初始框架，依据历史可在收益前调整；不重复TEN90相邻过滤。')
reading=session.stage_session(l,phase='exact_history_and_design')
write_json(ART/'reading-span.json',reading)
store=CentralStore(); old=Path('D:/quant-research-cleanup/20261002/aer-ten-rounds/quant-research-aer-ten-20261002-05')/'artifacts/research-sessions/research-41c5baf08bbc46178e128f78a08d5189'
with session.session_scope(l) as timer,timer.stage('reuse_verified_source_audit'):
 m=l.mandate(l.status()['state']);write_json(ART/'contract.json',m)
 names=['source-audit.json','full-source-inventory.json','current-nonprice-sources.json','selected-source-capability-v2.json','current-snapshot-manifest.json','restored-originals/return-library44.parquet','restored-originals/observed-components44.parquet','restored-originals/snapshot-etf-quotes.parquet','restored-originals/etf-basic.parquet']
 rows=[]
 for name in names:
  p=old/name;sha=file_hash(p);src=store.resolve(sha);dest=ART/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest);assert file_hash(dest)==sha;rows.append({'name':name,'original':str(p),'ref':ref(dest)})
 write_json(REPORT/'receipts/source-reuse.json',{'previous':s['previous_completed_run_id'],'source_sha_reused':rows,'candidate_targets_or_returns_computed':False})
 print(json.dumps({'run':RUN,'round':s['round_number'],'reading':reading,'sources':rows},ensure_ascii=False))
