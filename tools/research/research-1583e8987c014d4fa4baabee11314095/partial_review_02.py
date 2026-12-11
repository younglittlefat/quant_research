"""Economically review preserved native books from the original blocked duration attempt."""
from pathlib import Path
import json
import sys
import pandas as pd

ROOT = Path.cwd().resolve()
RUN = 'research-1583e8987c014d4fa4baabee11314095'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN / 'candidates/AER235-02'
CODE = ROOT / 'tools/research' / RUN
sys.path.insert(0, str(ROOT / 'tools'))
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.implementation import inspect_participation
from quant_research.core.evaluation import metrics

TID = 'AER235-DURATION_COST_HURDLE-DEVELOPMENT'
out = ART / 'candidates/AER235-02/evaluation'
store = RunStore(out / 'run')
base = read_json(out / 'accounts.json')
failed_id = '9f1f74eab1a24fb98017ee0dbd25d4e648dc269a2c7f2126499c3fd6748e3f44'
rows = []
check = None
for role, aid in [*( (k,v['account_id']) for k,v in sorted(base.items())), ('information:normal', failed_id)]:
    tables, manifest = store.load_account(aid, required=True)
    daily = tables['daily_equity']
    m = metrics(daily.daily_return.to_numpy(float))
    orders = tables['order_ledger']
    row = {'role':role,'account_id':aid,'metrics':m,'fees_cny':float(daily.commission_cny.sum()),
           'mean_cash_weight':float(daily.cash_weight.mean()),
           'filled_orders':int(orders.filled_shares.gt(0).sum()),
           'sessions':len(daily),'manifest_ref':session.reference(out/'run/accounts'/aid/'manifest.json')}
    if role == 'information:normal':
        check = inspect_participation(tables, manifest['identity']['implementation_check'],
                                      manifest['identity']['delay'])
        row['participation'] = check
    rows.append(row)
assert len(rows)==4 and all(x['sessions']==609 for x in rows)
receipt = pd.read_parquet(ART/'candidates/AER235-02/target-probe-receipt.parquet')
ready = receipt.loc[receipt.risk_ready]
assert int(ready.switch.sum())==1
write_json(REPORT/'partial-native-summary.json', {'rows':rows,'switch_dates':ready.loc[ready.switch,'formation_date'].astype(str).tolist(),
    'selected_days':{str(k):int(v) for k,v in ready.selected.value_counts().items()},
    'participation':check,'scope':'Four preserved accounts; no matched roles, so no valid candidate-control conclusion.'})
fmt=lambda x:f'{x*100:.3f}%'
lines=['# AER235-02 原冻结尝试：部分原生账户经济复盘','',
       '原冻结试验在实施校验中受阻，保留已经产生的四个609日原生账户。十年债 511260 在新规则段持有103日但没有新规则段买入；原计划错误要求 new_trade。候选五年债 511010 持有442日并有1次真实新买。必要AER232-02频繁切换父的普通/成本/延迟账户均未产生，故不能从本尝试得出完整相对父收益结论；此失败不计完成的比较。','',
       '|已有账户|年化收益|累计收益|波动|最大回撤|费用CNY|现金均重|成交笔数|',
       '|---|---:|---:|---:|---:|---:|---:|---:|']
for x in rows:
    m=x['metrics']
    lines.append(f"|{x['role']}|{fmt(m['annual_return'])}|{fmt(m['total_return'])}|{fmt(m['annual_volatility'])}|{fmt(m['max_drawdown'])}|{x['fees_cny']:.2f}|{fmt(x['mean_cash_weight'])}|{x['filled_orders']}|")
part=check['required_instruments']
lines+=['',f"目标路径在546个风险就绪日从十年债切往五年债仅1次（2022-03-09），十年103日、五年443日；没有五年债再切回十年债。实际实施检查：五年债新买{part['511010.SH']['new_signal_buys']}次、持有{part['511010.SH']['holding_days']}日；十年债新买{part['511260.SH']['new_signal_buys']}次、持有{part['511260.SH']['holding_days']}日。holding 修订只可证明持仓，不能补造十年债新买或双向轮动。",'',
        '假设与历史判断：原 AER232-02 的频繁久期切换在20bps成本情景恶化；本试验在63日回撤差之外加双边约40bps门槛，试图减小噪声交易。这个门槛是事前近似；原生账已计实际整手、最低佣金和滑点。',
        '盈亏来源：上表候选普通对同起点真实Base普通的净结果只是异常诊断；必要父缺失，不能把收益差当成迟滞增量。首次账户真实持有几乎单边五年债，不能代表可重复动态轮动。',
        '风险与阶段：所有已有账户覆盖同一609日，但候选只有普通路径，缺成本与T+2路径，风险压力结论无法形成。',
        '费用与暴露：四个账户的费用、现金和成交直接来自原生流水；新规则两债持有与买入分开计。单次切换未检验反向切换，也未排除只持五年债即可得到相近结果。',
        '控制、参与和资格：原冻结要求两债都发生 new_trade，与真实路径不符。原 trial blocked、四账户保留；无必要父账户，不满足完整九账户比较，也不能用收益盲一手正目标预检替代实际买入。',
        '研究决策：这是实施声明错误而非收益筛选结论。后续只允许显式关联修订，把十年债参与语义改为 holding，原候选与经济公式不变；修订发生在本账户暴露后，不称收益前冻结、独立候选或双向轮动验证。即使修订比较完成，只有一次目标切换仍严重限制迟滞机制解释；重开需要独立合法窗口观察多个双向实际成交并优于静态十年、静态五年和频繁父，且满足原功效、PIT、容量门。']
REPORT.mkdir(parents=True,exist_ok=True)
(REPORT/'review-initial-failure.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
analysis={'hypothesis':lines[-6], 'pnl_drivers':lines[-5], 'risk_and_regimes':lines[-4],
          'cost_and_exposure':lines[-3], 'controls_and_qualification':lines[-2], 'decision':lines[-1]}
write_json(REPORT/'analysis-initial-failure.json',analysis)
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('partial_economic_review'):
    refs=[session.reference(REPORT/'partial-native-summary.json'),session.reference(ART/'candidates/AER235-02/target-probe.json'),
          session.reference(REPORT/'plan.md'),session.reference(CODE/'provider.py'),
          *[row['manifest_ref'] for row in rows]]
    er=session.economic_review(l,trial_id=TID,report_ref=session.reference(REPORT/'review-initial-failure.md'),
       analysis=analysis,evidence_refs=refs,output=REPORT/'economic-review-initial-failure.json')
    session.record_delivery(l,item_id='AER235-02-initial-failure-review',trial_id=TID,classification='variant',
       status='blocked',result_ref=session.reference(REPORT/'partial-native-summary.json'),economic_review_ref=er)
    l.reflect({'trial_id':TID,'observed':analysis['controls_and_qualification'],
       'explanation':analysis['decision'],'next_action':'Run explicit same-candidate participation-declaration repair; preserve old trial and four accounts.',
       'memory_application':'AER232-02 old loss-defense variant, original frozen code replay parent target audit; initial claim failed with one-direction path.',
       'failure_boundary':'Four accounts only; no matched parent and no stress candidate, no complete outcome; repaired holding cannot certify a two-way switch.',
       'learning_refs':[er,session.reference(REPORT/'review-initial-failure.md'),session.reference(REPORT/'partial-native-summary.json')]})
    progress=session.task_progress(l);write_json(ART/'progress.json',progress)
print(json.dumps({'rows':len(rows),'switches':int(ready.switch.sum()),'N':progress['N'],'M':progress['M'],'R':progress['R']},ensure_ascii=False))
