"""Adapt completed five-candidate archive and closeout workflow to Round60."""
from pathlib import Path
root = Path(__file__).resolve().parents[3]
source = root / 'tools/research/research-b053e93cc52a436382eaa3b7f227258c/finish.py'
target = Path(__file__).with_name('finish.py')
s = source.read_text(encoding='utf-8')
s = s.replace('research-b053e93cc52a436382eaa3b7f227258c', 'research-a0c9e431f9484f8e84cace641dbb916e')
s = s.replace("task['round_number']==59", "task['round_number']==60")
s = s.replace("'round_number':59", "'round_number':60")
s = s.replace("'candidates/relief_direction/review-order.json'", "'candidates/relief_downside/review-order.json'")
s = s.replace("trial_name('relief_direction')", "trial_name('relief_downside')")
s = s.replace("'economic-review-v2.json' if model in ('relief_direction','range_consensus') else 'economic-review.json'", "'economic-review.json'")
s = s.replace("'v1_reviews_preserved':2,'v2_corrections':2,'representative_new_accounts':0", "'representative_new_accounts':1")
a = s.index("    text=f'# 趋势研究59")
b = s.index("    ledger.decide(", a)
block = r'''    text=f'# 趋势研究60：五项完整同cohort比较与经济复盘\n\n中央任务 {RUN}，轮号60；N/M/R=5/5/5，正式替代0，生产策略不变。'
    text+='[收益前冻结方案](plan.md)包含两项第59轮改进、两项独立探索及一项灵活机制。每个角色10万元空仓独立起账，'
    text+='2020-08-13至2026-09-08共1473会话；普通T+1、双滑点、T+2均为原生账户。历史窗口已经暴露，不能作为未来确认。\n\n'
    text+='| 候选 | 类型 | 年化收益 | 年化波动 | 最大回撤幅度 | 对真实Base年化差 | 对强parent_corr年化差 | 科学资格 |\n'
    text+='|---|---|---:|---:|---:|---:|---:|---|\n'
    for item in summaries:
        c=item['candidate']; strong=item['comparisons']['control:parent_corr']['normal']
        text+=f"| [{item['name']}](candidates/{item['model']}/review.md) | {item['slot']} | {fmt(c['annual_return'])}% | {fmt(c['annual_volatility'])}% | {fmt(abs(c['max_drawdown']))}% | {fmt(c['base_annual_return_gap'])}pp | {fmt(strong['annual_return_gap'])}pp | 未通过 |\n"
    base=summaries[0]['base'];strong=summaries[0]['parent_corr']
    text+=f"\n同cohort真实部署Base为{fmt(base['annual_return'])}%年化收益、{fmt(base['annual_volatility'])}%年化波动、{fmt(abs(base['max_drawdown']))}%最大回撤幅度。"
    text+=f"强历史parent_corr为{fmt(strong['annual_return'])}%/{fmt(strong['annual_volatility'])}%/{fmt(abs(strong['max_drawdown']))}%；它不是部署Base。\n"
    for item in summaries:
        text+=f"\n## {item['name']}\n\n{item['decision']}\n\n原评价失败项："+', '.join(item['failed_checks'])+'。\n'
    text+='\n## 机制、账本和资格边界\n\n'
    text+='第一项下行风险定权公式为1/√(最近63日负收益平方均值)，保留第59轮波动缓和+正向确认入选；不是单纯的负收益平方均值倒数。'
    text+='收益前预检相对精确父项2359个资产/目标日差，账户复盘同名坐标2356个；预检覆盖含最后一个尚无次日成交的目标日，账户冻结目标交集少该日3格。'
    text+='两者均非成交笔数、有效干预块或独立功效事件。该项实际仓位28.091%、严格现金71.907%，第59父项实际仓位28.142%、现金约71.857%；'
    text+='净收益对父项仅+0.118pp且波动升0.041pp，未解决收益风险同改善问题。第二项相关冗余定权相对精确59父项收益、波动和回撤均未改善。\n\n'
    text+='第三项广度规则在全池/全空之间切换，所以同目标gross去选择与候选代数等价；真正去机制控制是收益前冻结的无开关全池。'
    text+='第四项低相关选择与parent7同为七ETF池，相对parent7可讨论实际入选、仓位、现金、费用和配置差；七池与真实20资产Base的池差单独披露。'
    text+='第五项路径效率以近63日收益和/绝对收益和作有方向的路径质量，不等于一阶自相关或偏度。逐候选真实成交、严格现金、应收、佣金、嵌价滑点、资产贡献与坏阶段见review和原账。\n\n'
    text+='全部结果为已暴露修订版历史。原生cash_after/NAV定义严格现金，receivables单列；新规则期是同账户切片，不重起账。'
    text+='源形成点数、目标差、实际成交、相对Base有效干预块、独立事件和功效分开。首发PIT、开盘容量、未来126交易日、20日影子及切换评审门均未闭合；'
    text+='旧历史数值优于Base不赋予认证或生产替代资格。全部trial账户已从NAS异目录逐SHA及原生load_account回读，结案与最终时钟回执见receipts。\n'
    (report/'README.md').write_text(text,encoding='utf-8')
'''
s = s[:a] + block + s[b:]
s = s.replace("Round59 five complete substantive candidates and all economic reviews", "Round60 five complete substantive candidates and all economic reviews")
s = s.replace("Preserve Round59 originals. Any future task must obtain independent PIT/capacity/future/shadow evidence before promotion; first read these reviews and cumulative exposure.", "Preserve Round60 originals. Any future task must independently address PIT/capacity/power/future/shadow before promotion; read all five reviews and cumulative exposure.")
s = s.replace("Round59 five distinct complete same-cohort historical trend comparisons and all five economic reviews; original v1 and corrected v2 summaries preserved, no qualified replacement or production change.", "Round60 five distinct complete same-cohort historical trend comparisons and all five economic reviews, no qualified replacement or production change.")
s = s.replace("('history','candidates','representative','representative-v2','representative-v3')", "('history','candidates','representative')")
target.write_text(s, encoding='utf-8')
print(target)