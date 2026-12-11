from pathlib import Path
import json
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.delivery import inspect_comparison
from quant_research.continuity.implementation import inspect_participation
from quant_research.core.evaluation import metrics
ROOT=Path.cwd(); RUN='research-3ca2a28961a14363ab020bab0fbc892d'; TID='AER226-BOND_EQUITY_RISK_SHARE-FIXED_BOND-DEVELOPMENT'
ART=ROOT/'artifacts/research-sessions'/RUN; REPORT=ROOT/'reports'/RUN/'candidates/AER226-06'; REPORT.mkdir(parents=True,exist_ok=True)
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); body,_,_=session.load_session(l)
spec=next(x for x in body['comparisons'] if x['trial_id']==TID)
observed,eligible,_=inspect_comparison(spec,body,l.status()['state'],ROOT)
store=RunStore(spec['account_root']); rows=[]; checks={}
for role,row in sorted(spec['accounts'].items()):
 p=Path(spec['account_root'])/'accounts'/row['account_id']/'manifest.json'
 if not p.exists(): continue
 tables,manifest=store.load_account(row['account_id'],row['identity'],required=True)
 m=metrics(tables['daily_equity'].daily_return.to_numpy())
 s=observed['account_summary']['roles'][role]['periods']['full_cohort']
 check=row['identity'].get('implementation_check')
 if check: checks[role]=inspect_participation(tables,check,row['identity']['delay'])
 rows.append((role,m,s))
fmt=lambda x:f'{x*100:.3f}%'
lines=['# AER226-06 初次试验：已生成账户的部分经济复盘','',
'原收益前冻结的逆波股债候选对固定 511260 的组合价值问题，因静态控制误声明 new_trade 导致实施检查失败。此报告仅审阅初次试验已有的 7 个原生账户；旧 trial、声明、账户和失败状态保留。缺 matched 成本与延迟账户，且已有 matched 普通账户不具实施资格，故不能构成完整同 cohort 比较，也不能计入完成候选。','',
'609 日、5 万元空仓起账；普通 5bps/T+1、成本 20bps/T+1、延迟 5bps/T+2。年化收益、波动及回撤按原账户计算。','',
'|已有账户|年化收益|累计收益|年化波动|最大回撤|原生费用 CNY|平均现金|成交笔数|','|---|---:|---:|---:|---:|---:|---:|---:|']
for role,m,s in rows:
 lines.append(f"|{role}|{fmt(m['annual_return'])}|{fmt(m['total_return'])}|{fmt(m['annual_volatility'])}|{fmt(m['max_drawdown'])}|{s['native_flow_totals'].get('commission_cny',0):.2f}|{fmt(s['mean_cash_weight'])}|{s['filled_orders']}|")
lines+=['','旧声明实施检查：']
for role,check in sorted(checks.items()):
 parts='；'.join(f"{code} {v['mode']}，持有{v['holding_days']}日、新规则买入{v['new_signal_buys']}次，{v['passed']}" for code,v in check['required_instruments'].items())
 lines.append(f"- {role}：{check['status']}；{parts}。")
lines+=['','六项人读复盘：',
'1. 假设与历史判断：权益机会期逆波股债候选沿用冻结定义；原等权控制整手预检失败后，固定国债成为可执行强对照。初次试验的静态国债持有需要 holding 声明，而旧冻结错误地声明 new_trade。',
'2. 盈亏来源：候选普通与固定国债普通的原生年化收益差为 -1.007 个百分点；但固定国债账户的实施声明不合格，此差仅是异常试验诊断，不是正式经济结论。候选相对实际每日 Base 的普通、成本、延迟年化收益差分别为 +1.282、+5.401、+1.435 个百分点；这些只描述已存在账户。',
'3. 风险与阶段：本报告表中各账户是完整 609 日原生曲线；最大回撤和波动按同一起账口径。没有匹配控制的成本和延迟曲线，不能判断该组合在压力下是否优于固定国债。',
'4. 费用与暴露：表内费用来自原生 commission，现金和成交来自原生账本。新规则持有与买入按 signal_date 对齐；固定国债在 545 个目标持有日一直持有，但 0 次新规则买入，这正是旧声明失败原因，不能用持仓冒充新买。',
'5. 控制、参与和资格：候选三情景真实新买的检查结果见上；固定国债普通账户按旧 new_trade 检查失败，成本/延迟未生成。旧比较 complete=false，缺失两个控制路径且实施错误；无有效三情景 matched 结论，也不测试原等权机制增量。',
'6. 研究决策：旧 06 保留为受阻失败尝试，只做已发生账户的经济复盘。关联修复须另冻正确 holding 声明并重建受影响对照，但它不抹去旧失败，也不把同一候选重算作新候选。历史首发 PIT、精确开盘容量、独立未来确认仍未知。']
(REPORT/'review-initial-failure.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
analysis={
'hypothesis':lines[-6][3:], 'pnl_drivers':lines[-5][3:], 'risk_and_regimes':lines[-4][3:],
'cost_and_exposure':lines[-3][3:], 'controls_and_qualification':lines[-2][3:], 'decision':lines[-1][3:]}
write_json(REPORT/'analysis-initial-failure.json',analysis)
refs=[session.reference(ART/'candidates/AER226-06/evaluation/accounts.json'),session.reference(ART/'candidates/AER226-06/partial-observed.json'),session.reference(REPORT/'plan.md'),session.reference(ROOT/'tools/research'/RUN/'provider_v2.py')]
review_ref=session.economic_review(l,trial_id=TID,report_ref=session.reference(REPORT/'review-initial-failure.md'),analysis=analysis,evidence_refs=refs,output=REPORT/'economic-review-initial-failure.json')
session.record_delivery(l,item_id='AER226-06-initial-failure-review',trial_id=TID,classification='variant',status='blocked',result_ref=refs[0],economic_review_ref=review_ref)
l.reflect({'trial_id':TID,'observed':'Seven original accounts exist; fixed bond held 545 days but no new-rule buy, so old new_trade declaration failed. Two matched stress accounts absent.','explanation':'Frozen implementation claim invalid for static strong control; no complete or qualified matched comparison. Economic partial review preserves all original books.','next_action':'Use a separately frozen repair with holding declaration for static control and preserve old comparison as incomplete.','memory_application':'AER223-07 fixed bond benchmark and AER221-02 inverse-volatility family; initial failure is a participation-declaration error, not a return-based rejection.','failure_boundary':'Old trial stays blocked and cannot count as complete; repair cannot erase original comparison, PIT/capacity/future confirmation remain unknown.','learning_refs':[review_ref,session.reference(REPORT/'review-initial-failure.md')]})
progress=session.task_progress(l);write_json(ART/'progress.json',progress)
print(json.dumps({k:progress[k] for k in ('N','M','R','ready')},ensure_ascii=False))
