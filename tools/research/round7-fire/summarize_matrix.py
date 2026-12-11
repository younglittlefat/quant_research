"""Summarize completed frozen Top10 matrix, preserving cohort-specific comparisons."""
from pathlib import Path
from quant_research.adapters.storage import read_json,write_json
from review_results import ROOT,OUT,REPORT,R6,NAMES,pct


def main():
    rows=read_json(OUT/'top10-matrix/results.json');assert len(rows)==1560 and all(r['status']=='completed' for r in rows)
    reviews=read_json(REPORT/'receipts/matrix-review-summary.json');assert reviews['completed']==reviews['reviewed']==1560
    base={(r['cohort']['cohort_id'],r['scenario']):r for r in read_json(R6/'base-matrix/results.json')}
    treasury={(r['cohort']['cohort_id'],r['scenario']):r for r in read_json(R6/'treasury-matrix/results.json')}
    rank=read_json(OUT/'top10-matrix/ranking.json')['ranked'][:10]
    summary=[]
    for s in rank:
        sid=s['strategy_id'];items=[r for r in rows if r['strategy_id']==sid];normal=[r for r in items if r['scenario']=='normal']
        selected=[]
        for cid in ('2019-01-02__2025-12-31','extended_full_to_T','2026_ytd'):
            r=next(x for x in normal if x['cohort_id']==cid);b=base[(cid,'normal')];t=treasury[(cid,'normal')]
            selected.append({'cohort_id':cid,'cohort':b['cohort'],'metrics':r['metrics'],
                'base_metrics':b['metrics'],'treasury_metrics':t['metrics'],
                'base_annual_return_gap':r['metrics']['annual_return']-b['metrics']['annual_return'],
                'treasury_annual_return_gap':r['metrics']['annual_return']-t['metrics']['annual_return']})
        summary.append({'strategy_id':sid,'name':NAMES[sid],'screen_rank':s['rank'],'planned':156,'completed':156,'reviewed':156,
            'same_cohort_normal_return_wins':sum(r['metrics']['annual_return']>base[(r['cohort_id'],'normal')]['metrics']['annual_return'] for r in normal),
            'same_cohort_normal_drawdown_no_worse':sum(abs(r['metrics']['max_drawdown'])<=abs(base[(r['cohort_id'],'normal')]['metrics']['max_drawdown']) for r in normal),
            'normal_cohorts':26,'max_unmet_withdrawal_cny':max(r['unmet_withdrawal_cny'] for r in items),
            'selected_cohorts':selected,'report':f'candidates/{sid}/matrix.md'})
    body={'planned':1560,'completed':1560,'reviewed':1560,'screen_accounts_reused':sum(r['reused'] for r in rows),
        'new_matrix_accounts_computed':sum(not r['reused'] for r in rows),'screen_and_matrix_account_references':1609,'screen_and_matrix_distinct_account_identities':1599,'strategies':summary,
        'qualification':'Descriptive historical references, not new5 quota or promotion; overlapping cohorts are not independent evidence.',
        'full_reference_scope':{'planned':1872,'completed':1812,'reviewed':1812,'treasury_original_capacity_blocked':60}}
    write_json(REPORT/'receipts/top10-summary.json',body)
    lines=['# 固定Top10：全部26×6对照完成','',
        '10个固定策略各156格，共1560格完整账户、审计与经济复盘；其中10个共同筛选账户按相同身份复用，其余1550个为本次原生计算。49个筛选账户加1560格正式矩阵共1609条账户引用，去重为1599个账户身份。没有根据正式矩阵亏损或落后更换名单。',
        '', '全部26个cohort均独立100万元起账，包括原5万元研究的21种范围和5个新增范围；具体日期和156格结果见每个策略的matrix.md。六种情景为正常、双倍交易费用、延迟两日及三种相应提款组合。',
        '', '筛选与正式矩阵不是独立统计试验；相交时间段不能当作多份样本外证据。各对照差值按原数计算后保留两位；年化收益/波动为百分比，回撤为净值跌幅，差值为百分点。']
    for cid,title in [('2019-01-02__2025-12-31','共同筛选窗口'),('extended_full_to_T','2019年至最新数据'),('2026_ytd','2026年至最新数据')]:
        b=base[(cid,'normal')];t=treasury[(cid,'normal')];c=b['cohort']
        lines+=['',f'## {title}：{c["actual_start"]}—{c["actual_end"]} / {c["sessions"]}交易日','',
            '| 策略 | 年化收益 | 年化波动 | 最大回撤 | Sharpe | Δ每日Base | Δ国债 |','| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
        for title,m in [('每日Base',b['metrics']),('国债买持',t['metrics'])]:
            lines.append(f"| {title} | {pct(m['annual_return'])} | {pct(m['annual_volatility'])} | {pct(m['max_drawdown'])} | {m['sharpe']:.3f} | {(m['annual_return']-b['metrics']['annual_return'])*100:+.2f} | {(m['annual_return']-t['metrics']['annual_return'])*100:+.2f} |")
        for s in summary:
            r=next(x for x in s['selected_cohorts'] if x['cohort_id']==cid);m=r['metrics']
            lines.append(f"| [{s['name']}]({s['report']}) | {pct(m['annual_return'])} | {pct(m['annual_volatility'])} | {pct(m['max_drawdown'])} | {m['sharpe']:.3f} | {r['base_annual_return_gap']*100:+.2f} | {r['treasury_annual_return_gap']*100:+.2f} |")
    lines+=['','## 各策略跨范围现象','','以下计数只是26个已重叠cohort的描述；没有计算独立命中率或新的统计功效。',
        '', '| 策略 | 正常收益高于Base的cohort | 正常回撤不大于Base的cohort | 最多未满足提款 |', '| --- | ---: | ---: | ---: |']
    for s in summary:lines.append(f"| {s['name']} | {s['same_cohort_normal_return_wins']}/26 | {s['same_cohort_normal_drawdown_no_worse']}/26 | {s['max_unmet_withdrawal_cny']:,.2f}元 |")
    lines+=['','共同筛选窗按冻结Calmar排序第一的是“已公告分红保护卖单”，收益略低于每日Base、回撤也略小；这是一种历史风险收益取舍。小额净额调仓相对直接父策略C5没有观察到节费，交易费用与股息追税已分别披露。',
        '', '旧Base156格与旧国债96格均已同身份复用和绑定复盘；完整参考目标目前1812/1872。原国债60格仍受期初全额与原1%容量冲突阻塞，整体任务保持active。等待用户明确基准口径时不放宽策略交易容量，不成功closeout，不改生产。',
        '', '归档回执、NAS异目录回读和原task继续状态见receipts/final-archive.json。','']
    (REPORT/'matrix-summary.md').write_text('\n'.join(lines),encoding='utf-8')
    p=REPORT/'README.md';text=p.read_text(encoding='utf-8')
    text=text.replace('后续按这10个固定身份执行26个cohort×6情景，共1560格；另复用每日Base156格和旧国债96格。国债余60格仍待口径确定，当前整体任务不能结案。',
        '固定Top10的26个cohort×6情景共1560格已全部完成并经济复盘；另复用每日Base156格和旧国债96格。完整参考集1812/1872，国债余60格仍待口径确定，当前整体任务不能结案。详见[完整矩阵汇总](matrix-summary.md)和各策略matrix.md。')
    p.write_text(text,encoding='utf-8')
    print(body['full_reference_scope'])


if __name__=='__main__':main()
