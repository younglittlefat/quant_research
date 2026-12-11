from pathlib import Path
root=Path('D:/git/quant-research-worktrees/round11-trend59/tools/research')
old=root/'research-e1380638514a4835b577481bf542d387/review.py'
new=root/'research-b053e93cc52a436382eaa3b7f227258c/review.py'
s=old.read_text(encoding='utf-8').replace('research-e1380638514a4835b577481bf542d387','research-b053e93cc52a436382eaa3b7f227258c')
a=s.index('CAUSES={');b=s.index('\n\n\n',a)
s=s[:a]+'''CAUSES={
'relief_direction':'继承58轮非重叠波动缓和，另要求近63日复权总收益正；直接对照原波动缓和，不把降仓自动视作预测改善。',
'range_consensus':'继承58轮金额加权区间收盘位置正，另要求近63日位置中位数正；检验多数交易日是否支撑高金额日信号。',
'return_skew':'选择63日复权收益样本偏度正的ETF，考察右尾持有机会；极端日与仓位差是未排除解释。',
'relative_strength':'选择近63日总收益高于七ETF同日中位数者，不要求绝对收益为正；比较57轮选底三相对落后者。',
'serial_persistence':'选择近63日复权日收益与前一日收益相关为正者；持有账户检验序列连续性，不进行隔夜单独交易。'}''' + s[b:]
s=s.replace("reference_role='control:volume_parent' if model in ('volume_corr','volume_magnitude') else 'control:no_trend'", "reference_role='control:direct_parent' if model in ('relief_direction','range_consensus') else 'control:no_trend'")
s=s.replace("reference_label='直接成交方向父策略' if reference_role=='control:volume_parent' else '去选择同目标gross控制'", "reference_label='第58轮直接父策略' if reference_role=='control:direct_parent' else '去选择同目标gross控制'")
s=s.replace("('plan-repair1.json' if model=='volume_corr' else 'plan.json')", "'plan.json'")
s=s.replace("已有改进的直接父策略为volume_parent", "已有改进的直接父策略为第58轮对应原策略")
s=s.replace("('unweighted','不按金额加权的对应信号'),('volume_parent','趋势57成交方向父项')", "('simple','第58轮原区间位置'),('direct_parent','第58轮直接父项'),('relative_reversal','第57轮相对反转')")
s=s.replace("t['trial_id'].startswith('TREND58-')", "t['trial_id'].startswith('TREND59-')")
s=s.replace("'first_candidate_gate_applied':model=='volume_corr'", "'first_candidate_gate_applied':model=='relief_direction'")
new.write_text(s,encoding='utf-8')
