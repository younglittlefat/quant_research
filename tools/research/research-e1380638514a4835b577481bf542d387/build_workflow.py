"""Reuse the established public trial lifecycle; no alternate ledger."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
OLD='research-10e362904ef7407bb915ae3ddf508944';NEW='research-e1380638514a4835b577481bf542d387'
out=ROOT/'tools/research'/NEW
s=(ROOT/'tools/research'/OLD/'workflow.py').read_text(encoding='utf-8').replace(OLD,NEW).replace('TREND57','TREND58').replace('trend57','trend58').replace('round57','round58').replace("==57","==58").replace("':57","':58").replace("trend:57:","trend:58:")
start=s.index('MODELS={');end=s.index('\ndef trial_name',start)
s=s[:start]+'''MODELS={
 'volume_corr':('成交方向去重风险配置','Keep round57 positive63 signed-turnover selection, replace inverse-vol scores with inverse-vol divided by positive correlation row sum. Compare the exact round57 volume parent, not just positive252 parent.'),
 'volume_magnitude':('成交幅度信息配置','Select positive63 sum(return*amount)/sum(amount), preserving return magnitude instead of saturating sign. Test price-impact amplitude proxy against signed-turnover parent and unweighted returns; not actual capital flow.'),
 'volatility_relief':('波动缓和后的配置','Select recent21 return volatility below prior nonoverlapping63 volatility. No trend, direction, breakout or volume requirement; pressure relief hypothesis versus neutral and reverse expansion.'),
 'session_absorption':('交易时段分歧承接','Select negative63 correlation between adjusted overnight log return and intraday log return. Full holdings, not intraday trading. Known FSTA mechanism transfer, distinct from round56 positive overnight mean.'),
 'range_location':('区间收盘位置配置','Select positive63 turnover-weighted (2close-high-low)/(high-low), zero range maps to zero; compare unweighted close location and previous signed-turnover selection.')}
SLOTS={'volume_corr':'existing_improvement','volume_magnitude':'existing_improvement','volatility_relief':'independent_exploration','session_absorption':'independent_exploration','range_location':'flexible'}
HISTORY='Central previous_completed_task indexed and original round57 reviews/results restored by SHA; read R5/R8/R56/57 and technical-family/I22 originals. Do not repeat failed redistribute/ERC/laggards/intersection; retain volume only as exposure-confounded clue. Earlier exact overnight draft excluded before registration. FSTA08-05 gap/intraday correlation is known mechanism transfer; I22 event weights differ. Volatility relief has no price breakout. All variants; compression summary and two old mechanism cards missing, no novelty proof. Strong parent_corr and exact volume parent plus removal controls predeclared. Optional macro7 carriers, required_instruments=[] because no individual or class is required by these conditional signals; first new signal2020-08-13.'
'''+s[end:]
s=s.replace("round_scope='One round, default2 existing improvements plus2 independent explorations plus1 flexible interaction. Frozen plan.md states economic mechanisms and known historical overlap; at least5 distinct full same-cohort comparisons, all backtested reviewed, no replacement allowed as complete conclusion.100000CNY full1473-session exposed historical cohort with actual Base,strong parent_corr,parent7 and minimal mechanism controls. No repeated window/threshold grid.'","round_scope='One round58:2 volume-family improvements,2 independent risk-state/session-relation explorations,1 close-location flexible exploration. Exact formulas/history boundaries/strong controls in plan.md frozen before targets and returns.100000CNY full1473-session exposed cohort. At least5 distinct full comparisons,all backtested reviewed; historical mechanism evidence only,not fresh OOS. No neighboring parameter grids. Finish after complete frozen questions even without replacement.'")
a=s.index(" history_application='");b=s.index('\n\n',a);s=s[:a]+' history_application=HISTORY'+s[b:]
a=s.index(" if model=='relative_reversal':");b=s.index(" falsifier=",a)
s=s[:a]+''' if model in ('volume_corr','volume_magnitude','range_location'):
  controls['volume_parent']=deepcopy(state['trials']['TREND57-VOLUME-DIRECTION']['candidate'])
 if model in ('volatility_relief','session_absorption'):
  controls['reverse']=deepcopy(provider);controls['reverse']['config']['arm']='reverse'
 if model in ('volume_magnitude','range_location'):
  controls['unweighted']=deepcopy(provider);controls['unweighted']['config']['arm']='unweighted'
'''+s[b:]
s=s.replace("{'redistribute':'risk','risk_parity':'covariance','relative_reversal':'reversal','volume_direction':'volume','recovery_intersection':'reversal'}[model]","{'volume_corr':'volume','volume_magnitude':'volume','volatility_relief':'compression','session_absorption':'overnight','range_location':'close location'}[model]")
(out/'workflow.py').write_text(s,encoding='utf-8')
s=(ROOT/'tools/research'/OLD/'target_check_v2.py').read_text(encoding='utf-8').replace('== 57','== 58').replace("':57","':58")
(out/'target_check.py').write_text(s,encoding='utf-8')
