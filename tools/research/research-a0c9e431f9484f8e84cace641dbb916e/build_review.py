"""Adapt established economic-review delivery to the five frozen Round60 mechanisms."""
from pathlib import Path
root = Path(__file__).resolve().parents[3]
old = root / 'tools/research/research-b053e93cc52a436382eaa3b7f227258c/review_v2.py'
new = Path(__file__).with_name('review.py')
s = old.read_text(encoding='utf-8').replace('research-b053e93cc52a436382eaa3b7f227258c', 'research-a0c9e431f9484f8e84cace641dbb916e')
a = s.index('CAUSES={')
b = s.index('\n\n\ndef fmt', a)
s = s[:a] + """CAUSES={
'relief_downside':'保留59波动缓和+正向确认的入选集合，改用负收益平方均值的倒数定权；比较精确59父策略并核现金差与左尾风险。',
'strength_diversity':'保留59相对强势入选集合，用同行正相关冗余降权；比较精确59父项收益、波动与回撤。',
'breadth_gate':'七载体近63日正收益数至少四个才投资全池；测试组合级风险开关，不是单资产趋势排名。',
'low_correlation':'选择与其他六ETF近63日绝对相关均值低于七资产中位数的资产；测试无收益方向的分散。',
'path_efficiency':'选择近63日净收益和/绝对收益和高于当日中位数的资产；检验平滑净方向，不是滞后自相关。'}
""" + s[b:]
s = s.replace("model in ('relief_direction','range_consensus')", "model in ('relief_downside','strength_diversity')")
s = s.replace("第58轮直接父策略", "第59轮直接父策略")
s = s.replace("第58轮对应原策略", "第59轮对应原策略")
s = s.replace("if t['trial_id'].startswith('TREND59-')", "if t['trial_id'].startswith('TREND60-')")
s = s.replace("model=='relief_direction'", "model=='relief_downside'")
s = s.replace("('simple','第58轮原区间位置'),('direct_parent','第58轮直接父项'),('relative_reversal','第57轮相对反转')", "('simple','无广度开关全池'),('direct_parent','第59轮精确父项'),('reverse','反向选择')")
s = s.replace("no new OOS/cohort", "no new OOS/cohort")
s = s.replace("全部候选", "全部候选")
new.write_text(s, encoding='utf-8')
print(new)