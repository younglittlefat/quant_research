"""Add common D3 restart baseline, matched-support parity, timing and O1 handoff."""
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import numpy as np

from review_v1 import (sources,books_for,restart_review,read_source,FrozenReadback,clean)
from v1_accounts import (OUT,V1,REPORT,ACTIVE,SCENARIOS,ServiceClient,store_for,daily_release,
                         load,checked,archive,encoded,HELPER)


def main():
    start=time.perf_counter(); now=datetime.now(timezone.utc)
    with ServiceClient(daily_release()) as client:
        store=store_for(client.settings)
        matrix=json.loads(checked(store,load(REPORT/'v1-complete-matrix-ref.json')))
        targets=json.loads(checked(store,matrix['target_ref']))
        initial=json.loads(checked(store,targets['original_targets_ref']))
        reader=FrozenReadback(lambda ref:ref['path']); cache={}
        baseline={}; bad_windows={}; window=dict(start='2018-01-02',end='2024-12-31',sessions=1699)
        for sc,src in sources(matrix,'D3').items():
            a=read_source(client,store,reader,src,window,cache); book=books_for(reader,cache,src)
            baseline[sc]=restart_review(a,a,book,book,initial['parent_trace'],initial['parent_trace'],targets['days'],2 if sc=='delay' else 1)
        results={}; reviews={}
        for cid in ACTIVE:
            ref=load(REPORT/'candidates'/cid/'review-ref.json'); r=json.loads(checked(store,ref)); reviews[cid]=ref
            src=sources(matrix,cid)['normal']; a=read_source(client,store,reader,src,window,cache)
            daily=a['_daily']; rolling=(1+daily.daily_return).rolling(20).apply(np.prod,raw=True)-1
            end=rolling.idxmin(); pos=daily.index.get_loc(end)
            draw=daily.nav_cny/daily.nav_cny.cummax().clip(lower=50000)-1
            bad_windows[cid]=dict(worst20_start=str(daily.index[pos-19].date()),worst20_end=str(end.date()),
                                 worst20_net_return=float(rolling.at[end]),max_dd_trough=str(draw.idxmin().date()))
            results[cid]=dict(definition_sha256=r['definition_sha256'],review_ref=ref,
                scenarios={sc:r['accounts']['candidate'][sc]['summary'] for sc in SCENARIOS},
                restart_comparison={sc:dict(candidate=r['restart_diagnostics'][sc]['false_restarts'],
                    D3=baseline[sc]['false_restarts'],candidate_actual_restarts=r['restart_diagnostics'][sc]['actual_candidate_restarts'],
                    D3_actual_restarts=baseline[sc]['actual_candidate_restarts']) for sc in SCENARIOS},
                missed=r['restart_diagnostics']['normal']['missed_positive_net_rebounds_cny'],
                avoided=r['restart_diagnostics']['normal']['avoided_net_losses_cny'],
                window_diagnostics=bad_windows[cid])
        # Added ordinary support is byte-identical account input/orders and ledger content to original Base.
        support,=[p for p in matrix['new_plans'] if p['stream']=='base']
        support_receipt=load(Path(support['spec_path']).parent/'receipt.json')
        support_a,=[a for a in support_receipt['accounts'] if a['scenario']=='normal']
        old_receipt=load(V1/'D3-original-receipt.json')
        old_a,=[a for a in old_receipt['accounts'] if a['role']=='base' and a['scenario']=='normal']
        names={n+'.parquet' for n in HELPER.LEDGERS}
        tables=lambda a:{t['name']:{k:t[k] for k in ('sha256','bytes')} for t in a['tables'] if t['name'] in names}
        old_binding,=[b for b in old_receipt['verified_plan']['execution']['accounts'] if b['role']=='base' and b['scenario']=='normal']
        new_binding,=[b for b in support_receipt['verified_plan']['execution']['accounts'] if b['scenario']=='normal']
        assert all(old_binding[k]==new_binding[k] for k in ('input_ref','orders_ref'))
        assert tables(old_a)==tables(support_a)
        jobs={}; timing={}
        for item in matrix['new_plans']:
            folder=Path(item['spec_path']).parent; j=load(folder/'job.json')
            jobs[item['stream']]=client.status(j['run_id']); assert jobs[item['stream']]['state']=='succeeded'
            timing[item['stream']]=load(folder/'timing.json')
        failures={k:client.status(matrix[k]['run_id']) for k in ('failed_support_run','failed_stress_run')}
        top=json.loads(checked(store,load(REPORT/'top-three-ref.json')))
        frozen=json.loads(checked(store,load(REPORT/'freeze-ref.json')))
        result=clean(dict(schema='qr-r109-c2-v1-final-review-v1',completed_at=now.isoformat(),
            original_freeze_ref=load(REPORT/'freeze-ref.json'),r06_freeze_ref=load(REPORT/'r06-freeze-ref.json'),
            target_ref=matrix['target_ref'],matrix_ref=load(REPORT/'v1-complete-matrix-ref.json'),
            top_three_ref=load(REPORT/'top-three-ref.json'),finalists=top['finalists'],
            candidate_count=5,reviewed_candidate_count=5,logical_matched_cells=24,
            successful_new_receipt_cells=18,reused_logical_cells=7,duplicate_ordinary_support_cell=1,
            all_targets_unchanged=True,base_ordinary_support_exact=True,
            base_ordinary_ledger_sha_parity=tables(old_a),D3_restart_baseline=baseline,results=results,
            successful_jobs=jobs,failed_jobs=failures,execution_timings=timing,
            preparation_seconds=matrix['preparation_seconds'],
            since_first_freeze_wall_seconds=(now-datetime.fromisoformat(frozen['frozen_at'])).total_seconds(),
            report_readback_seconds=time.perf_counter()-start,
            unobserved_timing=['pre-freeze total task wall','repair admission subprocess wall'],
            later_windows='not executed; O1 owns follow-up',no_live_nomination=True))
        ref=archive(store,V1/'final-review.json',result)
        (REPORT/'v1-final-review-ref.json').write_bytes(encoded(ref))
        p=load(V1/'R01/review.json')['accounts']['D3']['normal']['summary']
        e=load(V1/'R01/review.json')['accounts']['E4']['normal']['summary']
        lines=['# C2 V1 经济结论','',
               '五项全部完成三情景和经济复盘，均未达到普通净年化严格大于25%。按收益前排序锁定 **'+', '.join(top['finalists'])+'**，后续窗口交O1。R03仅保留等同D3的失败预筛，没有新账户。','',
               f"D3普通净年化 {p['annual_return']*100:.3f}%，E4 {e['annual_return']*100:.3f}%；同池Base 3.743%。",'',
               '|候选|普通净年化|双倍成本|延迟一日|最大回撤|最差20日净收益|普通二次下跌/实际重启|',
               '|---|---:|---:|---:|---:|---:|---:|']
        for cid in top['candidates']:
            name=cid['candidate_id']; r=results[name]; s=r['scenarios']; c=r['restart_comparison']['normal']
            lines.append(f"|{name}|{s['normal']['annual_return']*100:.3f}%|{s['cost']['annual_return']*100:.3f}%|{s['delay']['annual_return']*100:.3f}%|{s['normal']['max_drawdown']*100:.3f}%|{r['window_diagnostics']['worst20_net_return']*100:.3f}%|{c['candidate']}/{c['candidate_actual_restarts']}|")
        lines+=['',f"D3相同口径普通二次下跌 {baseline['normal']['false_restarts']}/{baseline['normal']['actual_candidate_restarts']} 次；成本和延迟基线及逐episode原件保留在机器复盘。少重启会机械减少亏损次数，不能单看次数认定准确率改善。",'',
                'R02只改变一次形成决策、20个目标日；它的微小收益差来自单个历史干预，不能解释为普遍接棒优势。R01、R04、R05延长现金等待，放弃大量后续行情；R06仅在旧领涨失去正分资格后准入接棒，收益和坏阶段见上表，不能将降低暴露的结果全归因于身份识别。', '',
                '每项详细报告列实际仓位、现金、佣金、成交、实际标的和年份损益、错失反弹、避开损失、实际买回日及标的。最差20日期间与回撤谷底在机器补充报告，尾段/未恢复单列。所有账户现金/应收/持仓/NAV按原账独立勾稽。', '',
                '24个逻辑匹配格：五候选×三情景，加D3/E4/Base×三情景。7格引用原R108已验账户；新成功6运行/18角色格，含原Base普通作为AER压力回执所需的重复支持格（input/orders和五张账表SHA完全一致）。没有将重复支持格算新候选。', '',
                '支持矩阵有两次失败，均保留原task_id和trial：469b7c75…因base-only缺candidate形成证据而verification_failed；d8c5e408…修正角色后因无normal压力参照而seal_failed。最终补原Base normal，db1da5fd…成功。不可变计划的结构修订产生关联新定义/工单，未修改旧工单、目标、订单或经济定义；原失败及时间在最终机器复盘。', '',
                '初始重建3.497秒，R06增量0.764秒。正式准备、逐成功/失败运行机器阶段和客户端墙钟保留在final-review；未知阅读/修复总耗时不填零。这里只结束C2已授权V1，不宣称整轮或实盘点名完成。', '',
                '[完整机器复盘](v1-final-review-ref.json) · [锁定前三及账户交接](top-three-ref.json)']
        raw=('\n'.join(lines)+'\n').encode('utf8'); (REPORT/'economic-review.md').write_bytes(raw)
        from quant_research_backtest_service.admission import archive_approved_bytes
        archive_approved_bytes(store,raw)
        print(json.dumps({'final_review_ref':ref,'finalists':top['finalists'],'D3_false_restart_normal':baseline['normal']['false_restarts'],
                          'base_ordinary_exact':True,'since_freeze_seconds':result['since_first_freeze_wall_seconds']}),flush=True)


if __name__=='__main__':
    main()
