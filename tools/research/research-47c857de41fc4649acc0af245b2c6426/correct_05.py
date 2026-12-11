"""AER222-05 factual correction: all raw breakouts versus capped equity bonus dates."""
from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-47c857de41fc4649acc0af245b2c6426';LANE='adaptive_etf_rotation'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
folder=REPORT/'candidates/AER222-05';out=ART/'candidates/AER222-05/evaluation'
old=read_json(folder/'analysis.json');analysis=dict(old)
analysis['decision']='冻结波动/正趋势突破条件共触发42个形成日，候选与控制目标向量在全部42日不同，实际持仓及NAV也从2022-04-07开始分叉。风险方差封顶把大多数名义额外权益预算转成少持国债、多留现金；封顶后权益目标增量超过1个百分点仅两日。因此这是一项真实实施的独特组合比较，但对“增加权益是否获得突破收益”的直接证据很弱。普通年化-2.646%对固定控制-2.329%，成本-4.558%对-3.868%，T+2 -1.606%对-1.267%，风险也略差。不替换Base或认证研究Base；只关闭本次精确定义的经济实现。'
analysis['pnl_drivers']='普通候选159915净亏3401.49元，比固定控制亏3248.66元多亏152.83元；511260净贡献1490.38元对1706.75元又少216.37元，共同Base预热贡献相同。突破原始条件在2022年17日、2023年25日触发，但日更方差封顶使42日中多数以削减国债/增加现金体现，仅2023-07-13/14的权益目标增量超过1个百分点。2022收益已经从2022-04-07原生持仓分叉，不能只归因2023两日加股。候选全期159915占各资产绝对净贡献和50.16%，新规则期87.15%；此分母不是组合净利润或突破增量利润。'
analysis['risk_and_regimes']='候选普通波动2.786%高于控制2.771%，回撤-8.491%深于控制-7.824%，Sharpe-0.948对-0.837。2021下半年两者均-1.542%；2022候选-2.772%对-2.521%，目标先于2022-04-06分叉，T+1原生持仓/NAV在04-07首先不同；2023候选-2.093%对-1.576%。相对控制最差20日2023-06-16至07-17主动日收益和-0.598%。年份和窗口是已暴露路径诊断，不是独立确认。'
analysis['cost_and_exposure']='全609会话候选现金50.152%、固定控制48.514%，差+1.638个百分点；159915均重10.149%对10.140%、511260为38.558%对40.205%。新规则2021-10-08后545日现金54.887%对53.056%，差+1.831个百分点；权益11.340%对11.330%、国债33.773%对35.614%。原始突破条件在42个形成日把权益名义预算从20%提到50%，但同日Base方差封顶常令候选总仓位明显缩小：权益目标增量>1pp仅2日，而国债目标下降>1pp为42日。普通119笔、原生总费1108.89元，对照97笔、953.00元；20bps费用3696.33元对3211.59元。费用已入净损益；公共分类unknown保留，只解释冻结载体。'
analysis['controls_and_qualification']='逐信号核验：原formation receipt有42个breakout=True日（2022年17、2023年25）；全部42日总目标向量和国债目标与固定控制有实质差异，最早2022-04-06。普通原生持仓和NAV从2022-04-07分叉，T+2从04-08分叉。2023-07-13/14仅是封顶后权益目标增量>1pp的两日；普通7月13日信号候选买159915共8600股、控制2000股，对齐7月14日多持6600股。v2候选159915 new_trade和511260 holding、控制两项holding均通过，但绝大多数权益买入是双方都有的20%基础仓，不能充突破增量。event_blocks_v2相对Base/控制目标事件25/6，普通有效成交14/5、活动545/424日；对控制原1pp功效97.955%却缺12次目标/有效事件，对Base仅2.114%。42个形成日不是42个独立事件；原PIT/容量/未来确认缺口仍在。'
for key in analysis:
 assert isinstance(analysis[key],str)
write_json(folder/'analysis-correction.json',analysis)
orig=(folder/'review.md').read_text(encoding='utf-8')
for key in analysis:
 if analysis[key]!=old[key]:
  assert old[key] in orig,key
  orig=orig.replace(old[key],analysis[key])
header='# 波动突破规则：触发日与实际加股口径更正\n\n原review.md、analysis.json和mechanism-audit.json保留原字节。原文“仅两信号日”实际是封顶后权益目标增量>1pp的日数；冻结规则触发42日，并从2022年开始改变目标、原生持仓及NAV。更正只改解释，不改账户、冻结计划或中央评价器。\n\n'
(folder/'review-correction.md').write_text(header+orig,encoding='utf-8')
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('economic_review_correction'):
 refs=[session.reference(folder/'review.md'),session.reference(folder/'economic-review.json'),
  session.reference(folder/'mechanism-audit.json'),session.reference(folder/'mechanism-audit-correction.json'),
  session.reference(out/'development-review.json'),session.reference(out/'result.json')]
 correction=session.economic_review(l,trial_id='AER222-VOLATILITY_BREAKOUT-DEVELOPMENT',
  report_ref=session.reference(folder/'review-correction.md'),analysis=analysis,evidence_refs=refs,
  output=folder/'economic-review-correction.json')
 session.record_delivery(l,item_id='AER222-05-review-correction',trial_id='AER222-VOLATILITY_BREAKOUT-DEVELOPMENT',
  classification='variant',status='completed',result_ref=session.reference(out/'result.json'),
  economic_review_ref=correction)
 print(json.dumps({'correction':correction,'progress':{k:v for k,v in session.task_progress(l).items() if k in ('N','M','R','ready')}},ensure_ascii=False))
