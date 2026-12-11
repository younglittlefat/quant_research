"""Reconcile signed C2 accounts, explain each restart episode and lock V1 top three."""
import argparse
from datetime import datetime, timezone
import json
import time

import numpy as np
import pandas as pd

from v1_accounts import (V1, REPORT, OUT, ACTIVE, SCENARIOS, ServiceClient, store_for,
                         daily_release, load, checked, archive, source_cell, encoded, HELPER)
from review_accounts import read_source, compare, clean
from quant_research.adapters.readback import FrozenReadback


def sources(matrix,stream):
    result={x['scenario']:x['source'] for x in matrix['reused_cells'] if x['stream']==stream}
    if stream in ACTIVE or stream=='base':
        item,=[p for p in matrix['new_plans'] if p['stream']==stream]
        from pathlib import Path
        receipt=load(Path(item['spec_path']).parent/'receipt.json')
        for a in receipt['accounts']:
            # Retain original normal Base as matched comparison; added support normal is parity evidence.
            result.setdefault(a['scenario'],source_cell(receipt,a))
    assert set(result)==set(SCENARIOS)
    return result


def books_for(reader,cache,source):
    receipt=cache[source['run_id']][0]
    account,=[a for a in receipt['accounts'] if a['computation_id']==source['computation_id']]
    tables={t['name']:t for t in account['tables']}
    return {name:reader.local_table(tables[name+'.parquet']).to_pandas(use_threads=False) for name in HELPER.LEDGERS}


def restart_review(candidate,parent,cbook,pbook,trace,parent_trace,days,lag):
    """Descriptive real-account gaps; no counterfactual P&L is presented as a service account."""
    cal=pd.to_datetime(days); daylist=list(days)
    exit_rows=[r for r in parent_trace if r['parent_exit']]
    events=list({r['day'] for r in parent_trace}); events.sort()
    corders=cbook['order_ledger']; porders=pbook['order_ledger']
    cpnl=HELPER.account_pnl(cbook); cpnl['trade_date']=pd.to_datetime(cpnl.trade_date)
    cd,pdly=candidate['_daily'],parent['_daily']
    parent_pnl=pdly.nav_cny.diff().fillna(pdly.nav_cny.iloc[0]-50000)
    rows=[]
    def execute_day(day):
        idx=daylist.index(day)+lag
        return cal[idx] if idx<len(cal) else None
    def first_buy(orders,start,end):
        if start is None: return None
        found=orders.loc[(orders.trade_date>=start)&(orders.trade_date<end)&orders.filled_shares.gt(0)]
        return None if found.empty else found.sort_values(['trade_date','ts_code']).iloc[0]
    for i,e in enumerate(exit_rows):
        following=exit_rows[i+1]['day'] if i+1<len(exit_rows) else None
        end=execute_day(following) if following else cal[-1]+pd.Timedelta(days=1)
        ptr=[r for r in parent_trace if r['episode']==e['episode']]
        ctr=[r for r in trace if r['episode']==e['episode']]
        pre=next((r for r in ptr if r['parent_reopening']),None)
        cre=next((r for r in ctr if r['admitted']),None)
        pb=first_buy(porders,execute_day(pre['day']) if pre else None,end)
        cb=first_buy(corders,execute_day(cre['day']) if cre else None,end)
        gap_start=pb.trade_date if pb is not None else None
        gap_end=cb.trade_date if cb is not None else end
        # Full-day cash requires both prior and current close positions to be empty.
        take=(cd.position_count.eq(0)&cd.position_count.shift(fill_value=0).eq(0)&pdly.position_count.gt(0))
        if gap_start is None: take[:]=False
        else: take &= (cd.index>=gap_start)&(cd.index<gap_end)
        gap=float(parent_pnl[take].sum())
        restarted_loss=None; false_restart=None; false_end=None; clean_start=None; actual_symbol=None
        if cb is not None and cre is not None:
            actual_symbol=str(cb.ts_code)
            idx=cal.get_loc(cb.trade_date)
            clean_start=bool(idx==0 or cd.position_count.iloc[idx-1]==0)
            next_day=next((d for d in events if d>cre['day']),None)
            false_end=min(pd.Timestamp(next_day) if next_day else cal[-1],pd.Timestamp(following) if following else cal[-1])
            selected=cpnl.loc[(cpnl.trade_date>=cb.trade_date)&(cpnl.trade_date<=false_end)&cpnl.ts_code.eq(actual_symbol)]
            restarted_loss=float(selected.pnl_contribution_cny.sum())
            false_restart=bool(restarted_loss<0)
        rows.append(dict(episode=e['episode'],exit_formation=e['day'],last_pre_exit_leader=e['last_pre_exit_leader'],
            next_exit_formation=following,parent_restart_formation=pre['day'] if pre else None,
            parent_first_restart_branch=pre['branch'] if pre else None,
            candidate_restart_formation=cre['day'] if cre else None,candidate_restart_branch=cre['branch'] if cre else None,
            parent_first_buy=str(pb.trade_date.date()) if pb is not None else None,
            candidate_first_buy=str(cb.trade_date.date()) if cb is not None else None,
            candidate_actual_first_buy_symbol=actual_symbol,
            candidate_target_restart_symbol=cre['parent_leader'] if cre else None,
            actual_symbol_matches_restart_target=(actual_symbol==cre['parent_leader']) if cb is not None and cre else None,
            gap_full_cash_sessions=int(take.sum()),parent_net_pnl_while_candidate_cash_cny=gap,
            missed_positive_net_rebound_cny=max(gap,0.),avoided_net_loss_cny=max(-gap,0.),
            restart_to_next_formation_instrument_net_pnl_cny=restarted_loss,false_restart=false_restart,
            restart_measurement_end=str(false_end.date()) if false_end is not None else None,
            clean_cash_restart=clean_start,tail_censored=following is None))
    return dict(episodes=rows,episode_count=len(rows),
        actual_candidate_restarts=sum(r['candidate_first_buy'] is not None for r in rows),
        not_restarted_episodes=sum(r['candidate_first_buy'] is None for r in rows),
        false_restarts=sum(r['false_restart'] is True for r in rows),
        gap_cash_sessions=sum(r['gap_full_cash_sessions'] for r in rows),
        missed_positive_net_rebounds_cny=sum(r['missed_positive_net_rebound_cny'] for r in rows),
        avoided_net_losses_cny=sum(r['avoided_net_loss_cny'] for r in rows),
        interpretation='D3 actual account P&L during candidate full-day cash; differing capital/holdings prevent pure causal attribution')


def render(result):
    cid=result['candidate_id']; accounts=result['accounts']; n=accounts['candidate']['normal']['summary']
    p=accounts['D3']['normal']['summary']; e=accounts['E4']['normal']['summary']
    pct=lambda x:f'{x*100:.3f}%'
    lines=[f'# {cid} V1 经济复盘','',
      f"普通净年化 **{pct(n['annual_return'])}**，相对D3 {100*(n['annual_return']-p['annual_return']):+.3f}个百分点，"
      f"相对E4 {100*(n['annual_return']-e['annual_return']):+.3f}个百分点；严格超过25%目标：{'是' if result['target_met'] else '否'}。",
      '', '同1699交易日、50,000元独立空仓、同冻结行情和成交规则。所有收益由已核验Rust账户计算；历史为已曝光重复检验。', '',
      '|角色|普通净年化|双倍成本|延迟一日|普通最大回撤|平均实际仓位|平均现金|佣金元|成交笔数|',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for role, scenarios in accounts.items():
        x=scenarios['normal']['summary']
        lines.append('|'+role+'|'+'|'.join([pct(x['annual_return']),pct(scenarios['cost']['summary']['annual_return']),
            pct(scenarios['delay']['summary']['annual_return']),pct(x['max_drawdown']),pct(x['mean_gross']),
            pct(x['cash_fraction']),f"{x['fees_cny']:.2f}",str(x['filled_orders'])])+'|')
    lines+=['', '费用列是原账佣金；滑点已含成交价，不重复扣费。收益为净年化，回撤为全段累计峰谷幅度。', '',
            '|情景|实际恢复|未恢复episode|二次下跌|多留全日现金天数|错失正净反弹元|避开净损失元|',
            '|---|---:|---:|---:|---:|---:|---:|']
    for sc,x in result['restart_diagnostics'].items():
        lines.append(f"|{sc}|{x['actual_candidate_restarts']}|{x['not_restarted_episodes']}|{x['false_restarts']}|{x['gap_cash_sessions']}|{x['missed_positive_net_rebounds_cny']:.2f}|{x['avoided_net_losses_cny']:.2f}|")
    lines+=['','恢复按原D3退出划分11个episode，原目标身份与实际首笔买入另列于机器报告；二次下跌统计恢复标的从实买至下一形成日的净损益为负，非未来交易信号。错失反弹/避损是D3原账在候选前后收盘均空仓期间的净损益；账户资本、持仓路径不同，不能当作机制纯alpha或候选的独立反事实账户。尾段截断单列。','']
    asset=pd.Series(n['asset_pnl_cny']).sort_values(ascending=False)
    year=pd.Series(n['year_pnl_cny']).sort_values()
    lines+=['实际持有标的净贡献（元）：'+', '.join(f'{k} {v:+.2f}' for k,v in asset.items())+'。',
             '最差三个年份净损益（元）：'+', '.join(f'{k} {v:+.2f}' for k,v in year.head(3).items())+'。','']
    if n['annual_return']<p['annual_return']:
        decision='本实现的延后恢复降低了V1净收益，削弱原假设；是否改善回撤、费用及坏阶段需结合上表，不能因现金增加而宣称身份判断有效。'
    else:
        decision='本实现的V1净收益高于D3；该差异仅是已曝光历史的描述性支持，须同时看现金暴露、压力情景和有限恢复样本，不能宣称独立确认。'
    lines+=[decision]
    if cid=='R02': lines+=['R02仅改变1次形成决策/20个目标日，结论由单个干预主导，不能外推为普遍接棒优势。']
    lines+=['固定AER17池全市场PIT覆盖未知；本路未做后续Early/Recent/2020连续账户或实盘点名，前三按预先排序交O1。', '',
            '每格run、artifact、input、形成检查、实际账表摘要、资金勾稽和逐episode明细见本候选 review-ref.json 指向的NAS机器报告。']
    return '\n'.join(lines)+'\n'


def review(cid,client,store):
    started=datetime.now(timezone.utc).isoformat(); start=time.perf_counter()
    matrix=json.loads(checked(store,load(REPORT/'v1-complete-matrix-ref.json')))
    targets=json.loads(checked(store,matrix['target_ref']))
    original=json.loads(checked(store,targets['original_targets_ref']))
    trace=targets['r06_trace'] if cid=='R06' else original['traces'][cid]
    reader=FrozenReadback(lambda ref:ref['path']); cache={}; accounts={}; source_refs={}
    window=dict(start='2018-01-02',end='2024-12-31',sessions=1699)
    for role,stream in [('candidate',cid),('D3','D3'),('E4','E4'),('base','base')]:
        source_refs[role]=sources(matrix,stream); accounts[role]={}
        for sc,source in source_refs[role].items():
            accounts[role][sc]=read_source(client,store,reader,source,window,cache)
    comparisons={role:{sc:compare(accounts['candidate'][sc],accounts[role][sc]) for sc in SCENARIOS} for role in ('D3','E4','base')}
    episodes={}
    for sc in SCENARIOS:
        episodes[sc]=restart_review(accounts['candidate'][sc],accounts['D3'][sc],
            books_for(reader,cache,source_refs['candidate'][sc]),books_for(reader,cache,source_refs['D3'][sc]),
            trace,original['parent_trace'],targets['days'],2 if sc=='delay' else 1)
    definition,=[d for d in targets['definitions'] if d['candidate_id']==cid]
    result=clean(dict(schema='qr-r109-c2-v1-review-v1',candidate_id=cid,definition_sha256=definition['definition_sha256'],
        target_ref=matrix['target_ref'],window=window,accounts=accounts,comparisons=comparisons,restart_diagnostics=episodes,
        target_met=accounts['candidate']['normal']['summary']['annual_return']>.25,
        started_at=started,completed_at=datetime.now(timezone.utc).isoformat(),review_seconds=time.perf_counter()-start,
        verified_runs=len(cache),limitations=['exposed V1','fixed AER17 universe coverage unknown','formation events are not independent power']))
    ref=archive(store,V1/cid/'review.json',result)
    folder=REPORT/'candidates'/cid; folder.mkdir(parents=True,exist_ok=True)
    (folder/'review-ref.json').write_bytes(encoded(ref))
    raw=render(result).encode('utf8'); (folder/'review.md').write_bytes(raw)
    from quant_research_backtest_service.admission import archive_approved_bytes
    human_ref=archive_approved_bytes(store,raw); assert checked(store,human_ref)==raw
    (folder/'human-review-ref.json').write_bytes(encoded(human_ref))
    print(json.dumps({'candidate':cid,'review_ref':ref,'normal_cagr':result['accounts']['candidate']['normal']['summary']['annual_return'],
                      'normal_max_dd':result['accounts']['candidate']['normal']['summary']['max_drawdown'],'target_met':result['target_met']}),flush=True)


def lock(store):
    rows=[]
    for cid in ACTIVE:
        ref=load(REPORT/'candidates'/cid/'review-ref.json'); r=json.loads(checked(store,ref))
        rows.append(dict(candidate_id=cid,definition_sha256=r['definition_sha256'],review_ref=ref,
            normal_net_cagr=r['accounts']['candidate']['normal']['summary']['annual_return'],
            accounts={role:{sc:value['ref'] for sc,value in scenarios.items()} for role,scenarios in r['accounts'].items()}))
    rows.sort(key=lambda r:(-r['normal_net_cagr'],r['definition_sha256']))
    result=dict(schema='qr-r109-c2-top-three-lock-v1',locked_at=datetime.now(timezone.utc).isoformat(),
        rank_by=['normal_v1_net_cagr_desc','definition_sha256_asc'],candidates=rows,finalists=[r['candidate_id'] for r in rows[:3]],
        next_owner='O1; future windows not executed by C2',R03='duplicate D3; excluded before returns; no account',
        all_five_reviewed=True,exposure='contaminated_retest')
    ref=archive(store,V1/'top-three.json',result)
    (REPORT/'top-three-ref.json').write_bytes(encoded(ref))
    print(json.dumps({'top_three_ref':ref,'finalists':result['finalists'],'rank':[(r['candidate_id'],r['normal_net_cagr']) for r in rows]}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',choices=list(ACTIVE)); parser.add_argument('--lock',action='store_true')
    args=parser.parse_args()
    with ServiceClient(daily_release()) as client:
        store=store_for(client.settings)
        if args.lock: lock(store)
        else: review(args.candidate,client,store)
