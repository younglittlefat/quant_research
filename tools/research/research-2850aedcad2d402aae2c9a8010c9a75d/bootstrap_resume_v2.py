from pathlib import Path
import json
from quant_research.adapters.storage import write_json
from quant_research.adapters.central import CentralStore
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path(__file__).resolve().parents[3]
RUN=Path(__file__).resolve().parent.name
LANE="adaptive_etf_rotation"
l=MySQLResearchLedger(LANE,workspace=ROOT)
store=CentralStore()
previous,revision=store.latest_completed_session(LANE)
assert previous["run_id"]=="research-fa91d164b6894a8398922c288d751f17",previous["run_id"]
assert previous["status"]=="completed" and previous["round_number"]==252
h=l.handoff(compact=True)
assert h["lease"] is None and not h["pending_trials"]
s=session.prepare_session(l,resume=True,run_id=RUN,goal="2026-10-02十轮自适应ETF研究第9轮：寻找足以替代每日部署的策略证据",round_scope="本批第9/10轮，从精确AER252 completed接续；收益前核真实历史、来源、单位时点和交易可行性，至少五个实质不同经济问题草案交父审读后冻结。候选均按真实Base、50000空仓、609已曝光会话、44ETF合同与原风险63Cov/maxgross1/整手费用延迟执行完整三景，所有已回测attempt六项复盘100%；默认2改进2探索1灵活可依据历史收益前调整，不以控制、预筛或修复凑数。N>=5、R=M、ready及NAS异目录回读、零lease/pending后结案交父；正式晋级条件具备则沿原入口推进，否则保留Base与未来确认缺口，不改生产。")
ART=ROOT/"artifacts/research-sessions"/RUN
REPORT=ROOT/"reports"/RUN
reading=session.stage_session(l,phase="exact_history_source_and_design")
write_json(ART/"reading-span.json",reading)
write_json(ART/"contract.json",l.mandate(l.status()["state"]))
write_json(REPORT/"receipts/bootstrap.json",{"session":s,"latest_completed":{"run_id":previous["run_id"],"round_number":previous["round_number"],"status":previous["status"],"revision":revision,"closeout_ref":previous["closeout_ref"]},"handoff":h,"reading":reading,"setup_gap":"环境检查、主库/skill阅读及worktree创建在正式task前；未纳入任务时钟，不倒填。"})
print(json.dumps({"run":RUN,"round":s["round_number"],"previous":s["previous_completed_run_id"],"lease":h["lease"],"pending":h["pending_trials"],"reading":reading},ensure_ascii=False))
