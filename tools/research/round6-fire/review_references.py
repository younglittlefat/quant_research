"""Economic review of every real Base/Treasury matrix account; never replay."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.core.evaluation import metrics
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'artifacts/round6-fire'
REPORT = ROOT/'reports/round6-fire'
LABELS = {'normal':'正常', 'cost':'双倍费用', 'delay':'延迟两日',
          'withdrawal':'提款', 'withdrawal_cost':'提款及双倍费用', 'withdrawal_delay':'提款及延迟'}


def percent(x):
    return f'{100*x:.2f}%'


def main():
    matrices = {k:read_json(OUT/(k+'-matrix')/'results.json') for k in ('base','treasury')}
    if any(len(rows)!=156 for rows in matrices.values()):
        raise RuntimeError('do not publish partial matrix as final')
    maps = {k:{(r['cohort']['cohort_id'],r['scenario']):r for r in rows} for k,rows in matrices.items()}
    summary={}
    for kind, rows in matrices.items():
        folder=REPORT/'references'/kind
        store=RunStore(OUT/(kind+'-matrix'))
        title = '每日部署Base' if kind=='base' else '511010期初买持国债ETF'
        reviewed=[]; blocked=[]
        for row in rows:
            key=(row['cohort']['cohort_id'],row['scenario'])
            if row['status']!='completed':
                blocked.append({'cohort':key[0],'scenario':key[1],'reason':row['reason']});continue
            ref=row['account']; tables,_=store.load_account(ref['account_id'],ref['identity'],required=True)
            d=tables['daily_equity']; p=tables['positions'];o=tables['orders']
            contribution=p.groupby('ts_code').pnl_contribution_cny.sum().sort_values()
            year=[]
            for y, group in d.groupby(pd.to_datetime(d.trade_date).dt.year):
                year.append({'year':int(y),**metrics(group.daily_return)})
            worst=min(year,key=lambda x:x['total_return'])
            normal=maps[kind][(key[0],'normal')]
            item={'cohort':row['cohort'],'scenario':row['scenario'],'account':ref,
                  'metrics':row['metrics'],'terminal_nav_cny':row['terminal_nav_cny'],
                  'total_wealth_cny':row['total_wealth_cny'],'cost_cny':row['cost_cny'],
                  'withdrawn_cny':row['withdrawn_cny'],'unmet_withdrawal_cny':row['unmet_withdrawal_cny'],
                  'reserve_breaches':row['reserve_breaches'],'forced_sales':int(d.forced_sale_count.sum()),
                  'cash_fraction_mean':float((d.cash_cny/d.nav_cny).mean()),'exposure_mean':float(d.exposure.mean()),
                  'fills':int(o.fill_quantity.ne(0).sum()),'attribution_cny':contribution.to_dict(),
                  'yearly_slices':year,'worst_slice':worst,
                  'own_normal_annual_return_gap':row['metrics']['annual_return']-normal['metrics']['annual_return'],
                  'base_deltas':{}}
            for other in ('base','treasury'):
                candidate=maps[other][key]
                if candidate['status']=='completed':
                    item['base_deltas'][other]={
                        'annual_return_gap':row['metrics']['annual_return']-candidate['metrics']['annual_return'],
                        'volatility_increment':row['metrics']['annual_volatility']-candidate['metrics']['annual_volatility'],
                        'drawdown_magnitude_increment':abs(row['metrics']['max_drawdown'])-abs(candidate['metrics']['max_drawdown'])}
                else:item['base_deltas'][other]={'status':'unavailable','reason':candidate['reason']}
            reviewed.append(item)
        write_json(folder/'economic-review.json',{'identity':title,'plan_ref':reference(OUT/(kind+'-matrix')/'plan.json'),
             'completed_accounts':len(reviewed),'reviewed_accounts':len(reviewed),'blocked_cells':blocked,'accounts':reviewed,
             'qualification':'Historical descriptive reference; original current-vintage and exposed-sample limits remain. No production permission.'})
        lines=[f'# {title}：百万元对照复盘','',f'26个独立起账cohort × 6情景，应交付156格；已完成且审计、回读、复盘{len(reviewed)}格，未完成{len(blocked)}格。每格本金100万元，来源及精确交易日绑定账户身份。',
             '', '正常情景不提款；提款情景首年支取4万元、每年递增2%，初始现金储备8万元。收益按排除外部提款影响的每日净值收益计算；终值另列实际已提款财富。每一年度统计只是该账户的切片，不当作新独立窗口。',
             '', '## 各cohort正常情景', '', '| 起止交易日 | 天数 | 年化收益 | 年化波动 | 最大回撤 | 相对另一Base年化差 |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
        for row in rows:
            if row['scenario']!='normal':continue
            c=row['cohort']; label=c['actual_start']+'—'+c['actual_end']
            if row['status']!='completed':lines.append(f'| {label} | {c["sessions"]} | 未执行：容量不足 | — | — | — |');continue
            other=maps['treasury' if kind=='base' else 'base'][(c['cohort_id'],'normal')]
            gap=f"{100*(row['metrics']['annual_return']-other['metrics']['annual_return']):+.2f}个百分点" if other['status']=='completed' else '国债容量阻塞'
            m=row['metrics'];lines.append(f'| {label} | {c["sessions"]} | {percent(m["annual_return"])} | {percent(m["annual_volatility"])} | {percent(m["max_drawdown"])} | {gap} |')
        lines+=['','## 每个已完成账户的经济解释','',
            '费用和延迟情景用于压力检验；相对正常收益差不能直接当作纯费用贡献，因为成交数量和后续持仓可能随账户路径改变。银行/债券/黄金的持仓贡献按实际账表记账，不解释为因果超额收益。']
        for r in reviewed:
            c=r['cohort'];m=r['metrics'];a=r['attribution_cny'];other=r['base_deltas']['treasury' if kind=='base' else 'base']
            gap=(f"相对另一Base年化差{100*other['annual_return_gap']:+.2f}个百分点、波动增{100*other['volatility_increment']:+.2f}个百分点、回撤幅度增{100*other['drawdown_magnitude_increment']:+.2f}个百分点。" if 'annual_return_gap' in other else '同cohort国债期初容量不足，差值未知，不能填零。')
            contrib='；'.join(f'{k} {v:+,.0f}元' for k,v in a.items())
            lines+=['',f'### {c["cohort_id"]} / {LABELS[r["scenario"]]}','',
                f"年化收益{percent(m['annual_return'])}、波动{percent(m['annual_volatility'])}、最大回撤{percent(m['max_drawdown'])}；较本策略正常情景年化差{100*r['own_normal_annual_return_gap']:+.2f}个百分点。{gap}",
                f"期末账户{r['terminal_nav_cny']:,.2f}元，含累计提款财富{r['total_wealth_cny']:,.2f}元，成本{r['cost_cny']:,.2f}元，{r['fills']}笔成交；平均现金{percent(r['cash_fraction_mean'])}、平均投入{percent(r['exposure_mean'])}。实际提款{r['withdrawn_cny']:,.2f}元、未满足{r['unmet_withdrawal_cny']:,.2f}元、储备不足{r['reserve_breaches']}日、被迫卖出{r['forced_sales']}次。",
                f"最差账户年度切片为{r['worst_slice']['year']}，该片段累计收益{percent(r['worst_slice']['total_return'])}。证券损益贡献：{contrib}。"]
        if blocked:
            lines+=['','## 原样保留的未完成格','',
                '原合同每笔成交不超过20日平均成交额的1%。下列窗口在首日无法一次买入全部合法整手资金；没有多日摊买、闲置大半本金或换cohort冒充完成。',
                '', '| cohort | 情景 | 原因 |','| --- | --- | --- |']
            lines += [f"| {r['cohort']} | {LABELS[r['scenario']]} | {r['reason']} |" for r in blocked]
        lines+=['','## 决定','',
            '部署Base作为已运行政策对照保留；描述性全窗口账户成功不等于来源首次披露版本或未来样本认证。' if kind=='base' else
            '511010是实际国债ETF基准，包含债券久期、净值波动和市场价格风险，不是保本保证利率。96格可复用，其余60格必须保留未完成；若原期初全额要求和原容量上限不变，当前可用载体未能完成全部矩阵。',
            '所有已执行账户已复盘；不以失败格无账户为由把完整156格交付率写成100%。机器明细、各证券贡献、全部账户引用见同目录economic-review.json。']
        (folder/'review.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        summary[kind]={'planned':156,'completed':len(reviewed),'reviewed':len(reviewed),'blocked':len(blocked),'review_ref':reference(folder/'review.md')}
        print(kind,json.dumps(summary[kind]),flush=True)
    write_json(REPORT/'reference-summary.json',summary)


if __name__=='__main__':main()
