"""Preserve zero-account AER243-06 pre-screen failure without central registration."""
from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve(); RUN='research-d3d9395c5cd140eb8cfba68941b49a0e'
ART=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
F=ART/'candidates/AER243-06'; D=REPORT/'candidates/AER243-06'
lot=read_json(F/'lot-check-information.json')
assert not lot['passed']
assert [x['instrument'] for x in lot['required_instruments'] if not x['passed']]==['511010.SH','511260.SH']
assert not (F/'registered-plan.json').exists() and not (F/'evaluation').exists()
row={'item_id':'AER243-06','stage':'return_blind_target_and_lot_probe','status':'prescreen_infeasible',
     'registered':False,'native_accounts':0,'count_as_complete_candidate':False,
     'frozen_ref':session.reference(ART/'frozen-design-06.json'),
     'lot_ref':session.reference(F/'lot-check-information.json'),
     'prepare_ref':session.reference(F/'prepare-check-information.json'),
     'failure':'At CNY50,000 and original Base covariance cap, first positive five- and ten-year bond target allocations cannot buy one 100-share lot.',
     'limitation':'No candidate returns or native account PnL was computed; there is no economic-performance comparison.'}
write_json(F/'prescreen-failure.json',row)
rows=lot['required_instruments']
lines=['# AER243-06：收益前整手预筛失败','',
       '该冻结定义要求原始50%沪深300、50%所选国债，并按真实Base的44列协方差预测风险只向下封顶。原始比例不等于封顶后的实际目标。',
       '', '|首次正目标|目标权重|5万元目标金额|含估计费一手成本|结果|', '|---|---:|---:|---:|---|']
for x in rows:
    a=(x.get('capital_screen') or x.get('context',{}).get('failed',[{}])[0]).get('allocations')
    v=a[0] if a else x['context']['failed'][0]
    lines.append(f"|{x['instrument']} {x['first_positive_formation'][:10]}|{v['target_weight']*100:.3f}%|{v['allocation']:.2f}|{v['minimum_lot_cost']:.2f}|{'可一手' if x['passed'] else '不足一手'}|")
lines+=['','五年债和十年债都低于一手门槛，故此处停止：中央未注册trial，未运行原生账户，未使用该项计算收益或计入完整候选N。冻结设计、来源、历史、目标准备检查与整手失败JSON均保留；第07项另行收益前冻结为低权益预算参数变体，不把第06项改写为成功。']
(D/'prescreen-review.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(row['status'])