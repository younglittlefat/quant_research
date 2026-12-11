"""AER222-02 human-text PnL correction; immutable original retained."""
from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-47c857de41fc4649acc0af245b2c6426';LANE='adaptive_etf_rotation'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
folder=REPORT/'candidates/AER222-02';out=ART/'candidates/AER222-02/evaluation'
old=read_json(folder/'analysis.json');analysis=dict(old)
analysis['pnl_drivers']=analysis['pnl_drivers'].replace('普通候选净利润约2724元，控制约2564元。','普通候选净利润2743.48元，控制2583.30元。')
assert analysis['pnl_drivers']!=old['pnl_drivers']
write_json(folder/'analysis-correction.json',analysis)
orig=(folder/'review.md').read_text(encoding='utf-8')
assert '普通候选净利润约2724元，控制约2564元。' in orig
head='# 双权益方向一致性约束股债预算：经济复盘金额更正\n\n原 review.md 与 analysis.json 保留原字节。仅正文两个净利润近似数字更正，原生账户、候选/控制差额、试验身份及资格判断均未变。\n\n'
(folder/'review-correction.md').write_text(head+orig.replace('普通候选净利润约2724元，控制约2564元。','普通候选净利润2743.48元，控制2583.30元。'),encoding='utf-8')
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('economic_review_correction'):
 refs=[session.reference(folder/'review.md'),session.reference(folder/'economic-review.json'),
  session.reference(out/'development-review.json'),session.reference(out/'result.json')]
 correction=session.economic_review(l,trial_id='AER222-BREADTH_CONCORDANCE-DEVELOPMENT',
  report_ref=session.reference(folder/'review-correction.md'),analysis=analysis,
  evidence_refs=refs,output=folder/'economic-review-correction.json')
 session.record_delivery(l,item_id='AER222-02-review-correction',trial_id='AER222-BREADTH_CONCORDANCE-DEVELOPMENT',
  classification='variant',status='completed',result_ref=session.reference(out/'result.json'),
  economic_review_ref=correction)
 print(json.dumps({'correction':correction,'progress':{k:v for k,v in session.task_progress(l).items() if k in ('N','M','R','ready')}},ensure_ascii=False))
