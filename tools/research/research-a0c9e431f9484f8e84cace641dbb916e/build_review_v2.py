from pathlib import Path
source = Path(__file__).with_name('review.py')
target = Path(__file__).with_name('review_v2.py')
s = source.read_text(encoding='utf-8')
old = "reference_role='control:direct_parent' if model in ('relief_downside','strength_diversity') else 'control:no_trend'"
new = "reference_role=('control:direct_parent' if model in ('relief_downside','strength_diversity') else 'control:simple' if model=='breadth_gate' else 'control:no_trend')"
assert old in s
s = s.replace(old, new)
old = "reference_label='第59轮直接父策略' if reference_role=='control:direct_parent' else '去选择同目标gross控制'"
new = "reference_label=('第59轮直接父策略' if reference_role=='control:direct_parent' else '无广度开关全池控制' if reference_role=='control:simple' else '去选择同目标gross控制')"
assert old in s
s = s.replace(old, new)
old = "独立探索没有直接父策略，以去方向控制解释机制。"
new = "独立探索没有直接父策略；广度开关用无开关全池解释，其同目标gross去选择按定义退化为候选；其余用去方向控制解释。"
assert old in s
s = s.replace(old, new)
old = "  if True:\n   explanations['cost_and_exposure']+="
new = "  if model!='breadth_gate':\n   explanations['cost_and_exposure']+="
assert old in s
s = s.replace(old, new)
old = "  if 'control:parent_corr' in controls:"
new = """  if model=='breadth_gate':
   explanations['controls_and_qualification']+=' 同目标gross去选择与候选数学等价，差异为零；真正去开关控制是无广度开关全池，不能把零差说成机制失败。'
  if 'control:parent_corr' in controls:"""
assert old in s
s = s.replace(old, new)
target.write_text(s, encoding='utf-8')
print(target)