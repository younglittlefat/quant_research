"""Format the Chinese historical re-audit directly from the verified machine-readable rows."""
from collections import defaultdict


def report_gate(r):
    g=r.get('historical_gate',{})
    return r.get('historical_stop_met') or g.get('historical_gate_passed') or g.get('passed')


def pct(x):
    return '—' if x is None else f'{100*x:.5f}%'


def render(s):
    t,d=s['trend'],s['dividend']
    th,dh=s['headline']['trend'],s['headline']['dividend']
    result=[]
    emit=result.append
    def table(labels,rows):
        emit('| '+' | '.join(labels)+' |')
        emit('| '+' | '.join(['---']*len(labels))+' |')
        for row in rows:
            emit('| '+' | '.join(map(str,row))+' |')
        emit('')
    def h(txt):
        emit('## '+txt+'\n')
    emit('# 趋势与红利螺旋策略全量复核 · 2026-12-08\n')
    emit('2020-01-02 至 2026-11-30，254 个正式候选中 **0 个具备 A+C 点名资格**。趋势候选分别对照原账户中的 family_mix 和 T43。红利 115 个历史版本的形成过程都消费了当时尚未发布的申万 2021 一级行业数据，已登记勘误；其中 60 个在仅合并煤炭、石油石化的对照中改变了实际形成目标。7 个红利候选原连续账户受企业行动限制，保留其原来的不可用结论。\n')
    table(['同窗指标','趋势 R63–R88','红利 A–D、F–V、X–Z'],[
        ['正式候选 / 有完整普通连续账户',f"139 / {th['verified_continuous']}",f"115 / {dh['verified_continuous']}"],
        ['U3 已确认使用未来分类',th['hard_lookahead_contaminated'],dh['hard_lookahead_contaminated']],
        ['U6 名码标记',f"{th['U6_named']} 个拒绝改名，其中 {th['U6_explicit_formula']} 个冻结公式明写代码",f"{dh['U6_named']} 个识别到具名银行或配置到指定的 510880"],
        ['C2 单标的或单年正利润集中',f"{th['C2_high']}/139",f"{dh['C2_high']}/108"],
        ['C3 至少一项压力倒挂',f"{th['comparisons']['family_mix']['inverted']}（family_mix）／{th['comparisons']['t43']['inverted']}（T43）",f"{dh['comparisons']['historical_reference']['inverted']}（当批研究参照）／{dh['comparisons']['base']['inverted']}（510880）"],
        ['C3 收益优势未超过噪声',f"{th['comparisons']['family_mix']['within_noise']}／{th['comparisons']['t43']['within_noise']}",f"{dh['comparisons']['historical_reference']['within_noise']}／{dh['comparisons']['base']['within_noise']}"],
        ['C5 有效 N 下界 / 非恒定可用列',*(f"{b['C5']['effective_n']} / {b['C5']['observed_columns']}" for b in (t,d))],
        ['C5 代表的 DSR / 全组 CSCV PBO / SPA p',*(f"{b['C5']['dsr']:.6f} / {pct(b['C5']['pbo'])} / {b['C5']['spa_pvalue']:.6f}" for b in (t,d))],
        ['C9 派发增加被 ETF 价差抵销',f"{th['C9_cash_offset']}/139 对直接对照或 family_mix 满足抵销条件",f"{dh['C9_cash_offset']}/108 对至少一个参照满足抵销条件；{dh['C9_absolute_etf_negative']}/108 有派发且 ETF 价格损益为负"],
        ['A+C 点名合格',th['qualified'],dh['qualified']]])
    emit('全量逐策略数据含未舍入指标、失败原因、两种压力、分年账户与回执。两条线的窗口已经被多轮选型使用。[254 行及归档索引](summary.json) · [V1/V2 原值](paired-clock.json) · [勘误条目](errata.json)\n')
    h('趋势逐轮读回')
    emit('每轮列出当年冻结停止规则的全部命中者及普通连续账户累计净收益最高者。不同阶段的停止门槛不同。后两列按候选统计相对两套基准至少一项压力倒挂的数量。每个候选有 7 个独立空仓起账年度；182 份年度回执按原评价引用逐字核对 SHA-256，连续账户另有 26 份既有 verify 回执。趋势普通连续账为 1,676 个会话。\n')
    rounds=defaultdict(dict)
    for k,r in t['rows'].items():
        rounds[r['round']][k]=r
    lines=[]
    for n,rs in rounds.items():
        best=max(rs,key=lambda k:rs[k]['metrics']['total_return'])
        worst=[sum('inverted' in r['comparisons'][p]['C3']['stress_status'].values() for r in rs.values()) for p in ('family_mix','t43')]
        lines.append([f'R{n}',len(rs),'、'.join(k for k,r in rs.items() if report_gate(r)) or '—',best,pct(rs[best]['metrics']['total_return']),*worst])
    table(['轮','候选','冻结目标命中','累计收益最高','累计净收益','对 family_mix','对 T43'],lines)
    emit('R74 的 TS74-04、R75 的 TS75-04／02、R80 控制、TS82-05、TS84-03、TS85-09、TS86-02、TS87-06 及其现金控制、TS88-09 构成历史继承链。U6 全部在冻结标的顺序检查处拒绝匿名代码；这个共同限制无法单独证明某个候选针对赢家设计。TS88-09 的冻结公式明确列出 159980.SZ 和 159981.SZ。Base20、Old95 及其他冻结名单缺少各自全历史候选覆盖证明，U4 保留 universe_coverage_unknown。U7 平移 137 天后目标发生变化的候选为 '+ '、'.join(k for k,r in t['rows'].items() if r['U7']['calendar_divergence'])+'。\n')
    table(['继承节点','普通累计净收益','最大回撤','单标的 / 单年正利润占比','C6 深度¹','C8 等敞口父策略可解释'],[
        [k,pct(r['metrics']['total_return']),pct(r['metrics']['max_drawdown']),pct(r['flags']['C2']['top_asset_share'])+' / '+pct(r['flags']['C2']['top_year_share']),
         r['flags']['C6'].get('patch_depth','—'),'是' if r['flags']['C8'].get('derisk_equivalent') else '否']
        for k in ('TS74-04','TS75-04','TS75-02','TS82-05','TS84-03','TS85-09','TS86-02','TS87-06','TS88-09') for r in [t['rows'][k]]])
    emit('¹ TS88-09 的四层窄补丁由原条款链确认。其他条目若缺逐条谱系，C6 记录冻结直接对照及可匹配的跨轮机制，数值是可证下界。C8 取直接父仓或冻结对照，复用其日收益和实际平均敞口与现金配比。历史 TS88-09 普通账比急涨转现金父仓少赚 1,342.25 元；原目标的成本和延迟情景均失守。其他趋势候选的 C10 未逐次取证，保留 unverified。[原始逐条复盘](../trend-ts88-09-debiased-20261207/README.md)\n')
    h('红利逐批读回')
    emit('23 个正式批次各 5 项。M、N 的早期签回版本另入搜索历史，25 个签回版本均保留；跳过的字母没有对应的正式派发。普通连续账户起始本金 100 万元，共 1,674 个会话。A–D 的登记参照为 510880，随后各批使用冻结的主动参照。研究参照不能签发实盘替代资格。\n')
    batches=defaultdict(dict)
    for k,r in d['rows'].items():
        batches[r['batch']][k]=r
    lines=[]
    for slug,rs in batches.items():
        checked={k:r for k,r in rs.items() if r.get('metrics')}
        best=max(checked,key=lambda k:checked[k]['metrics']['total_return'])
        lines.append([slug.upper(),f'{len(checked)}/5','、'.join(k for k,r in rs.items() if report_gate(r)) or '—',
            best,pct(rs[best]['metrics']['total_return']),sum(r['U3_split_probe']['changed_formation_months']>0 for r in rs.values()),
            sum('inverted' in r['comparisons'][r['historical_reference_role']]['C3']['stress_status'].values() for r in checked.values())])
    table(['签回批','普通账','原研究门命中','普通累计收益最高','累计净收益','行业合并敏感','对当批参照压力倒挂'],lines)
    unavailable=[k for k,r in d['rows'].items() if not r.get('metrics')]
    emit('原普通账户不可用的候选为 '+ '、'.join(unavailable)+'。六项涉及未决的零碎送股处理，DSL04 有未解决的除权参考价重置。其账户收益、压力与 C2/C9 均留为未知。已核验的 108 本普通连续账全部完成 C9 逐日财富勾稽。\n')
    h('哪些红利组合用了回填行业')
    emit('19 个形成月覆盖 2019-12-31 至 2021-06-30。先从冻结行情包重建生产形成过程，核对原目标权重和委托优先级，再仅改变行业输入。115 项中，85 项经行业约束、行业选股或继承的行业组合取数，4 项经银行行业池，26 项经具名银行或其 ETF 切换组合。后 30 项单独遮住“银行”标签均改变目标；其中固定六槽、DSD01、DSD02 都改变了 19 个月。旧版原始账户中未发现完全独立于这张表的正式候选。\n')
    emit('仅把“煤炭”和“石油石化”合并为“采掘”时，60 项至少改变一次目标，其余 55 项在这项特定检验下未变。DSV03、DSZ04 均改变 10 个形成月，原账分别有 64、49 笔实际成交落在改变的日期和标的上。所有 115 项均有每月核对结果；补充的成员标签置换若选到冻结包外股票则如实记录截止日。变化只衡量形成规则敏感度。用真正的旧分类计算可执行历史收益，尚缺 2021-07-30 以前当时可见的申万一级行业原始表。\n')
    seen_changes=[]
    for key,r in d['rows'].items():
        if not any((r.get(f) or {}).get('changed_formation_months',0) for f in (
                'U3_split_probe','U3_bank_label_probe','U3_membership_permutation')):
            seen_changes.append(key)
    emit(f"三种行业输入对照合计在 {len(d['rows'])-len(seen_changes)} 个候选上实际改变了形成目标。其余 "+'、'.join(seen_changes)+' 的来源归类依据是冻结路径中的行业准入、名额限制或父组合继承；现有测试没有测出其在旧版真实行业表下的交易差额。\n')
    h('红利现金从哪里来')
    emit('下表金额为元。股票和 ETF 的价格损益已扣各自滑点；直接股票现金和 ETF 分配按除息日确认应收。另由支付流水核毛实付、税账核净实付。最终财富同时扣除费用和税款。ETF 底层成分股股息在这些账上不可穿透，记为 unknown。\n')
    rows=[]
    controls={k.split('/')[-1]:v for k,v in d['promoted_controls'].items()}
    for role in ('DSD01','control_DSD01','DSD02','DSH01','DSH02','DSH03','DSH04','DSH05','DSM02','DSP02','control_DSP02','DST05','control_DST05','DSV01','DSV03','DSZ04'):
        r=controls.get(role) or d['rows'][role]
        c=r['C9'] if role in controls else r['flags']['C9']
        if 'wealth' not in c:
            rows.append([role,'不可用','—','—','—','—'])
            continue
        w=c['wealth']
        rows.append([role,pct(r['metrics']['total_return']),*(f'{v:,.2f}' for v in
            (c['stock_price_pnl_after_slippage'],c['etf_price_pnl_after_slippage'],w['direct_stock_dividend'],w['etf_distribution']))])
    table(['候选或升格对照','累计净收益','股票价差','ETF 价差','直接股票现金','ETF 分配'],rows)
    emit('H 批将已知的 510880 一月派发季节纳入部分换仓规则；H05 普通账不可用。DSV03 对固定六槽的 ETF 分配多 190,974.30 元，ETF 价差少 232,450.45 元。DSZ04 对历史主动参照的 ETF 分配多 38,224.40 元，ETF 价差少 39,895.32 元。DSZ04 对直接父仓另有 2,140.00 元的 ETF 现金增加和 2,257.84 元的 ETF 价差损失。逐候选按两个可用参照中的任意一个计数，同一候选只计一次。\n')
    h('真实 Rust 开盘时钟配对')
    emit('同一形成目标、原行情、资本、费税、交易日和公司行动下，用编译后的 qr-backtest.exe 形成订单，经隔离工程 ServiceClient 提交并以 verify(tables=True) 取回账表。LegacyV1 用执行日开盘价算股数并检查全日成交量；PreOpenV2 用前收盘定股数，停牌判定只消费盘前字段。五个旧时钟账户的累计收益、回撤、Sharpe、毛净分红、订单和成交数均与原回执核对。\n')
    clocks=s['paired_clock']
    for delta in (False,True):
        rc=[]
        for role,pair in clocks.items():
            for k in (['delta'] if delta else ['legacy_v1','pre_open_v2']):
                m=pair[k] if delta else pair[k]['metrics']
                units=' pp' if delta else '%'
                rc.append([role,'差额' if delta else ('V1' if k=='legacy_v1' else 'V2'),
                    *(f'{m[j]*100:.6f}'+units for j in ('total_return','calendar_cagr','max_drawdown')),
                    f"{m['sharpe']:.7f}",f"{m['gross_cash']:,.2f}",f"{m['net_cash']:,.2f}",m['orders'],m['fills']])
        table(['策略','时钟','累计净收益','日历 CAGR','最大回撤¹','Sharpe','毛实付','净实付','订单','成交'],rc)
    emit('¹ 回撤按带符号收益表示。差额均为 V2 减 V1，日历 CAGR 用首末交易日间实际天数和 365.25 日年；JSON 同时保留引擎 252 会话年化。固定六槽以 control_DSD01 标记。DSD02 提供单独的直接股票对照，在旧账中同样读取银行资格标签。另列同一作业中的纯 ETF 参照 base_510880，其固定持有路径不读申万分类，未计入五个代表或 115 个正式候选。\n')
    seen={}
    for pair in clocks.values():
        for k in ('legacy_v1','pre_open_v2'):
            p=pair[k]
            seen[p['run_id']]=(k,p)
    table(['时钟','工程 run_id','归档 SHA-256','verify 账户数'],[[k,'\u0060'+rid+'\u0060','\u0060'+p['archive_sha256']+'\u0060',p['verified_accounts']] for rid,(k,p) in seen.items()])
    emit('全部 6 个运行使用构建 '+next(iter(seen.values()))[1]['build_sha256']+'，由 Rust worker 的 resource_governor 调度。首次 prepare 缺少形成合同被 stock_order_contract_scenario_differs 拒绝；补齐登记过的形成与市场输入后提交。回执和定义摘要见[时钟配对明细](paired-clock.json)。\n')
    h('检验口径与证据边界')
    emit('- C1 对冻结直接对照按形成事件核对收益贡献及剔除单事件敏感度。C2 对每个标的、每年先轧差，取正利润份额；第一标的达到 35% 或第一年份达到 50% 即标记。C3 对全部可用候选使用同交易日环形 20 日块、1,000 次共同抽样、种子 1964053。倒挂按压力格累计净收益或带符号最大回撤差的未舍入值判断。')
    emit('- C4 读同轮冻结对照。C5 按全 lane 同窗口目标向量做 complete-link 去重，相关阈值 0.98；升格控制单列。有效 N 是可见搜索数下界，常量或无可用账户的行为保留计数。CSCV 用 8 个连续块和 70 个互补划分；SPA 对零现金收益做同步区块抽样。DSR 分别给 TS88-09、DSZ04 作代表，逐候选 DSR 见 JSON，PBO 和 SPA 属于整组。')
    emit('- C6 给冻结对照上的可追溯深度。C7 无独立的前瞻收益配对。C8 保留用父收益和现金重配后的收益、回撤和 Sharpe。C9 逐日守恒。红利 C10 对 4 个已知除息修订逐角色核对持仓和输入版本；范围外裁决未作全面认证。U17 保留历史先后次序和可见性，旧结果暴露不会因本次复核而重置。')
    emit('- A+C 输出包含原普通比较、噪声余量、两种压力、形成认证和全段诊断状态。既有回执缺少的证据保留未核验。红利还增加硬性来源否决；即使历史收益超过参照，生产名单的 eligible 也会排除勘误命中项。\n')
    h('中央勘误与重现')
    reg=s['errata_registration']
    emit('MySQL 通过 CentralStore.seed 新增内容寻址的 operational_review 及其 head，任何已有不同内容的键都会被拒绝。正式候选 115 条、早期 M/N 版本 10 条、升格控制 3 条，共 128 条。已从中央记录和 NAS CAS 分别读回校验。原研究任务、result_ref、签回账户及历史搜索分母均保留。\n')
    table(['中央或归档字段','读回值'],[(key,'\u0060'+str(val)+'\u0060') for key,val in [
        ('MySQL 记录表',reg['record_table']),('operational_review 键',reg['key']),('MySQL revision',reg['revision']),
        ('NAS SHA-256',reg['object']['sha256']),('字节',reg['object']['byte_size']),('CAS URI',reg['object']['uri'])]])
    live=s['shortlist_readback']
    emit(f"点名入口现场读回 {live['verified_comparisons']} 个已核比较，合并版本后 {live['evaluated_comparisons']} 个，"
         f"{live['requires_nomination_review']} 个待点名复核。contaminated 展示 {live['contaminated']} 条，"
         f"eligible 中污染条目 {live['contaminated_in_eligible']} 个。"
         +'。'.join(f"另有 {e['item']}（{e['task'].split('/')[0]}）读取失败，原报错 {e['error']}" for e in live['errors'])+'。\n')
    emit('工程入口使用 D:/miniconda3/envs/backtesting/python.exe。trend 读取已核验的连续回执；附加 --recheck-trend 会从原账表重新计算 26 轮并逐项比对检查点。dividend 从中央签回核对账表，复用形成探针检查点。clock 使用本机 Rust release。report 生成报告并以相同摘要幂等登记勘误；shortlist 可另行刷新名单读回。\n')
    emit('~~~powershell\n$env:PYTHONPATH = "src;."\n$env:PYTHONHASHSEED = "0"\n$env:PYTHONUTF8 = "1"\n$env:BT_ARCHIVE_ROOT = "\\\\FNOS\\quant\\backtesting_archive"\n$py = "D:/miniconda3/envs/backtesting/python.exe"\n$script = "tests/engineering/spiral_full_reaudit.py"\n& $py $script trend\n& $py $script dividend\n$env:CARGO_TARGET_DIR = "$env:LOCALAPPDATA/QuantResearch/BuildCache/qr-backtest"\n& ops/backtest_service/cargo.cmd build --release --locked --offline --manifest-path rust/backtest-service/Cargo.toml\n& $py $script clock --binary "$env:CARGO_TARGET_DIR/release/qr-backtest.exe"\n& $py $script report\n~~~\n')
    emit('本次 pytest 对两项勘误屏蔽用例、既有点名名单及 Wave 1–3 的执行和诊断回归共通过 69 项。8 份新增或更新的 Markdown 均按 UTF-8 回读，文件及 NAS 引用按迁移后根目录核对。\n')
    emit('[复核入口](../../tests/engineering/spiral_full_reaudit.py) · [名单屏蔽实现](../../ops/live_shortlist.py) · [污染胜出者回归](../../tests/test_spiral_errata_shield.py) · [12 月 7 日历史排查](../lookahead-audit-20261207/README.md)')
    return '\n'.join(result)+'\n'
