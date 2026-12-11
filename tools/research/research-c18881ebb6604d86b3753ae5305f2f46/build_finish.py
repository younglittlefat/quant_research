from pathlib import Path
root=Path(__file__).resolve().parents[3];run='research-c18881ebb6604d86b3753ae5305f2f46';old='research-a0c9e431f9484f8e84cace641dbb916e'
s=(root/'tools/research'/old/'finish.py').read_text(encoding='utf8').replace(old,run).replace('from workflow import','from workflow_v2 import').replace('round60','round61').replace('Round60','Round61').replace("==60","==61").replace("'round_number':60","'round_number':61").replace('趋势研究60','趋势研究61').replace('轮号60','轮号61').replace('第59轮','第60轮').replace('relief_downside','coloss_budget')
s=s.replace("decisions=read_json(report/'economic-conclusions.json')","decisions={model:(report/'candidates'/model/'decision.txt').read_text(encoding='utf8').strip() for model in MODELS}\n    write_json(report/'economic-conclusions.json',decisions)")
a=s.index("    text+='第一项下行风险定权公式");b=s.index("    text+='全部结果为已暴露",a)
s=s[:a]+"""    text+='共同下跌预算保留60轮低相关选择，改变联合负收益日频率风险权重；路径稳健性从63日路径中删除一个最大正收益日后重新排名。第三项价格变化/金额缓和另有去金额绝对变化控制；第四项隔夜平方移动占比不等于总方差贡献，第五项全日A/V是成交均价代理，不是逐笔VWAP或主动资金流。\\n\\n'
    text+='全部7ETF候选与parent7、parent_corr同池，只有相对真实部署Base存在7对20池差；同池父差要从入选、实际仓位、现金、成本与贡献解释。目标变化不等于成交干预，指标相关也不证明因果。\\n\\n'
    text+='首项目標预检发现receipt DataFrame标量update错误，原TREND61-COLOSS-BUDGET正式infrastructure_failure后零账户abandoned；原字节和失败保留，修复链REPAIR1只改输出元数据，五个有效候选不加重试数。与58轮同类历史错误重复，不声称零错误或长期效率提升。只读检索的路径/语法报错同样保留说明。见[错误说明](implementation-error.md)。\\n\\n'
"""+s[b:]
s=s.replace("'representative_new_accounts':1,","'representative_new_accounts':1,\n        'zero_account_infrastructure_failure':'TREND61-COLOSS-BUDGET',")
s=s.replace("'formal_replacements':0,","'formal_replacements':0,\n        'tests_ref':reference(report/'receipts/tests.json'),")
p=root/'tools/research'/run/'finish.py';assert not p.exists();p.write_text(s,encoding='utf8')
print(p)
