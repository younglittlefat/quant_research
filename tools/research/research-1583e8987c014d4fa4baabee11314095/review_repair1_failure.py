"""Preserve the zero-account output-directory implementation failure."""
from pathlib import Path
import json,sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN/'candidates/AER235-02-R1'
CODE=ROOT/'tools/research'/RUN;TID='AER235-DURATION_COST_HURDLE-DEVELOPMENT-REPAIR1'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
t=l.status()['state']['trials'][TID]
assert t['status']=='blocked' and t['outcome']['status']=='infrastructure_failure'
out=ART/'candidates/AER235-02-R1/evaluation'
assert not out.exists()
text='''# AER235-02-R1 零账户工程失败复盘

该关联修订已登记，但运行脚本漏建 evaluation 输出目录，原生评价器第一次写目标 parquet 时失败。没有产生新账户或新收益，也没有对修订后九角色做经济比较。旧AER235-02四账户、部分经济复盘及成交笔数勘误均保留。

假设与历史判断：只修十年债 participation 从 new_trade 到 holding；原经济公式、迟滞阈值和父控制不变。
盈亏来源：本尝试没有新账户或收益，不能引用旧四账户收益代表修订结果。
风险与阶段：无九角色、成本或延迟结果；无新增风险判断。
费用与暴露：零新增成交、费用和持仓。原候选仅一次目标由十年切五年仍是已知限制。
控制、参与和资格：原 REPAIR1 状态 blocked；输出目录缺失属于执行脚本错误，修复不能改经济定义或把本尝试算独立候选。
研究决策：保留工程失败，建立已声明目录并以REPAIR2关联原失败完成同一经济比较。即使成功，单方向一次切换不能证明双向迟滞有效；原PIT、开盘容量、功效与未来确认门不放宽。
'''
REPORT.mkdir(parents=True,exist_ok=True)
(REPORT/'review-zero-account-failure.md').write_text(text,encoding='utf-8',newline='\n')
a={'hypothesis':'只修参与声明，原经济问题未变。','pnl_drivers':'零新增账户，无法判断盈亏。',
   'risk_and_regimes':'零新增账户，无法判断风险或压力。','cost_and_exposure':'零新增成交、费用和持仓。',
   'controls_and_qualification':'漏建输出目录，写目标 parquet 前失败，零账户，原 trial 受阻。',
   'decision':'保留工程失败，以同经济定义 REPAIR2 建目录并完成九角色；原旧四账户和勘误不改。'}
write_json(REPORT/'analysis-zero-account-failure.json',a)
with session.session_scope(l) as timer,timer.stage('failure_review'):
 refs=[session.reference(REPORT/'plan.md'),session.reference(CODE/'run_repair_02.py'),session.reference(ART/'repair-02-record.json')]
 er=session.economic_review(l,trial_id=TID,report_ref=session.reference(REPORT/'review-zero-account-failure.md'),
    analysis=a,evidence_refs=refs,output=REPORT/'economic-review-zero-account-failure.json')
 session.record_delivery(l,item_id='AER235-02-R1-zero-account',trial_id=TID,classification='variant',status='blocked',
    result_ref=session.reference(REPORT/'review-zero-account-failure.md'),economic_review_ref=er)
 summary={'ref':session.reference(REPORT/'review-zero-account-failure.md'),'scope':'Zero new accounts; output directory missing before target parquet.'}
 l.reflect({'trial_id':TID,'observed':a['controls_and_qualification'],'explanation':a['decision'],
    'next_action':'Register REPAIR2 with output directory creation, same economics and provider bytes.',
    'memory_application':'AER232-02 history and AER235-02 original four-account failed attempt remain; this zero-account engineering failure adds no economic evidence.',
    'failure_boundary':'Zero new accounts; no repaired strategy outcome or qualification.',
    'learning_refs':[er,session.reference(REPORT/'review-zero-account-failure.md')],
    'asset_attribution':summary,'regime_attribution':summary,'bad_windows':summary,'concentration':summary,
    'information_clock':'No execution; original frozen T-close and T+1/T+2 plan preserved.',
    'control_findings':summary})
 progress=session.task_progress(l);write_json(ART/'progress.json',progress)
print(json.dumps({k:progress[k] for k in ('N','M','R','ready')},ensure_ascii=False))
