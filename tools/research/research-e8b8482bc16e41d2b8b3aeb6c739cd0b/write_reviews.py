"""Write the five economic reviews and their central analysis fields from the funded tables."""
import argparse
import json
from pathlib import Path

from quant_research.continuity.delivery import ANALYSIS_FIELDS


def read(path):
    return json.loads(path.read_bytes())


DESIGNS=[
    ('压缩突破及通道持有','压缩筛选能提高突破入场质量。两臂共用通道退出及两席上限，直接对照去掉短波动低于长波动的入场条件。',
     '检验更低调仓频率下同一入场规则的净差，保留原通道退出并预先固定换仓时钟。'),
    ('持续日内买压','同一正趋势、正买压池中的日内买压排序可优于普通动量排序。两臂都持两席，每五个会话形成一次。',
     '把排序带来的标的替换与五会话反复换手拆开。新窗口事前固定持有期和同池动量对照，比较每次替换的净增量。'),
    ('成交额确认累积趋势','以相对成交额加权近期收益能提高三席组合的趋势质量。直接对照对二十个日收益赋相同权重。',
     '在相同成交额筛选和三席上限下，预先固定最低持有期，检查成交额突增后的延续与反转各贡献多少。'),
    ('周频趋势加速度','近端趋势加速条件及排序能相对仅用六十会话正趋势的两席组合产生净增量。该对照共同检验入场与排序。',
     '分开检验近端加速入场和加速排序，固定换手预算及直接对照，检查优势能否跨起点保存。'),
    ('强趋势回撤再启动','长趋势排名内出现回撤、随后重新走强可改善两席入场。直接对照保持相同六十会话排序而省去形态条件。',
     '从全市场同一强趋势池预先定义回撤深度与恢复时钟，比较跳过连续上涨标的造成的损失和成功重启的贡献。')]
TITLES=['假设与历史差异','盈亏来源','风险与年度表现','成本与仓位','机制对照与资格','结论与重开条件']


def cells(rows):
    return '\n'.join('| '+' | '.join(str(s) for s in row)+' |' for row in rows)


def extremes(pnl):
    values=sorted(((k,v) for k,v in pnl.items() if v),key=lambda p:p[1])
    return '、'.join(f'{s} {v} 元' for s,v in reversed(values[-3:])), '、'.join(f'{s} {v} 元' for s,v in values[:3])


def make(root,early_only=False):
    service=root/'phase2b-service'
    early=read(service/'early_2015_2019/account-checks.json')
    normal=read(service/'continuous_2020/account-checks.json')
    roles=read(root/'protocol-freeze.json')['candidate_ids']
    folder=Path('reports')/root.name
    analysis={}
    if not early_only:
        diagnostics=read(root/'phase2b-diagnostics/diagnostics.json')
        annual=[read(service/f'cash_start_{y}/account-checks.json') for y in range(2020,2027)]
    for idx,(role,design) in enumerate(zip(roles,DESIGNS)):
        if early_only and idx:
            break
        grid=1 if idx==0 else 5
        result=early if early_only else normal
        metrics=result['metrics']
        main=metrics[role+'/normal']
        peer=metrics[role+'-control/normal']
        top=metrics[f'Passive-Top20-Liq-{grid}/normal']
        equal=metrics[f'Passive-Full-Equal-{grid}/normal']
        gain,loss=extremes(main['asset_pnl'])
        years=main['year_pnl']
        worst=min(years,key=years.get)
        statements=[design[1],
            f"普通户期末 {main['last_nav']} 元，累计净收益 {main['total_return']}。按成交标的归因，贡献最高三项为 {gain}。损失最大三项为 {loss}。",
            f"最大回撤 {main['max_drawdown']}，年化波动 {main['volatility']}，夏普 {main['sharpe']}。连续户损失最大的一年是 {worst}，归因额 {years[worst]} 元。",
            f"平均持仓市值占 NAV 的 {main['mean_gross_exposure']}，每自然年双边换手 {main['gross_two_way_turnover_per_calendar_year']} 倍。{main['submitted']} 笔委托中 {main['filled']} 笔有成交，显性费用 {main['fees']} 元，成交价已含滑点 {main['slippage']} 元。将滑点与费用再次从期末 NAV 扣减会重复计费。",
            f"直接对照累计净收益 {peer['total_return']}，最大回撤 {peer['max_drawdown']}。同网格流动性前二十与全池等权累计净收益分别为 {top['total_return']} 和 {equal['total_return']}。候选普通日历 CAGR 为 {main['calendar_cagr']}。",
            f"早段候选日历 CAGR {early['metrics'][role+'/normal']['calendar_cagr']}，同期同网格全池等权 {early['metrics'][f'Passive-Full-Equal-{grid}/normal']['calendar_cagr']}。当前实现未达到跨周期标准。{design[2]}"]
        extra=[]
        if not early_only:
            info=diagnostics[role]
            flags=info['diagnostics']['flags']
            a=[y['metrics'][role+'/normal'] for y in annual]
            weighted=sum(x['sessions']*x['session_annual'] for x in a)/sum(x['sessions'] for x in a)
            statements[1]+=f" 全段价格损益含成交摩擦 {flags['C9']['wealth']['price_pnl']} 元，确认场内派息 {flags['C9']['wealth']['etf_distribution']} 元。"
            statements[2]+=f" 七个独立起点会话数加权年化 {weighted}。单标和单年度最高正利润份额分别为 {flags['C2']['top_asset_share']}、{flags['C2']['top_year_share']}。"
            statements[3]+=f" 50 bps 和延迟一日的连续日历 CAGR 分别为 {metrics[role+'/cost']['calendar_cagr']}、{metrics[role+'/delay']['calendar_cagr']}。这些差额同时受后续股数与现金路径影响。"
            friction=main['fees']+main['slippage']
            gross=main['last_nav']-main['initial_cash']+friction
            statements[3]+=f" 固定实际成交股数，按原开盘价重估的损益为 {gross} 元；实付佣金与成交滑点合计 {friction} 元。"
            holdings=info['holdings']
            statements[3]+=f" 普通连续户共结束 {holdings['closed']} 段单标持仓，跨收盘持有会话中位数 {holdings['median_sessions']}，五个会话以内占比 {holdings['closed_within_five_share']}。"
            statements[4]+=f" 普通直接净差 {flags['C3']['unrounded_return_margin']}，C3 标准误 {flags['C3']['bootstrap_se']}。对 family_mix 和 T43 的 A+C 判定依次为 {info['live']['family_mix']['qualified']}、{info['live']['t43']['qualified']}。"
            statements[5]+=f" 邻域均值 {flags['C1']['neighbor_mean']}，留去最大事件后的累计净差 {flags['C1']['loo_excess']}。"
            extra.extend(['## 独立年度户','','收益、年化及回撤采用小数。每年从 10 万元空仓重新形成。','',
                          cells([['年份','会话数','净收益','252 会话年化','最大回撤'],['---']*5,
                                 *[[y,x['sessions'],x['total_return'],x['session_annual'],x['max_drawdown']] for y,x in zip(range(2020,2027),a)]]),''])
        extra.extend(['## 连续户逐年盈亏','','金额单位为人民币元。','',
                      cells([['日历年','净损益'],['---','---:'],*years.items()]),''])
        for key in ('split_effective','split_record','missing_limit','unexplained_factor','money_name_eligible'):
            ex=main['exceptions'][key]
            extra.append(f"- {key} 涉及 {len(ex['held'])} 个实持代码日、{len(ex['filled'])} 个实际成交代码日。")
        extra.append('- 曾持有已退市标的 '+('、'.join(main['delisted_ever']['held']) or '0 只')+'。')
        dest=folder/'candidates'/role
        dest.mkdir(parents=True,exist_ok=True)
        path=dest/('early-review.md' if early_only else 'review.md')
        contents=[f'# {role} {design[0]}', '',f"账户区间 {main['start']} 至 {main['end']}。默认 Rust 运行 `{result['run_id']}`，归档 SHA-256 `{result['artifact']['sha256']}`。",'']
        for section,paragraph in zip(TITLES,statements):
            contents.extend(['## '+section,'',paragraph,''])
        path.write_text('\n'.join(contents+extra)+'\n',encoding='utf8')
        analysis[role]=dict(zip(ANALYSIS_FIELDS,statements))
    target=root/'phase2b-diagnostics'/('early-analysis.json' if early_only else 'analysis.json')
    target.write_text(json.dumps(analysis,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('--early-only',action='store_true')
    args=cli.parse_args()
    make(args.root,args.early_only)
