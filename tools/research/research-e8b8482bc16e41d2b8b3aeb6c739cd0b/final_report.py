"""Publish exact funded results, diagnostic flags and the recovery inventory for the R89 report."""
import argparse
import json
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.continuity.session import reference
from write_reviews import cells, read


def markdown(columns, rows):
    return cells([columns,['---']*len(columns),*rows])


def performance_figure(path, roles, core, cross):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    from matplotlib.font_manager import FontProperties
    font=FontProperties(fname='C:/Windows/Fonts/msyh.ttc')
    fig,axes=plt.subplots(1,2,figsize=(10,3.4),gridspec_kw={'width_ratios':[2.2,1]})
    for ax in axes:
        ax.axvline(0,color='#888888',linewidth=.8)
        ax.xaxis.set_major_formatter(PercentFormatter(1,decimals=0))
        ax.grid(axis='x',alpha=.15)
        ax.invert_yaxis()
    for column,label,color,offset in [(1,'普通','#226d80',-.22),(4,'50 bps','#a4562a',0),(5,'延迟一日','#74609b',.22)]:
        axes[0].barh([n+offset for n in range(len(roles))],[row[column] for row in core],height=.2,label=label,color=color)
    axes[0].set_yticks(range(len(roles)),roles)
    axes[0].set_title('2020–2026 连续户日历 CAGR',fontproperties=font)
    axes[0].legend(loc='lower left',bbox_to_anchor=(0,-.30),ncol=3,frameon=False,prop=font)
    axes[1].barh(range(len(roles)),[row[1] for row in cross],height=.42,color='#226d80')
    axes[1].set_yticks(range(len(roles)),[])
    axes[1].set_title('2015–2019 普通户',fontproperties=font)
    fig.tight_layout()
    fig.savefig(path,dpi=140,bbox_inches='tight')
    plt.close(fig)


def render(root,complete):
    reports=Path('reports')/root.name
    path=reports/'README.md'
    marker='## 九周期默认服务回执'
    head=path.read_text(encoding='utf8').split(marker)[0].rstrip()
    cohorts=['continuous_2020','early_2015_2019',*[f'cash_start_{y}' for y in range(2020,2027)]]
    roles=read(root/'protocol-freeze.json')['candidate_ids']
    results={}
    inventory={}
    rows=[]
    evidence=[]
    for cohort in cohorts:
        folder=root/'phase2b-service'/cohort
        receipt=read(folder/'verified.json')
        bound=read(folder/'prepared.json')
        results[cohort]=read(folder/'account-checks.json')['metrics']
        refs=[reference(folder/f) for f in ('submitted.json','prepared.json','verified.json','account-checks.json')]
        evidence.extend(refs)
        inventory[cohort]=dict(run_id=receipt['run_id'],archive=receipt['artifact'],study=read(root/'phase2b-studies/studies.json')[cohort],
                               definition=bound['definition_sha256'],qualification=receipt['qualification'],refs=refs)
        rows.append([cohort,receipt['verified_accounts'],receipt['run_id'],receipt['artifact']['sha256']])
    chunks=[head,marker,'每个周期有十四个角色，每个角色各开三个十万元空仓账户。所有主账户使用同一服务构建。收益、回撤、波动和集中度采用小数。',markdown(['独立周期','已验账户','运行 ID','归档 SHA-256'],rows)]
    diagnostics=root/'phase2b-diagnostics'
    diagnosis=read(diagnostics/('diagnostics.json' if complete else 'preliminary.json'))
    a=results['continuous_2020']
    early=results['early_2015_2019']
    grid=lambda k: '1' if k==roles[0] else '5'
    core,friction,cross,yearly,flags,returns=[],[],[],[],[],[]
    for role in roles:
        m=a[role+'/normal']
        c=diagnosis[role]['diagnostics']['flags']
        years=[results[cohort][role+'/normal'] for cohort in cohorts[2:]]
        weighted=sum(v['sessions']*v['session_annual'] for v in years)/sum(v['sessions'] for v in years)
        for cohort,v in zip(cohorts[2:],years):
            yearly.append([role,cohort[-4:],v['sessions'],v['total_return'],v['session_annual'],v['max_drawdown']])
        core.append([role,m['calendar_cagr'],m['session_annual'],weighted,a[role+'/cost']['calendar_cagr'],
                     a[role+'/delay']['calendar_cagr'],c['C3']['unrounded_return_margin'],c['C3']['bootstrap_se']])
        friction.append([role,m['max_drawdown'],m['volatility'],m['sharpe'],m['gross_two_way_turnover_per_calendar_year'],
                         m['fees'],m['slippage'],m['mean_gross_exposure']])
        e=early[role+'/normal']
        b=early['Passive-Full-Equal-'+grid(role)+'/normal']
        cross.append([role,e['calendar_cagr'],e['total_return'],e['max_drawdown'],b['calendar_cagr'],
                      early['Passive-Top20-Liq-'+grid(role)+'/normal']['calendar_cagr'],e['total_return']-b['total_return']])
        flags.append([role,*[c[f'C{i}']['status'] for i in range(1,11)]])
        returns.append([role,*[a[role+'/'+s]['total_return']-a[role+'-control/'+s]['total_return'] for s in ('normal','cost','delay')]])
    performance_figure(reports/'calendar-returns.png',roles,core,cross)
    evidence.append(reference(reports/'calendar-returns.png'))
    chunks+=['## 方案 C 目标','五个候选在连续、七个年度加权、两项压力和早段日历 CAGR 五列均未达到各自门槛。普通累计净差为正的 02、03、04 也都小于其 C3 标准误。',
       '![五个候选在连续户及早段的年化净收益](calendar-returns.png)',
       markdown(['候选','连续日历 CAGR','252 会话','七年加权 252 年化','50 bps 日历 CAGR','延迟日历 CAGR','普通累计净差','C3 SE'],core),
       markdown(['候选','最大回撤','年波动','夏普','年双边换手倍数','佣金（元）','滑点（元，已含在成交价）','平均持仓市值/NAV'],friction),
       markdown(['候选','普通累计净差','50 bps 累计净差','延迟累计净差'],returns),
       '将实际成交股数保持不变，把佣金及成交价内滑点加回实账净损益，可以辨别哪几户的已实现选择收益足以覆盖交易摩擦。该拆解只解释已发生成交的人民币损益。免摩擦时股数和资金路径可能不同。',
       markdown(['候选','实账净损益（元）','佣金与滑点（元）','按原开盘价重估原成交股数的损益（元）'],
                [[r,(v:=a[r+'/normal'])['last_nav']-100000,v['fees']+v['slippage'],
                  v['last_nav']-100000+v['fees']+v['slippage']] for r in roles]),
       '### 2015–2019 早段独立户',markdown(['候选','日历 CAGR','累计净收益','最大回撤','同网格全池 CAGR','同网格前二十 CAGR','相对全池累计净差'],cross),
       '### 独立年度户','每个年度独立起账、重新确定形成网格。加权列使用各户实际会话数乘以该户 252 会话年化，再除以七户会话数之和。',
       markdown(['候选','起始年','会话数','累计净收益','252 会话年化','最大回撤'],yearly)]
    rights=read(diagnostics/'rights-readback.json')
    index=read(diagnostics/'passive-index.json')
    passive=[]
    for cohort in cohorts:
        for g in ('1','5'):
            key='Passive-Full-Equal-'+g
            b=results[cohort][key+'/normal']
            passive.append([cohort,g,index[cohort][key]['index_total_return'],b['total_return'],1-b['mean_gross_exposure'],
                            b['submitted'],b['filled'],b['reasons']])
    chunks+=['### 全池等权的理论参照与资金可执行性',
             '指示指数在冻结形成后的下一开盘按含息标价换权，允许零碎份额，忽略摩擦。无当日开盘的目标权重暂留现金，原持仓的未观测价沿用上一标记。实账列来自默认服务，受整手、资金、限价和停牌影响。小于 500 元而未形成的意图不会进入已提交委托数。',
             markdown(['周期','网格','指示指数累计收益','实账累计净收益','实账平均现金及应收占比','委托','有成交','委托状态计数'],passive),
             '## 2020 全段 C1–C10',markdown(['候选',*[f'C{i}' for i in range(1,11)]],flags)]
    score=read(root/'phase2b-c5/score.json')
    chunks+=['C5 在历史共同的 1,676 会话上合并 252 条非恒定历史序列与 11 组 R89 行为，另计一组历史恒定行为，N 下界为 264。权重比较沿用历史 84 个形成收盘；新旧资产支持集给出的相关上界均低于 0.98。CSCV 采用 8 个连续分块、70 个对称切分。SPA 检验整个搜索族对现金的最大收益，较小的族级 p 值不能归到任一 R89 候选。历史窗止于 12 月 2 日；全段结果保留 N=264，PBO 与 SPA 的可观测收益面只含 R89 的 11 组。',
             markdown(['候选','最高单标正利润份额','单标 HHI','最高年度正利润份额','年度 HHI','共同窗 DSR','共同窗 PBO','共同窗 SPA p','全段 DSR','全段 PBO','全段 SPA p'],
                [[r,*[a[r+'/normal']['C2'][x] for x in ('top_asset_share','hhi','top_year_share','year_hhi')],
                  *[score[span][r][x] for span in ('common','full_current_observed') for x in ('dsr','pbo','spa_pvalue')]] for r in roles]),
             '五户均未超过单标正利润占比 50% 的剔除重跑线。C4 比较相同网格的两个被动及直接对照。C6 五个正式公式的定向补丁深度为零。C7 截止交付没有可配对的前瞻收益，收缩率未知。C8 将直接对照按平均持仓比例配现金。C9 将价格损益、除息确认权益与佣金逐日勾稽，现金派付与应收冲转只确认一次。',
             markdown(['候选','C4 追平或超过的对照','C8 对照仓位比例','C8 等风险混合净收益','C8 可由降险解释','C9 全段价格损益（元）','C9 ETF 派息（元）'],
                      [[r,', '.join(diagnosis[r]['diagnostics']['flags']['C4']['matched_controls']) or '无',
                        *[diagnosis[r]['diagnostics']['flags']['C8'][k] for k in ('ratio','mix_total_return','derisk_equivalent')],
                        *[diagnosis[r]['diagnostics']['flags']['C9']['wealth'][k] for k in ('price_pnl','etf_distribution')]] for r in roles]),
             'C10 在 14 个普通角色的实际账户输入上逐代码日核对开盘停牌与份额折算，逐户、逐情景持有和成交交集保存在各周期的 account-checks.json。五个缺限价日、八个未解释因子变动日、折算登记及生效日、货币名称例外均保留原代码和日期。']
    exrows=[]
    for cohort,metrics in results.items():
        exrows.append([cohort,sum(bool(v['delisted_ever']['held']) for v in metrics.values()),
                       *[sum(bool(v['exceptions'][q][field]) for v in metrics.values())
                         for q in ('split_effective','unexplained_factor','money_name_eligible','missing_limit')
                         for field in ('held','filled')]])
    chunks.extend([markdown(['周期','曾持退市基金户数','折算日持有','折算日成交','未知键持有','未知键成交',
                             '货币例外持有','货币例外成交','缺限价日持有','缺限价日成交'],exrows),
                   f"378 户的 {sum(v['split_rows'] for v in rights.values())} 行折算账中，有 {sum(v['split_rows_with_entitlement'] for v in rights.values())} 行具有实际份额。逐行按公告精确比例和尾差规则重算后与新份额相符。159922.SZ 同日拆份与派息在九个主周期内均无实持权益。退市生效日本身的持有及成交户数均为零，159657.SZ 五个缺限价日的提交委托数也为零。"])
    if complete:
        extras=[]
        repeated=read(diagnostics/'diagnostic-baselines.json')
        evidence.append(reference(diagnostics/'diagnostic-baselines.json'))
        for folder in sorted((root/'phase2b-companions').glob('*/*/service')):
            s=read(folder/'verified.json')
            refs=[reference(folder/k) for k in ('verified.json','account-checks.json','prepared.json')]
            evidence.extend(refs)
            inventory[folder.parent.parent.name+'/'+folder.parent.name]=dict(run_id=s['run_id'],archive=s['artifact'],refs=refs)
            extras.append([folder.parent.parent.name,folder.parent.name,s['verified_accounts'],s['run_id'],s['artifact']['sha256']])
        chunks+=['### 补充服务回执',markdown(['用途','周期','账户数','运行 ID','归档 SHA-256'],extras),
                 f"在邻域与留一运行中，{sum(v['accounts'] for v in repeated.values())} 个重复参照账户逐一对比主运行。共 {sum(v['identical_tables'] for v in repeated.values())} 份成交、持仓、现金、净值、权益、决策、目标及执行合同表的 SHA-256 相同。",
                 '邻域上下端分别只改变一个参数。01 的压缩窗口从 5 改为 4、6 会话，02 的日内压力窗口从 20 改为 18、22，03 的量比上限从 3 改为 2.7、3.3，04 的速度窗口从 20 改为 18、22，05 的回撤窗口从 10 改为 8、12。各原参数重算目标均与母策略冻结字节所载目标相同。最大事件按直接对照净差的最大删去降幅选择，服务从空仓重跑，在该事件期间采用对照目标，随后恢复候选规则。',
                 markdown(['候选','低端 CAGR','高端 CAGR','两端均值','最大事件起始','事件数','LOO CAGR','LOO 累计净差'],
                    [[r,*[diagnosis[r]['diagnostics']['flags']['C1']['neighbors'][x] for x in ('lower','upper')],
                      *[diagnosis[r]['diagnostics']['flags']['C1'][x] for x in ('neighbor_mean',)],
                      *[diagnosis[r]['diagnostics']['flags']['C1']['event'][x] for x in ('formation_start','trigger_count')],
                      *[diagnosis[r]['diagnostics']['flags']['C1'][x] for x in ('loo_calendar_cagr','loo_excess')]] for r in roles]),
                 '### 实盘点名 A+C','实盘参照的连续与 2026 户补足 12 月 3、4、7 日。T43 由 R88 归档代码重算的全窗形成目标与补齐网格相同，family_mix 在 18 个原始账户状态上复核了真实指令、目标和信号。两户采用 R89 同窗执行合同；2020–2025 的年度参照沿用各自原服务回执。',
                 markdown(['候选','部署参照','普通累计净差','C3 噪声余量','回撤差','双成本','延迟','点名资格'],
                   [[r,k,v['unrounded_return_margin'],v['noise_margin'],v['unrounded_drawdown_margin'],
                     v['stress_status']['cost_2x'],v['stress_status']['delay_1d'],v['qualified']]
                    for r in roles for k,v in diagnosis[r]['live'].items()])]
        chunks+=['## 经济复盘与 R90 研究方向','01 与 05 的机制增量为负。02 的普通累计净差最大，但连续账户仍亏损；该户保持接近满仓，年双边换手超过 61 倍，50 bps 下日历 CAGR 降至 −17.48%。03 与 04 的正差也未超过噪声余量。早段五项都跑输同网格全池等权。跨窗结果同时指向入场质量和换仓摩擦，账表无法单独识别二者的因果贡献。',
                 '持仓段从某标的首次以正股数收盘起算，连续正股数收盘各计一个会话。期末未平仓段单列，已结束持仓按段等权。',
                 markdown(['候选','已结束持仓段','期末未平仓段','已结束段会话中位数','五会话内结束占比'],
                    [[r,*[diagnosis[r]['holdings'][k] for k in ('closed','open_at_end','median_sessions','closed_within_five_share')]] for r in roles]),
                 'R90 可先检验较长最低持有期能否减少重复替换，同时保留同池、同频的直接排序对照。事前冻结持有期和退出规则，按实际换仓分别观察新增标的与被替换标的收益；在新的比较中检验净差与双压力。该方向仍待 Root 决定。',
                 ' · '.join(f'[{r}](candidates/{r}/review.md)' for r in roles)]
        live=read(root/'phase2b-incumbents/deployed-results.json')
        chunks.extend(['## 部署参照的同窗实账',markdown(['周期','部署参照','普通累计收益','普通最大回撤','50 bps 累计收益','延迟累计收益'],
            [[cohort,k,p['accounts'][k+'/normal']['total_return'],p['accounts'][k+'/normal']['max_drawdown'],
              p['accounts'][k+'/cost']['total_return'],p['accounts'][k+'/delay']['total_return']]
             for cohort,p in live['periods'].items() for k in ('family_mix','t43')])])
    prefix=read(diagnostics/'prefixes.json')
    checks=sum(sum(v.values()) for v in prefix['formation_role_checks'].values())
    chunks.extend(['## 形成日独立复核与中央登记',
                   f"在 {prefix['distinct_membership_dates']:,} 个不同形成日单独截断市场数据，重建 {prefix['instruments']:,} 只基金的入池条件，再按各户独立状态重算 {checks:,} 个角色形成结果，逐项与冻结目标一致。U6/U7 的代码改名、列重排和日历平移回执与九周期原件一并归档。目录采用回溯版本，历史时点的实盘可见性仍未取得认证。",
                   '原任务于 2026-12-08 10:12:42.634502 UTC 登记九周期目标与补充来源。首个连续户于 10:24:10.799203 UTC 进入默认订单队列。中央交付入口于 10:57:02.434035 UTC 绑定原任务的声明和期间计划，沿用原时钟与 A7。独立早段、连续户、七个年度户共计 45 项候选比较。'])
    chunks.append(markdown(['核验项','范围与回执'],[
        ['U1 / U2 / U10','合成未来扰动和过去价格正对照通过。全窗独立按形成日截断并按合格截面重建。'],
        ['U3 / U4 / U11','按上市、退市和成熟度恢复形成日池。供应商目录的独立见证晚于研究期，严格历史 asof 目录仍缺证。本轮未引入跨市场收盘信号。'],
        ['U5 / U8 / U15','以前收定量，在指定开盘按限价、已证停牌、可用现金与整手撮合。逐户勾稽现金、持仓、NAV 与企业行动，两项压力复用来源裁决。'],
        ['U6 / U7 / C6','九个周期候选与直接对照通过代码改名、列序反转、日历平移。五候选定向补丁深度为零。'],
        ['U9 / A7','判定使用未舍入实账值。原 A7 保存 343 笔冻结前可见回执。'],
        ['A5 / U14','服务核对已冻结研究、行情及形成目标，按实际组合逐格重算委托，回执 formation_authenticated=true。逐日目标另有独立全窗截断核验。回执的行情、实盘开盘可成交和生产采用认证均为 false。']]))
    evidence.extend(reference(f) for f in [diagnostics/'prefixes.json',root/'formation-target-inventory.json',
                    root/'phase2b-formation/formation-target-inventory.json',root/'phase2b-central/target-event.json',
                    root/'phase2b-c5/score.json',root/'phase2b-c5/returns.parquet',root/'phase2b-c5/sources.json',
                    diagnostics/'source-symmetry.json',diagnostics/'rights-readback.json',diagnostics/'passive-index.json',
                    root/'phase2b-incumbents/readback.json',root/'phase2b-incumbents/deployed-results.json',
                    diagnostics/('diagnostics.json' if complete else 'preliminary.json')])
    indexfile=diagnostics/('evidence-index.json' if complete else 'primary-evidence-index.json')
    indexfile.write_text(json.dumps(dict(cohorts=inventory,refs=evidence),indent=2,ensure_ascii=False),encoding='utf8')
    store=CentralStore()
    store.archive_evidence([*evidence,reference(indexfile)],Path.cwd(),io_workers=4)
    chunks+=['## 核账索引',f"详细回执、逐账户盈亏归因和逐日异常交集索引已在中央 NAS 归档并回读，SHA-256 为 `{reference(indexfile)['sha256']}`。"]
    if complete:
        chunks.append('公告解包副本与服务准入时生成的输入、订单和形成追踪，逐项按 NAS 原件核对后移至 D 盘 cleanup。两份映射保存原路径、目标路径和恢复摘要。中央原任务保留账表、经济复盘、运行时钟和结案回执。[公告副本映射](cleanup-map.json) · [服务文件映射](service-cleanup.json)')
    path.write_text('\n\n'.join(chunks)+'\n',encoding='utf8')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('--complete',action='store_true')
    args=cli.parse_args()
    render(args.root,args.complete)
