"""Generate the dynamic ETF round report from verified service books."""
from contextvars import ContextVar
from io import BytesIO
from hashlib import sha256
from pathlib import Path
import json

import numpy as np
import pandas as pd

from quant_research.core.evaluation import metrics
from quant_research.core.lookahead_diagnostics import c3_margin_and_stress
from quant_research.core.live_selection import nomination_decision_v2
from quant_research.continuity.account_summary import trend_pnl


def read(path):
    return json.loads(path.read_bytes())


def table(headers, rows):
    return '\n'.join('| '+' | '.join(str(x) for x in line)+' |' for line in
                     [headers, ['---']*len(headers), *rows])


_books = ContextVar('report_books', default=None)


def book(row, name):
    ref, = [t for t in row['tables'] if t['name'] == name + '.parquet']
    path = Path(ref['path'])
    stat = path.stat()
    if stat.st_size != ref['bytes']:
        raise ValueError(f"changed verified table {path}")
    key = path, stat.st_size, stat.st_mtime_ns, ref['sha256']
    cache = _books.get()
    if cache is not None and key in cache:
        return cache[key]
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError(f"changed verified table {path}")
    frame = pd.read_parquet(BytesIO(raw))
    if cache is not None:
        cache[key] = frame
    return frame


def account(receipt, role, scenario='normal'):
    row, = [a for a in receipt['accounts'] if a['role']==role and a['scenario']==scenario]
    return row


def daily(receipt, role, scenario):
    equity = book(account(receipt,role,scenario),'daily_equity')
    return pd.Series(equity.daily_return.values,index=pd.to_datetime(equity.trade_date))


def first_comparison(root, spec, cohort, grid, receipt):
    from .admit_research_orders import immutable
    role, peer = spec['candidate_ids'][0], spec['direct_controls'][0]
    evidence = {}
    for name in (role, peer):
        row = account(receipt,name)
        fills, pos, ledger = (book(row,k) for k in ('fills','positions','daily_account'))
        filled = fills.loc[fills.fill_quantity.ne(0)]
        position_value = pos.groupby('trade_date').market_value.sum().reindex(ledger.trade_date,fill_value=0)
        np.testing.assert_allclose(position_value,ledger.market_value,atol=1e-6,rtol=0)
        evidence[name] = dict(target_changes=len(grid[name]),orders=len(fills),fills=len(filled),
            held=sorted(pos.loc[pos.position_after.gt(0),'ts_code'].unique()),net=float(ledger.reported_nav.iloc[-1]-100000),
            first_fills=filled[['trade_date','formation_date','side','ts_code','fill_quantity']].head(8).astype(str).to_dict('records'))
    immutable(root/'first-comparison.json',dict(run_id=receipt['run_id'],cohort=cohort,arms=evidence))


def interval_attribution(receipt, grid, role, peer, step):
    """Assign marked daily PnL to grid intervals, beginning on the following session."""
    accounts = [account(receipt, name) for name in (role,peer)]
    ledgers = [book(a,'daily_account').set_index('trade_date') for a in accounts]
    fills = [book(a,'fills') for a in accounts]
    dates = ledgers[0].index
    gross, net = [], []
    for ledger, trades in zip(ledgers,fills,strict=True):
        change = ledger.reported_nav.diff().fillna(0.)
        net.append(change)
        gross.append(change + ledger.cost + trades.groupby('trade_date').slippage_cost.sum().reindex(dates,fill_value=0))
    if step == 1 and len(dates) > 1:
        days = [str(day) for day in dates[:-1]]
        states = []
        active, other = {}, {}
        for day in days:
            active, other = grid[role].get(day,active), grid[peer].get(day,other)
            states.append('挡开仓' if not active and other else '同持币' if not active
                          else '同目标' if active == other else '异目标')
        data = dict(day=days, state=states, sessions=1,
                    flat=ledgers[0].position_count.iloc[1:].eq(0).to_numpy(dtype=int),
                    control_flat=ledgers[1].position_count.iloc[1:].eq(0).to_numpy(dtype=int))
        for i, side in enumerate(('candidate', 'control')):
            for name, series in [('net', net[i]), ('gross', gross[i]), ('fee', ledgers[i].cost)]:
                data[side+'_'+name] = series.iloc[1:].fillna(0).to_numpy()
            data[side+'_cash'] = ledgers[i].cash_after.iloc[1:].to_numpy()
        return pd.DataFrame(data)
    rows = []
    active, other = {},{}
    for i in range(0,len(dates)-1,step):
        day = str(dates[i])
        active, other = grid[role].get(day,active), grid[peer].get(day,other)
        window = slice(i+1,i+step+1)
        rows.append(dict(day=day, state=('挡开仓' if not active and other else
            '同持币' if not active else '同目标' if active==other else '异目标'),
            sessions=len(dates[window]), flat=int(ledgers[0].position_count.iloc[window].eq(0).sum()),
            control_flat=int(ledgers[1].position_count.iloc[window].eq(0).sum()),
            candidate_gross=gross[0].iloc[window].sum(),control_gross=gross[1].iloc[window].sum(),
            candidate_net=net[0].iloc[window].sum(),control_net=net[1].iloc[window].sum(),
            candidate_fee=ledgers[0].cost.iloc[window].sum(),control_fee=ledgers[1].cost.iloc[window].sum(),
            candidate_cash=ledgers[0].cash_after.iloc[window].mean(),control_cash=ledgers[1].cash_after.iloc[window].mean()))
    return pd.DataFrame(rows)


def formation_details(spec, cohort, dates, grid, prices, eligible, receipt, original, intervals_for):
    gates, paths, stops = [], [], []
    for role,peer in zip(spec['candidate_ids'],spec['direct_controls'],strict=True):
        rule = spec['signals'][role]
        name = rule['mechanism']
        if name not in ('leader_noise_gate','persistent_leader_breadth','interval_sigma_exit','linear_path_leaders'):
            continue
        intervals = intervals_for(cohort, role, peer, rule['step'])
        if name=='interval_sigma_exit':
            trades = book(account(receipt,role),'fills')
            ledger = book(account(receipt,role),'daily_account')
            nav_dates = pd.DatetimeIndex(ledger.trade_date)
        active,other = {},{}
        for day,row in zip(dates[:-1:rule['step']],intervals.itertuples(),strict=True):
            old = active
            label = str(day.date())
            active,other = grid[role].get(label,active),grid[peer].get(label,other)
            if name=='persistent_leader_breadth':
                win = prices.loc[:day,eligible.loc[day]].tail(61)
                valid = (np.isfinite(win) & win.gt(0)).all()
                breadth = (win.iloc[-1,valid.to_numpy()]>win.iloc[0,valid.to_numpy()]).mean() if valid.any() else 0.
                gate = breadth>=rule['parameters']['b']
                gates.append([role,cohort,label,'开' if gate else '关',bool(other),row.sessions,row.flat,
                              row.candidate_gross,row.control_gross,row.candidate_net,row.control_net])
            if name=='leader_noise_gate':
                gates.append([role,cohort,label,'开' if active else ('关' if other else '无第一名'),bool(other),
                              row.sessions,row.flat,row.candidate_gross,row.control_gross,row.candidate_net,row.control_net])
            if name=='interval_sigma_exit' and old:
                s, = old
                if eligible.at[day,s]:
                    series = prices.loc[:day,s].tail(26)
                    pre = np.log(series.iloc[:-5]/series.iloc[:-5].shift()).std(ddof=0)
                    if series.gt(0).all() and pre>0 and np.log(series.tail(5).max()/series.iloc[-1])>=rule['parameters']['k']*pre:
                        if active:
                            raise ValueError('triggered interval has a funded target')
                        orders = trades[trades.formation_date.astype(str).eq(label)]
                        next_i = dates.get_loc(day)+rule['step']
                        next_day = str(dates[next_i].date()) if next_i<len(dates)-1 else None
                        blocked = orders.cancelled_quantity.abs().sum()
                        stops.append([cohort,label,s,row.sessions,row.flat,row.control_gross,
                                      int(orders.fill_quantity.ne(0).sum()),int(blocked),
                                      bool(grid[role].get(next_day,{})) if next_day else None,
                                      int(ledger.position_count.iloc[nav_dates.get_loc(day)])])
            if name=='linear_path_leaders':
                for arm,symbols in ((role,active),(peer,other)):
                    for symbol in symbols:
                        y = np.log(prices.loc[:day,symbol].tail(rule['parameters']['h']+1)).to_numpy()
                        paths.append([cohort,label,arm,symbol,y[-1]-y[0],np.corrcoef(np.arange(len(y)),y)[0,1]**2])
        if name=='persistent_leader_breadth':
            ancestor = rule['lineage'][0]['parent']
            if grid[peer] != original[ancestor]:
                raise ValueError('inherited direct control target grid differs')
    return gates,paths,stops


def divergence_contributions(receipt, role, peer, grid, step):
    """Read actual per-instrument net PnL and reverse actual fees/slippage on divergent intervals."""
    rows = []
    for arm in (role,peer):
        a = account(receipt,arm)
        tables = {name:book(a,name) for name in ('daily_account','fills','positions','corporate_actions','execution_contract')}
        pnl = trend_pnl(tables)
        dates = pd.DatetimeIndex(tables['daily_account'].trade_date)
        pnl.index = dates
        traded = tables['fills'].copy()
        traded['trade_date'] = pd.to_datetime(traded.trade_date)
        traded['friction'] = traded.cost+traded.slippage_cost
        costs = traded.pivot_table(index='trade_date',columns='ts_code',values='friction',aggfunc='sum')
        gross = pnl.add(costs.reindex(index=dates,columns=pnl.columns,fill_value=0).fillna(0),fill_value=0)
        own,other = {},{}
        for i in range(0,len(dates)-1,step):
            day = str(dates[i].date())
            own,other = grid[role].get(day,own),grid[peer].get(day,other)
            if own == other:
                continue
            window = slice(i+1,i+step+1)
            net_sum,gross_sum = pnl.iloc[window].sum(),gross.iloc[window].sum()
            for s in pnl.columns[(net_sum!=0)|(gross_sum!=0)]:
                rows.append([arm,day,s,s in own,s in other,float(net_sum[s]),float(gross_sum[s])])
    return rows


def secular_details(spec, cohort, dates, grids, price, eligible, factor, receipt, original, intervals_for):
    """Attribute observed held/skipped challenges and leader gates on each independent calendar."""
    from math import fsum
    from quant_research_signals.dynamic_etf_secular import alpha_scores
    rows = []
    for role,peer in zip(spec['candidate_ids'],spec['direct_controls'],strict=True):
        rule = spec['signals'][role]
        mechanism = rule['mechanism']
        if role+'-control' in spec.get('inherited_controls',{}):
            ancestor = spec['inherited_controls'][role+'-control'][-1]
            if grids[peer] != original[ancestor]:
                raise ValueError('inherited seat path differs from the prior funded cohort')
        intervals = intervals_for(cohort, role, peer, rule['step'])
        active, other = {}, {}
        for day, interval in zip(dates[:-1:rule['step']],intervals.itertuples(),strict=True):
            old = active
            label = str(day.date())
            active,other = grids[role].get(label,active),grids[peer].get(label,other)
            row = dict(cohort=cohort,role=role,day=label,prior=list(old),chosen=list(active),peer=list(other),
                       candidate_gross=interval.candidate_gross,control_gross=interval.control_gross,
                       candidate_net=interval.candidate_net,control_net=interval.control_net)
            window = price.loc[:day]
            if mechanism == 'anonymous_alpha_leader':
                cols = sorted(set(active)|set(other))
                w = rule['parameters']['w']
                tails = window[cols].tail(w+1)
                x = factor.loc[tails.index[1:]].to_numpy()
                scores = alpha_scores(tails,factor,w)
                row['alpha_w'] = scores.to_dict()
                if cols:
                    centered = x-fsum(x)/w
                    sxx = fsum(centered*centered)
                    y = np.log(tails/tails.shift()).iloc[1:]
                    row['beta'] = {k:fsum(centered*(v-fsum(v)/w))/sxx for k,v in y.items()}
            elif mechanism == 'long_high_nearness':
                tails = window.loc[:,eligible.loc[day]].tail(rule['parameters']['w'])
                valid = (np.isfinite(tails)&tails.gt(0)).all()
                highs = tails.loc[:,valid & tails.iloc[-1].eq(tails.max())]
                row['exact_high_count'] = len(highs.columns)
                row['distinct_secondary_scores'] = int(np.log(highs.iloc[-1]/highs.iloc[0]).nunique())
                row['selected_highs'] = sum(s in highs for s in active)
            elif mechanism == 'switch_advantage' and old:
                symbol, = old
                marks = window[symbol].tail(121).iloc[::40]
                valid = window[symbol].tail(121)
                if eligible.at[day,symbol] and valid.gt(0).all() and np.isfinite(valid).all() and marks.diff().iloc[1:].gt(0).all():
                    row['anonymous_no_champion_hold'] = bool(not other and active == old)
                    if other and other != old:
                        winner, = other
                        legs = window[[winner,symbol]].tail(121).iloc[::40]
                        scores = np.log(legs/legs.shift()).iloc[1:].mean()
                        row['challenger_advantage'] = 3*(scores[winner]-scores[symbol])
                        row['rejected'] = active == old
            elif mechanism == 'own_trend_line' and other:
                winner, = other
                row['leader_price'] = window[winner].iloc[-1]
                row['leader_sma'] = fsum(window[winner].tail(rule['parameters']['w']))/rule['parameters']['w']
                row['veto'] = not active
            elif mechanism == 'daily_channel_exit' and old:
                s, = old
                w = rule['parameters']['w']
                channel = window[s].tail(w+1)
                if not eligible.at[day,s]:
                    reason = 'left_pool'
                elif not (channel.gt(0) & np.isfinite(channel)).all():
                    reason = 'missing'
                elif channel.iloc[-1] < channel.iloc[:-1].min():
                    reason = 'break'
                else:
                    reason = 'hold'
                row['channel_event'] = reason
            elif mechanism == 'positive_blocks' and other:
                s, = other
                h = rule['parameters']['h']
                marks = window[s].tail(3*h+1).iloc[::h]
                row['control_blocks'] = np.log(marks/marks.shift()).iloc[1:].tolist()
            elif mechanism == 'quadratic_leader':
                from quant_research_signals.dynamic_etf_event_regime import curvature
                row['selected_curvature'] = curvature(window.tail(rule['parameters']['w']+1)[list(active)]).to_dict()
            elif mechanism == 'gain_share_leader':
                from quant_research_signals.dynamic_etf_event_regime import gain_share
                scores = gain_share(window.tail(rule['parameters']['w']+1).loc[:,eligible.loc[day]])
                row['full_score_count'] = int(scores.eq(1).sum())
                row['chosen_share'] = scores[list(active)].to_dict()
            elif mechanism == 'decorrelated_pair':
                row['single_seat'] = len(active)==1
                if len(active)==2:
                    pair = window[list(active)].tail(21)
                    row['selected_correlation'] = float(np.log(pair/pair.shift()).iloc[1:].corr().iloc[0,1])
            rows.append(row)
    return rows


def _audit_prefix_group(spec, root, panels, grids):
    """Reconstruct every scheduled role from the physically truncated, full-width panel."""
    from quant_research_signal_runtime.dynamic_etf_round import _formation, registered_signals, signal_panels
    functions = registered_signals(spec)
    calendar = panels['price'].index
    counts = {}
    for cohort, targets in grids.items():
        dates = pd.to_datetime(read(root/'studies'/(cohort+'-market.json'))['sessions'])
        counts[cohort] = {}
        for role,peer in zip(spec['candidate_ids'],spec['direct_controls'],strict=True):
            rule = spec['signals'][role]
            keys = {'eligible','price', *signal_panels(rule, functions[role])}
            for arm, control in ((role,False),(peer,True)):
                prior = frozenset()
                observed = {}
                count = 0
                for day in dates[:-1:rule['step']]:
                    pos = calendar.get_loc(day)
                    frames = {k:panels[k].iloc[pos-rule['lookback']:pos+1]
                              for k in keys}
                    seats = _formation(frames,rule['lookback'],rule,functions[role],prior,control,truncated=True)
                    if seats!=prior or not rule.get('changes_only'):
                        observed[str(day.date())] = dict.fromkeys(sorted(seats),1/len(seats)) if seats else {}
                    prior = seats
                    count += 1
                if observed != targets[arm]:
                    raise ValueError(f'physical prefix grid differs for {cohort}/{arm}')
                counts[cohort][arm] = count
    return counts


def audit_secular_prefixes(spec, root, panels, grids, *, workers=2):
    from concurrent.futures import ProcessPoolExecutor
    from quant_research_signal_runtime.dynamic_etf_round import registered_signals, signal_panels
    functions = registered_signals(spec)
    roles = spec['candidate_ids'] + spec['direct_controls']
    active = {c:{role:g[role] for role in roles} for c,g in grids.items()}
    keys = {'eligible','price'}.union(*(signal_panels(rule, functions[r]) for r,rule in spec['signals'].items()))
    frames = {k:panels[k] for k in keys}
    if workers == 1:
        return _audit_prefix_group(spec, root, frames, active)
    partitions = [{} for _ in range(workers)]
    sizes = [0] * workers
    for c in sorted(active, key=lambda c:sum(len(g) for g in active[c].values()), reverse=True):
        i = sizes.index(min(sizes))
        partitions[i][c] = active[c]
        sizes[i] += sum(len(g) for g in active[c].values()) + 1
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(_audit_prefix_group, spec, root, frames, part) for part in partitions if part]
        counts = {k:v for job in jobs for k,v in job.result().items()}
    return {c:counts[c] for c in grids}


def secular_review(root, spec, results, grades, early_bases, live, details, receipts, report_dir=None):
    continuous, early = 'continuous_2020','early_2015_2019'
    evidence = []
    verdicts = []
    economics = []
    for role,peer in zip(spec['candidate_ids'],spec['direct_controls'],strict=True):
        rule = spec['signals'][role]
        books = results[continuous]
        a,b = (books[r+'/normal'] for r in (role,peer))
        first = results[early][role+'/normal']
        _,_,theory,theory_ann,actual,actual_ann,_ = next(row for row in early_bases
                if row[:2]==[early,rule['step']])
        annual = [results[c][role+'/normal'] for c in spec['periods'] if c.startswith('cash_start')]
        weighted = np.average([r['session_annual'] for r in annual],weights=[r['sessions'] for r in annual])
        flags = grades[role]['flags']
        c1,c2,c3 = (flags[k] for k in ('C1','C2','C3'))
        costs = [books[role+'/'+s]['calendar_cagr'] for s in ('cost','delay')]
        stress_diff = [books[role+'/'+s]['total_return']-books[peer+'/'+s]['total_return'] for s in ('cost','delay')]
        checks = dict(continuous=a['calendar_cagr']>=.30,annual=weighted>=.30,cost=costs[0]>=.25,
               delay=costs[1]>=.25,cost_vs_control=stress_diff[0]>=0,delay_vs_control=stress_diff[1]>=0,
               c3=c3['unrounded_return_margin']>c3['bootstrap_se'],early_positive=first['calendar_cagr']>=0,
               early_vs_theory=first['total_return']>theory and first['calendar_cagr']>theory_ann,
               early_vs_funded=first['total_return']>actual and first['calendar_cagr']>actual_ann,
               neighborhood=(c1.get('neighbor_mean') or 0)>=.25,loo=c1.get('service_loo_excess') is not None
                   and c1['status']!='flagged' and c1['service_loo_excess']>0)
        group = pd.DataFrame([row for row in details if row['role']==role and row['cohort']==continuous])
        diverged = group.apply(lambda row:set(row.chosen)!=set(row.peer),axis=1)
        div = group.loc[diverged]
        net = a['last_nav']-b['last_nav']
        saved = b['fees']+b['slippage']-a['fees']-a['slippage']
        positions = book(account(receipts[continuous],role),'positions')
        dates = pd.DatetimeIndex(book(account(receipts[continuous],role),'daily_account').trade_date)
        durations = []
        for _, held in positions.loc[positions.position_after.gt(0)].groupby('ts_code'):
            ix = np.sort(dates.get_indexer(pd.to_datetime(held.trade_date)))
            durations.extend(len(part) for part in np.split(ix,np.where(np.diff(ix)>1)[0]+1))
        economics.append([role,len(div),len(group),div.candidate_gross.sum(),div.control_gross.sum(),
                          div.candidate_net.sum(),div.control_net.sum(),net-saved,saved,net,
                          a['gross_two_way_turnover_per_calendar_year'],b['gross_two_way_turnover_per_calendar_year'],
                          float(np.median(durations)) if durations else None])
        verdicts.append([role,*[k for k,v in checks.items() if not v]])
        omitted = {}
        for variant,value in c2.get('service_results',{}).items():
            from quant_research_signal_runtime.dynamic_etf_round import account_results
            receipt = read(root/'supplements/single_asset_exclusion/verified.json')
            if receipt['run_id']!=value['run_id'] or receipt['artifact']!=value['artifact']:
                raise ValueError('exclusion measurement differs from the supplemental receipt')
            metrics_after = account_results(dict(accounts=[account(receipt,variant)]), table_reader=book)[variant,'normal'][0]
            omitted[variant] = dict(value,total_return=metrics_after['total_return'],concentration=metrics_after['C2'])
        evidence.append(dict(role=role,continuous=a['calendar_cagr'],annual_weighted=float(weighted),
              cost=costs[0],delay=costs[1],cost_margin=stress_diff[0],delay_margin=stress_diff[1],
              early=first['calendar_cagr'],early_total=first['total_return'],early_theory=theory_ann,
              early_funded=actual_ann,margin=c3['unrounded_return_margin'],se=c3['bootstrap_se'],
              turnover=a['gross_two_way_turnover_per_calendar_year'],w2=c1.get('service_results',{}),
              c2_share=c2['top_asset_share'],c2=omitted,
              economic_checks={k:bool(v) for k,v in checks.items()},scheme_c=False,
              u14_native_formation='unverified',nominations={r[1]:bool(r[-2]) for r in live if r[0]==role}))
    report = report_dir if report_dir is not None else Path('reports')/root.name
    (report/'scorecard.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    return ['## 方案 C 与机制增量',
            f'形成代码按批准的匿名规则产生目标，默认 four-lane-rust-{receipts[continuous]["build_sha256"][:12]} 服务独立出账。主账户和补测的运行编号、SHA-256 见服务回执表。方案 C 的前瞻预承诺须在全部经济门、数据门与赢家原生重形成认证齐备后由 Root 处理。',
            table(['候选','未通过或缺证的方案 C 经济项'],[[r,', '.join(gates) or '经济项须交 Root 逐门复核'] for r,*gates in verdicts]),
            table(['候选','异选格','总格','异选候选毛利','异选对照毛利','异选候选净利','异选对照净利',
                   '全段毛利差','全段节省摩擦','全段净利差','候选年双边换手','对照年双边换手','实际连续持仓会话中位数'],economics),
            '每日实有股数按证券划分连续持仓段，含截至期末仍持有的区段。[未舍入判定与补测](scorecard.json) · [逐格席位、截距、挑战与否决证据](formation-details.json)',
            '## 防前视证据与适用范围',
            'U1 和 U10 在合成样例核对未来扰动、历史退池与匿名因子的敏感性。U2 在原始行情准备阶段抽取 50 个代表日复核合格池，另对实际候选及对照的每个形成格物理截断全宽面板，从空 prior 起逐格比对已冻结权重。[各周期逐臂次数](all-prefixes.json)。U3 和 U4 按生命周期与逐日合格面板形成，历史名册缺逐日独立版本见证。U5 由默认服务按盘前定量并在可执行开盘成交。U6、U7 在各周期逐格重命名反列序及平移 863 日。U8 核对现金、应收、成交、持仓与 NAV，U9 读取独立压力账户原值，U11 使用境内场内含息收盘。U12 见分歧与按规则触发的留一，U13 见 C8。U14 的 Python 冻结目标及 Rust 订单重建已有回执，赢家公式仍缺 Rust 原生重形成认证。U15 的同源例外与实际交集见 C10 及异常清单。U16 谱系按关口 1 冻结，U17 检索与多重试验限制见 C5。']

def report_panels(panel_root, spec, panels):
    if panels is None:
        names = ['price', 'eligible', 'open', 'close']
        if any(rule.get('market_factor') for rule in spec['signals'].values()):
            names.append('amount')
        panels = {name: pd.read_parquet(panel_root/(name+'.parquet')) for name in names}
    return panels


def write_report(root, spec, panels=None, *, report_dir=None):
    token = _books.set({})
    try:
        return _write_report(root, spec, panels, report_dir)
    finally:
        _books.reset(token)


def _write_report(root, spec, panels, report_dir):
    from importlib import import_module
    # The same admitted source exceptions and theoretical index were established with the source packet.
    source_root = Path(next(iter(spec['incumbents'].values()))['receipt']['path'])
    source_root = next(p for p in source_root.parents if p.parent.name=='research-sessions')
    library = 'tools.research.'+source_root.name
    checks = import_module(library+'.account_checks')
    exposure = checks.exposure_keys(source_root, panels["eligible"] if panels is not None else None,
                                   spec["source_sha256"])
    passive_index = import_module(library+'.passive_index').index
    cont,early = 'continuous_2020','early_2015_2019'
    roles = spec['candidate_ids']
    annual = sorted(c for c in spec['periods'] if c.startswith('cash_start_'))
    receipts,results,grids = {},{},{}
    arches = []
    for cohort in spec['periods']:
        q = read(root/'service'/cohort/'verified.json')
        from .dynamic_etf_round import comparison_books
        q = comparison_books(root/'service'/cohort, q)
        receipts[cohort] = q
        results[cohort] = checks.measure(q, source_root, table_reader=book, exposure=exposure, direct_comparisons=False)['metrics']
        grids[cohort] = read(root/'studies'/(cohort+'-grid.json'))
        arches.append([cohort,q['verified_accounts'],q['run_id'],q['artifact']['sha256']])
        if 'passive_reference' in q:
            prior = q['passive_reference']
            arches.append([cohort+' (passive)', 3*len(prior['roles']), prior['run_id'], prior['artifact']['sha256']])
    grades = read(root/'diagnostics.json')
    for path in sorted((root/'supplements').glob('*/verified.json')):
        q = read(path)
        arches.append([path.parent.name,q['verified_accounts'],q['run_id'],q['artifact']['sha256']])
    def m(cohort,role,sc='normal'):
        return results[cohort][role+'/'+sc]
    report = report_dir if report_dir is not None else Path('reports')/root.name
    report.mkdir(parents=True,exist_ok=True)
    if spec.get('full_prefix_count'):
        volume = []
        for c,receipt in receipts.items():
            for a in receipt['accounts']:
                if a['role'] in ('Passive-Full-Equal-1','Passive-Top20-Liq-1'):
                    tables = {t['name']:t for t in a['tables']}
                    volume.append(dict(cohort=c,role=a['role'],scenario=a['scenario'],
                        tables={n:dict(bytes=t['bytes'],rows=len(book(a, Path(n).stem)))
                            for n,t in tables.items() if n in ('fills.parquet','decisions.parquet','positions.parquet','daily_account.parquet','daily_equity.parquet')}))
        (report/'daily-passive-volume.json').write_text(json.dumps(volume,indent=1),encoding='utf8')
        (report/'all-prefixes.json').write_bytes((root/'all-prefixes.json').read_bytes())
    scores,friction,flags,variants,attribution,yearly,comparisons,live,limits = [],[],[],[],[],[],[],[],[]
    contribution_rows = []
    incumbents = {}
    from functools import lru_cache
    @lru_cache(maxsize=None)
    def intervals_for(cohort, role, peer, step):
        return interval_attribution(receipts[cohort], grids[cohort], role, peer, step)

    for c,entry in spec['incumbents'].items():
        path = Path(entry['receipt']['path'])
        if sha256(path.read_bytes()).hexdigest()!=entry['receipt']['sha256']:
            raise ValueError('incumbent receipt changed')
        q = read(path)
        if q['run_id']!=entry['run_id'] or q['artifact']!=entry['archive']:
            raise ValueError('incumbent service identity differs')
        incumbents[c] = {name:{s:daily(q,name,s) for s in ('normal','cost','delay')} for name in ('family_mix','t43')}
    incumbent_years = []
    for role,peer in zip(roles,spec['direct_controls'],strict=True):
        z,p = m(cont,role),m(cont,peer)
        f = grades[role]['flags']
        avg = np.average([m(c,role)['session_annual'] for c in annual],weights=[m(c,role)['sessions'] for c in annual])
        ledger = book(account(receipts[cont],role),'daily_account')
        scores.append([role,z['calendar_cagr'],avg,m(cont,role,'cost')['calendar_cagr'],m(cont,role,'delay')['calendar_cagr'],
                       z['total_return'],p['calendar_cagr'],p['total_return'],f['C3']['unrounded_return_margin'],
                       f['C3']['bootstrap_se'],z['max_drawdown'],m(early,role)['calendar_cagr']])
        friction.append([role,z['mean_gross_exposure'],ledger.position_count.eq(0).mean(),z['gross_two_way_turnover_per_calendar_year'],
                         z['fees'],z['slippage'],z['last_nav']-100000+z['fees']+z['slippage'],
                         z['session_annual'],z['volatility'],z['sharpe']])
        flags.append([role,*[f[f'C{i}']['status'] for i in range(1,11)],f['C6']['patch_depth']])
        variants.append([role,f['C1']['trigger_count'],f['C2']['top_asset_share'],f['C2']['top_year_share'],f['C2']['hhi'],
                         f['C1'].get('neighbor_mean'),f['C1'].get('service_loo_excess'),
                         json.dumps({**f['C1'].get('service_results',{}),**f['C2'].get('service_results',{})},ensure_ascii=False)])
        step = spec['signals'][role]['step']
        for c in (spec['periods'] if 'inherited_controls' in spec or spec.get('full_prefix_count') else (cont,early)):
            if spec['signals'][role]['mechanism'] in ('strong_entry_balance_hold','linear_path_leaders'):
                contribution_rows.extend([c,*v] for v in divergence_contributions(receipts[c],role,peer,grids[c],step))
            rows = intervals_for(c,role,peer,step)
            for group,frame in rows.groupby('state'):
                cp = frame.control_gross
                attribution.append([role,c,group,len(frame),frame.sessions.sum(),frame.flat.sum()/frame.sessions.sum(),
                                    frame.candidate_gross.sum(),cp.sum(),cp.clip(upper=0).sum(),cp.clip(lower=0).sum(),
                                    frame.candidate_net.sum(),frame.control_net.sum(),frame.candidate_fee.sum(),frame.control_fee.sum(),
                                    np.average(frame.candidate_cash,weights=frame.sessions),np.average(frame.control_cash,weights=frame.sessions)])
        for c in spec['periods']:
            z,p = m(c,role),m(c,peer)
            for sc in ('normal','cost','delay'):
                a,b = m(c,role,sc),m(c,peer,sc)
                yearly.append([role,c,sc,a['sessions'],a['total_return'],a['session_annual'],a['calendar_cagr'],a['max_drawdown'],
                               b['total_return'],b['calendar_cagr'],a['total_return']-b['total_return']])
                for key,v in a['exceptions'].items():
                    if v['held'] or v['filled']:
                        limits.append([role,c,sc,key,v])
        cr = {s:daily(receipts[cont],role,s) for s in ('normal','cost','delay')}
        for name in ('family_mix','t43'):
            for c in annual:
                row = [role,c,name]
                for s in cr:
                    base_daily = incumbents[c][name][s]
                    if not base_daily.index.equals(daily(receipts[c],role,s).index):
                        raise ValueError('annual incumbent calendar differs')
                    row.append(m(c,role,s)['total_return']-metrics(base_daily)['total_return'])
                incumbent_years.append(row)
            base = incumbents[cont][name]
            stresses = {key:dict(candidate=metrics(cr[s]),control=metrics(base[s])) for s,key in [('cost','cost_2x'),('delay','delay_1d')]}
            c3 = c3_margin_and_stress(cr['normal'],base['normal'],**stresses)
            a,b = metrics(cr['normal']),metrics(base['normal'])
            dec = nomination_decision_v2(a,b,diagnostics_2020=dict(grades[role],flags=dict(f,C3=c3)),receipt=receipts[cont])
            live.append([role,name,a['total_return'],b['total_return'],a['max_drawdown'],b['max_drawdown'],c3['bootstrap_se'],
                         dec['qualified'],', '.join(dec['reasons'])])
    panels = report_panels(source_root/'phase2b-formation', spec, panels)
    price, eligible = panels['price'], panels['eligible']
    opening = panels['open'] * (price / panels['close'])
    secular_rows = []
    factor = None
    if any(r.get('market_factor') == 'anonymous_equal_weight' for r in spec['signals'].values()):
        from quant_research_signals.dynamic_etf_secular import anonymous_market
        factor = anonymous_market(price, eligible)
        counts = audit_secular_prefixes(spec,root,panels,grids)
        (report/'all-prefixes.json').write_text(json.dumps(counts,indent=2),encoding='utf8')
        del panels
    gate_rows,path_rows,stop_rows = [],[],[]
    ancestor_root = None
    if 'inherited_grid_source' in spec:
        ancestor_root = Path(spec['inherited_grid_source'])
    else:
        historical_ref = read(root/'historical-search.json').get('prior_protocol_ref')
        if historical_ref:
            ancestor_root, = [p.parent for p in root.parent.glob('*/protocol-freeze.json')
                              if sha256(p.read_bytes()).hexdigest()==historical_ref['sha256']]
    for c in spec['periods'] if ancestor_root is not None else ():
        original = read(ancestor_root/'studies'/(c+'-grid.json'))
        dates = pd.DatetimeIndex(read(root/'studies'/(c+'-market.json'))['sessions'])
        details = formation_details(spec,c,dates,grids[c],price,eligible,receipts[c],original,intervals_for)
        if spec.get('full_prefix_count') or (spec.get('inherited_controls') and factor is not None):
            secular_rows.extend(secular_details(spec,c,dates,grids[c],price,eligible,factor,receipts[c],original,intervals_for))
        gate_rows.extend(details[0])
        path_rows.extend(details[1])
        stop_rows.extend(details[2])
    if secular_rows:
        (report/'formation-details.json').write_text(json.dumps(secular_rows,ensure_ascii=False,allow_nan=False),encoding='utf8')
    gate_summary = []
    if gate_rows:
        df = pd.DataFrame(gate_rows,columns=['role','cohort','day','gate','leader','sessions','flat','gross','peer_gross','net','peer_net'])
        for (r,c,g),x in df[df.cohort.isin([cont,early])].groupby(['role','cohort','gate']):
            gate_summary.append([r,c,g,len(x),int(x.leader.sum()),x.flat.sum()/x.sessions.sum(),x.peer_gross.clip(upper=0).sum(),
                                 x.peer_gross.clip(lower=0).sum(),x.peer_gross.sum(),x.gross.sum(),x.net.sum()-x.peer_net.sum()])
        (report/'formation-details.json').write_text(json.dumps(dict(
            gate_fields=list(df.columns),gate_rows=gate_rows,path_fields=['cohort','date','arm','symbol','log_return','r_squared'],
            paths=path_rows,stop_fields=['cohort','date','symbol','sessions','flat_sessions','control_gross','filled_orders',
                                        'cancelled_shares','next_grid_reentry','positions_at_signal_close'],stops=stop_rows,
            divergent_instrument_fields=['cohort','arm','date','symbol','in_candidate','in_control','net','gross'],
            divergent_instruments=contribution_rows),
            ensure_ascii=False,allow_nan=False),encoding='utf8')
    for c in (early,cont):
        dates = pd.DatetimeIndex(read(root/'studies'/(c+'-market.json'))['sessions'])
        for step in spec['grids']:
            base = 'Passive-Full-Equal-'+str(step)
            theory = passive_index(price.loc[dates],opening.loc[dates],grids[c][base])
            comparisons.append([c,step,theory['index_total_return'],theory['calendar_cagr'],m(c,base)['total_return'],
                                m(c,base)['calendar_cagr'],m(c,'Passive-Top20-Liq-'+str(step))['calendar_cagr']])
    (report/'source-intersections.json').write_text(json.dumps(limits,ensure_ascii=False,indent=1),encoding='utf8')
    (report/'diagnostics.json').write_bytes((root/'diagnostics.json').read_bytes())
    paragraphs = [f"# {spec['round_id']} 动态 ETF 趋势研究",f"中央任务 `{root.name}`。每个普通、成本和延迟账户均从 100,000 元现金独立起账。收益及仓位均以小数表示。",
                  '## 连续账户与独立周期',table(['候选','日历 CAGR','七年会话加权年化','双成本 CAGR','延迟 CAGR','累计','对照 CAGR','对照累计','累计差','C3 SE','回撤','早段 CAGR'],scores),
                  table(['候选','平均持仓率','空仓会话占比','年双边换手','佣金','滑点','原股数去摩擦毛利','252年化','年波动','夏普'],friction),
                  '## 服务回执',table(['周期或诊断','户数','run_id','归档 SHA-256'],arches),
                  '## 形成门与对照损益',
                  '按形成收盘的目标和直接对照分组。从下一交易日收盘至本格末日收盘，逐日计入当日净值变动并加回佣金及滑点。交界首日包含上一收盘至执行开盘的隔夜损益。正负项按每个完整或截止日截断的形成区间汇总，金额按各户实有股数计算。',
                  table(['候选','周期','门状态','格数','有对照领涨者','实际空仓率','对照亏损区间合计','对照上涨区间合计','对照毛利','候选毛利','净利差额'],gate_summary),
                  table(['候选','周期','目标状态','格数','会话','实际空仓占比','候选毛利','对照毛利','对照负区间','对照正区间','候选净利','对照净利','候选佣金','对照佣金','候选均现金','对照均现金'],attribution),
                  '## 同格被动基准',table(['周期','步长','理论累计','理论 CAGR','全池实账累计','全池实账 CAGR','前二十实账 CAGR'],comparisons),
                  '## C1–C10 与 W2',table(['候选',*[f'C{i}' for i in range(1,11)],'定向深度'],flags),
                  table(['候选','分歧事件','最大单标占比','最大年度占比','HHI','邻域均值','留一累计差','服务补测'],variants),
                  f"C5 搜索分母 {spec['effective_search_count']}，A7 冻结 {len(spec['prior_results_visible'])} 条可见回执。九周期通过 U6、U7，U2 截断抽取 {sum(map(len,read(root/'prefixes.json').values()))} 个代表日。C5 的 DSR、PBO 与 SPA 原值见 [诊断原件](diagnostics.json)。早段限价采用前收 ±10% 代理，历史目录缺少当时的独立版本见证。[异常键与实际持仓成交交集](source-intersections.json)",
                  '## 实盘 A+C',table(['候选','部署','候选累计','部署累计','候选回撤','部署回撤','C3 SE','点名资格','原因'],live),
                  table(['部署周期','原服务运行','原归档 SHA-256'],[[c,v['run_id'],v['archive']['sha256']] for c,v in spec['incumbents'].items()]),
                  table(['候选','独立年度','部署','普通累计差','双成本差','延迟差'],incumbent_years),
                  '## 各独立账户与直接对照',table(['候选','周期','情景','会话','累计','252年化','日历 CAGR','回撤','对照累计','对照日历 CAGR','累计净差'],yearly)]
    if secular_rows:
        paragraphs.extend(secular_review(root,spec,results,grades,comparisons,live,secular_rows,receipts,report_dir=report))
    (report/'README.md').write_text('\n\n'.join(paragraphs)+'\n',encoding='utf8')
