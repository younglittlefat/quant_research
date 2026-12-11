"""Build the Round60 workflow from the validated Round59 integration pattern."""
from pathlib import Path
root = Path(__file__).resolve().parents[3]
old = root / 'tools/research/research-b053e93cc52a436382eaa3b7f227258c/workflow.py'
new = Path(__file__).with_name('workflow.py')
s = old.read_text(encoding='utf-8')
s = s.replace('research-b053e93cc52a436382eaa3b7f227258c', 'research-a0c9e431f9484f8e84cace641dbb916e')
a = s.index('MODELS=')
b = s.index('\ndef trial_name', a)
s = s[:a] + """MODELS={
 'relief_downside':('下行风险定权的波动缓和','Keep R59 relief plus positive63-return selection; allocate by inverse downside semivolatility rather than inverse total volatility to test capital-use and left-tail improvement.'),
 'strength_diversity':('相关冗余降权的相对强势','Keep R59 above-median63 relative-strength selection; downweight positive peer-return correlation rather than equal inverse-vol scaling to test concentrated co-movement risk.'),
 'breadth_gate':('组合广度风险开关','Use positive63-return breadth across all seven carriers; invest all only when at least four are positive, otherwise hold cash. This is a portfolio regime gate.'),
 'low_correlation':('低相关资产选择','Select assets below the same-date median of 63-session mean absolute correlation to the other six carriers; test diversification selection without return direction.'),
 'path_efficiency':('价格路径效率','Select above-median 63-session signed sum of adjusted returns divided by sum absolute adjusted returns; test net direction relative to noise, not lag1 serial correlation.')}
SLOTS={'relief_downside':'existing_improvement','strength_diversity':'existing_improvement',
       'breadth_gate':'independent_exploration','low_correlation':'independent_exploration',
       'path_efficiency':'flexible'}
HISTORY='Central R59 originals restored by SHA: relief_direction improved direct-parent return by0.743pp but strict cash71.857% vs61.963%; relative_strength beat strong parent by0.399pp while increasing volatility/drawdown. Other three R59 fixed implementations failed necessary strong controls. Exact searches for volatility,breadth,downside,participation,correlation,volume and local reports retained; legacy coverage incomplete, novelty not certified. Two substantive allocation improvements, two independent risk/regime selections, one signed-path exploration; all seven carriers optional.'
""" + s[b:]
s = s.replace("return 'TREND59-'+model.upper().replace('_','-')", "return 'TREND60-'+model.upper().replace('_','-')")
s = s.replace("round_scope='Round59 five fixed distinct candidates, two R58 improvements, two independent and one flexible. See plan.md. All100000CNY same1473-session cohort, five complete comparisons and all reviews, no production switch or new OOS.'", "round_scope='Round60: two R59 substantive improvements, two independent risk/regime mechanisms, one flexible path mechanism. Frozen plan.md,100000CNY full1473-session cohort, >=5 complete comparisons, all backtested reviewed, no production or new OOS.'")
s = s.replace("task['round_number']==59", "task['round_number']==60")
s = s.replace("'round_number':59", "'round_number':60")
s = s.replace("direction='trend59-'", "direction='trend60-'")
a = s.index(" if model in ('return_skew','relative_strength','serial_persistence'):")
b = s.index("\n\n bridge=", a)
s = s[:a] + s[b:]
a = s.index(" if model in ('relief_direction','range_consensus'):")
b = s.index(' falsifier=', a)
s = s[:a] + """ if model in ('relief_downside','strength_diversity'):
  parent_id={'relief_downside':'TREND59-RELIEF-DIRECTION',
             'strength_diversity':'TREND59-RELATIVE-STRENGTH'}[model]
  controls['direct_parent']=deepcopy(state['trials'][parent_id]['candidate'])
 if model=='breadth_gate':
  controls['simple']=deepcopy(provider);controls['simple']['config']['arm']='simple'
 if model in ('low_correlation','path_efficiency'):
  controls['reverse']=deepcopy(provider);controls['reverse']['config']['arm']='reverse'
""" + s[b:]
s = s.replace("volume_parent is direct parent for the two existing improvements", "direct_parent is exact R59 parent for two improvements")
s = s.replace("direct_parent is exact R58 parent for two improvements", "direct_parent is exact R59 parent for two improvements")
s = s.replace("'memory_query':{'relief_direction':'volatility','range_consensus':'range','return_skew':'skew','relative_strength':'relative','serial_persistence':'serial'}[model]", "'memory_query':{'relief_downside':'downside','strength_diversity':'correlation','breadth_gate':'breadth','low_correlation':'correlation','path_efficiency':'path'}[model]")
s = s.replace("'formula_key':'trend:59:'", "'formula_key':'trend:60:'")
s = s.replace("owner='fresh-trend59'", "owner='fresh-trend60'")
s = s.replace("models, two improvements", "models, two improvements")
s = s.replace("'trend-crossasset-absolute-risk' if SLOTS[model]!='independent_exploration' else 'known-price-information-family-distinct-from252-gate'", "'trend-crossasset-absolute-risk' if SLOTS[model]!='independent_exploration' else 'macro-risk-regime-independent'")
new.write_text(s, encoding='utf-8')
print(new)