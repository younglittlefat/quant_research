from pathlib import Path
from quant_research.adapters.storage import read_json,write_json
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';C=R/'tools/research'/run;A=R/'artifacts/research-sessions'/run
# Preserve the earlier interpretive helper bytes; change only prose generation after accounts, never targets.
original=(C/'analyze-v2.py').read_text(encoding='utf-8');(C/'analyze-v2-before-decision-tightening.py').write_text(original,encoding='utf-8')
s=original.replace('active-designs-v2.json','active-designs-v3.json')
s=s.replace("kind_detail = d['history']","kind_detail = d['name']+'，事前经济问题见冻结plan.md。'")
s=s.replace("d['hypothesis'] + ' 事前公式：' + d['formula'] + ' 来源与历史约束：' +\n                   d['history']", "d['hypothesis'] + ' 精确公式与历史原件引用见冻结plan.md；保持该原定义与时点，不由收益修订。'")
# Replace long recycled decision with concrete observed differences and the historical consequence.
a=s.index("analysis['decision'] += ' '+new_judgment");b=s.index('extra_roles=',a)
s=s[:a]+'''analysis['decision']=(f"{d['name']}相对必要控制普通/成本/T+2年化差{control_text}，相对真实Base{base_text}。{verdict}。"+new_judgment+f" 新规则段候选主要载体净贡献{tops(pnl_i,3)}；对照贡献差{tops(delta,3)}，不能把组合差一概归为单一信号。")
if d['kind']=='sector_diagonal_shrinkage':
 analysis['decision']+=' 当前三情景对父结果'+control_text+'，对Base'+base_text+'；如仅父更差则保留父原失败，原等权机会成本逐情景另列，不把收缩胜父当部署价值。'
if d['kind']=='metals_relative_pricing':
 analysis['decision']+=' 当前结果不反转旧商品权益趋势失败，只限定这个双实持/样本外误差配置；没有因果或领先证据。'
if d['kind']=='style_estimated_continuation':
 analysis['decision']+=' 当前控制含同20日raw动量与额外固定各半，三情景须同时看；估计beta变化和市场暴露/cap/现金仍是残余解释。'
''' +s[b:]
# Add sector estimator internals without conflating final44 covariance cap.
s=s.replace("extra_roles=[r", "if d['kind']=='sector_diagonal_shrinkage':\n import pandas as pd,ast,numpy as np\n ri=pd.read_parquet(folder/'target-receipt-information.parquet');rm=pd.read_parquet(folder/'target-receipt-matched.parquet');ok=ri.risk_ready&rm.risk_ready\n wi=np.array([list(ast.literal_eval(x).values()) for x in ri.loc[ok,'sector_weights']]);wm=np.array([list(ast.literal_eval(x).values()) for x in rm.loc[ok,'sector_weights']])\n internal={'common_ready_days':int(ok.sum()),'internal_weight_L1_mean':float(np.abs(wi-wm).sum(axis=1).mean()),'internal_weight_L1_max':float(np.abs(wi-wm).sum(axis=1).max()),'candidate_internal_daily_L1_mean':float(np.abs(np.diff(wi,axis=0)).sum(axis=1).mean()),'parent_internal_daily_L1_mean':float(np.abs(np.diff(wm,axis=0)).sum(axis=1).mean()),'candidate_final44_risk_scale_mean':float(ri.loc[ok,'risk_scale'].mean()),'parent_final44_risk_scale_mean':float(rm.loc[ok,'risk_scale'].mean())};write_json(report/'sector-estimation-summary.json',internal)\n analysis['cost_and_exposure']+=' 六行业估计内部与最终公共cap分别核：'+str(internal)+'；内部日L1是估计权重变动，不是成交换手。'\nextra_roles=[r")
(C/'analyze-v3.py').write_text(s,encoding='utf-8')
# For pending02 analysis, the same improved text generator uses v2 table (04 is not needed here).
(C/'analyze-v2.py').write_text(s.replace('active-designs-v3.json','active-designs-v2.json'),encoding='utf-8')
for name in ('runner','review','mechanism_audit'):
 s=(C/(name+'-v2.py')).read_text(encoding='utf-8').replace('active-designs-v2.json','active-designs-v3.json');(C/(name+'-v3.py')).write_text(s,encoding='utf-8')
# Freeze interpretive helper/execution source refs for remaining unregistered candidates, not existing01/02 plans.
from quant_research.continuity import session
for d in read_json(A/'active-designs-v3.json')['definitions'][2:]:
 folder=A/'candidates'/d['item_id'];p=read_json(folder/'plan-input-v2.json');p['data_refs'] += [session.reference(C/'runner-v3.py'),session.reference(C/'analyze-v3.py'),session.reference(C/'review-v3.py'),session.reference(C/'mechanism_audit-v3.py'),session.reference(R/'reports'/run/'source-count-addendum.md')];write_json(folder/'plan-input-v3.json',p)
# Runner v3 picks append-only input-v3 for the remaining candidates; same frozen provider-final-v2.
p=C/'runner-v3.py';s=p.read_text(encoding='utf-8').replace("plan=read_json(folder/'plan-input-v2.json')","plan=read_json(folder/('plan-input-v3.json' if (folder/'plan-input-v3.json').exists() else 'plan-input-v2.json'))");p.write_text(s,encoding='utf-8')
# Actual runner3 SHA is appended after its final bytes, before any relevant registration.
for d in read_json(A/'active-designs-v3.json')['definitions'][2:]:
 f=A/'candidates'/d['item_id']/'plan-input-v3.json';p=read_json(f);p['data_refs']=[r for r in p['data_refs'] if r['path']!=str(C/'runner-v3.py')]+[session.reference(C/'runner-v3.py')];write_json(f,p)
print('Concrete decisions/extra roles/estimator summary prepared')