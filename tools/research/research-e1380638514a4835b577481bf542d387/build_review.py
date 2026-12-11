"""Reuse audited native book attribution and public economic-review binding."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];OLD='research-10e362904ef7407bb915ae3ddf508944';NEW='research-e1380638514a4835b577481bf542d387';out=ROOT/'tools/research'/NEW
s=(ROOT/'tools/research'/OLD/'review.py').read_text(encoding='utf-8').replace(OLD,NEW).replace('TREND57-','TREND58-')
a=s.index('CAUSES={');b=s.index('\n\n\ndef fmt',a)
s=s[:a]+'''CAUSES={
'volume_corr':'同趋势57正63日成交方向选池，逆波动得分除以所选资产非负相关矩阵行和，检验重复风险；直接父为旧成交方向。',
'volume_magnitude':'用63日成交额加权日收益幅度的符号取代成交额加权涨跌符号，检验符号饱和丢失的幅度信息；不代表实际资金流或因果价格冲击。',
'volatility_relief':'选最近21日波动低于此前不重叠63日波动的载体，无价格趋势或突破；检验压力缓和的完整持有表现。',
'session_absorption':'选隔夜与日内对数收益63日相关为负的载体；继承已知FSTA机制到ETF条件配置，账户完整持有，不是纯隔夜或日内交易。',
'range_location':'选63日成交额加权收盘区间位置为正的载体，零振幅置0；与昨收涨跌不同，不能解释为主动买卖资金。'}
'''+s[b:]
s=s.replace("reference_role='control:parent_corr' if model in ('redistribute','risk_parity') else 'control:no_trend'","reference_role='control:volume_parent' if model in ('volume_corr','volume_magnitude') else 'control:no_trend'")
s=s.replace("reference_label='直接相关冗余父策略' if reference_role=='control:parent_corr' else '去方向同目标gross控制'","reference_label='直接成交方向父策略' if reference_role=='control:volume_parent' else '去选择同目标gross控制'")
s=s.replace("if model in ('relative_reversal','volume_direction','recovery_intersection'):","if True:")
a=s.index("  else:\n   explanations['cost_and_exposure']",s.index("if True:"));b=s.index("  if 'control:parent_corr'",a);s=s[:a]+s[b:]
s=s.replace('已有改进的直接父策略为parent_corr','已有改进的直接父策略为volume_parent')
s=s.replace("相对领先三只反向控制","反向状态控制")
s=s.replace("[('equal_direction','不按金额加权的涨跌方向'),('relative_reversal','落后者单项'),('volume_direction','成交方向单项')]","[('unweighted','不按金额加权的对应信号'),('volume_parent','趋势57成交方向父项')]")
s=s.replace("reference(out/'plan.json')","reference(out/('plan-repair1.json' if model=='volume_corr' else 'plan.json'))")
s=s.replace("model=='redistribute'","model=='volume_corr'")
s=s.replace("'failure_boundary':review['boundary']","'failure_boundary':explanations['decision']+' '+review['boundary']")
(out/'review.py').write_text(s,encoding='utf-8')
(out/'inspect_result.py').write_text((ROOT/'tools/research'/OLD/'inspect_result.py').read_text(encoding='utf-8'),encoding='utf-8')
