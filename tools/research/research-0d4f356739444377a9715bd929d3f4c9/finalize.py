"""FIRE49 source-backed summary, closeout and independent NAS tree readback."""
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import argparse

from quant_research.adapters.storage import read_json, write_json, RunStore, file_hash
from quant_research.adapters.research_efficiency import summarize, export
from quant_research.continuity.session import reference, load_session, task_logs, close_session
from quant_research.continuity.contracts import verify_ref
from study import ROOT, RUN, OUT, REPORT, ledger

ITEMS = [f'FIRE49-{i:02}' for i in range(1,6)]

def inventory():
    l=ledger();body,path,_=load_session(l)
    s=summarize(task_logs(body,path));export(s,OUT/'efficiency-before-close')
    events=[e for e in s['outcomes'] if e.get('event',e.get('phase'))=='account_result']
    cache=RunStore(OUT/'campaign/_accounts')
    rows=[];physical=[]
    for item in ITEMS:
        r=read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
        for role,ref in {**r['accounts'],**r['base_accounts']}.items():
            assert ref['audit']['status']=='passed'
            cache.load_account(ref['account_id'],ref['identity'],required=True)
            rows.append({'item':item,'role':role,'account_id':ref['account_id'],
                         'reused':ref['reused'],'cache_origin':ref.get('cache_origin')})
    for mp in sorted((OUT/'campaign/_accounts/accounts').glob('*/manifest.json')):
        m=read_json(mp);cache.load_account(mp.parent.name,m['identity'],required=True)
        physical.append({'account_id':mp.parent.name,'manifest_sha256':file_hash(mp)})
    part=read_json(OUT/'all-role-participation.json')
    assert len(rows)==105 and len(part['rows'])==80 and part['all_passed']
    result={'run_id':RUN,'mechanisms':5,'comparison_attempts':5,'reviewed_attempts':5,
            'role_paths':len(rows),'physical_manifests':len(physical),
            'unique_account_identities':len({r['account_id'] for r in rows}),
            'role_declared_new':sum(not r['reused'] for r in rows),
            'role_declared_reused':sum(r['reused'] for r in rows),
            'actual_account_result_events':len(events),
            'actual_new_events':sum(e['new_accounts'] for e in events),
            'actual_reused_events':sum(e['reused_accounts'] for e in events),
            'events_by_cache_origin':dict(Counter(e.get('cache_origin') for e in events)),
            'native_v2_participation_roles':80,'reference_cells_inherited':1872,
            'reference_cells_recomputed':0,'roles':rows,'physical':physical,
            'method':'True candidate/control/reverse/parent native books audited against frozen v2 targets; Base original-role exception; checkpoint events are verification, not claimed compute savings.'}
    write_json(REPORT/'receipts/account-inventory.json',result)
    print({k:v for k,v in result.items() if k not in ('roles','physical')},flush=True)

def summary():
    vals=[read_json(REPORT/'candidates'/i/'metrics.json') for i in ITEMS]
    progress=read_json(REPORT/'receipts/task-progress-final.json')
    inv=read_json(REPORT/'receipts/account-inventory.json')
    assert progress['ready'] and (progress['N'],progress['M'],progress['R'])==(5,5,5)
    assert progress['reference_matrix']['completed']==progress['reference_matrix']['reviewed']==1872
    write_json(REPORT/'candidate-summary.json',
               {'candidates':vals,'N':5,'M':5,'R':5,'comparison_attempts':5,
                'reference_recomputed':0})
    lines=[
        '# FIRE49：现金生产率、融资需求与提款账户',
        '',
        f'任务 `{RUN}`，中央轮号49，前驱FIRE48已结案。本轮5个不同候选各完成同cohort原生21角色比较和完整经济复盘，中央N/M/R=5/5/5；1872长期参考自动继承、旧参考重算0。正式替代0、新认证Base 0，生产变化0。',
        '',
        '100万元空仓，2022-01-04—2025-12-31、969会话、17个60会话形成点；T+1、10bps最低5元、100股整手、1% ADV，以及双费/T+2/8万元储备/首年4万元提款逐年增2%沿原合同。该旧窗已暴露，不是独立新样本；新规则期968会话只是同账户预热切片。',
        '',
        '| 候选 | 年化净收益 | 年化波动 | 回撤幅度 | 对近邻/pp | 对直接父/pp | 对真实Base/pp |',
        '|---|---:|---:|---:|---:|---:|---:|'
    ]
    for m in vals:
        c=next(r for r in m['roles'] if r['role']=='candidate')
        cp=m['comparisons'];i=m['item_id']
        lines.append(f"| [{i} {m['name']}](candidates/{i}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*cp['control']['normal']['annual_return_gap']:+.3f} | {100*cp['parent']['normal']['annual_return_gap']:+.3f} | {100*cp['base:candidate']['normal']['annual_return_gap']:+.3f} |")
    lines+=['',
        '真实每日Base普通年化16.643%、波动6.953%、回撤幅度4.632%。所有候选虽有部分对照旧窗正差，却均低于真实Base且风险更高；不能把不同股票/国债/黄金/现金配置与选股信号的差额混为纯alpha。03的权益与资产池差异是未排除的解释，现有原账不能量化它占风险差多少，见其措辞更正。',
        '',
        '| 候选 | 对近邻：普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp | 对父：普通/pp |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        p=m['comparisons']['control'];pa=m['comparisons']['parent']
        lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*p[k]['annual_return_gap']:+.3f}" for k in ('normal','_cost','_delay','_withdrawal','_withdrawal_cost'))+f" | {100*pa['normal']['annual_return_gap']:+.3f} |")
    lines+=['',
        '| 候选 | 提款末NAV/元 | NAV+累计提款财富/元 | 实付分配/元 | 已发生股息税/元 | 净实付覆盖 | 储备不足日 | 强卖/次 | 双费强卖/次 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        by={r['role']:r for r in m['roles']}
        w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cash=m['cash_bridges'][0]
        lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['tax_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} | {w['reserve_breaches']} | {w['forced_sales']} | {wc['forced_sales']} |")
    lines+=['',
        '各候选均累计实付提款164,864.32元；财富=NAV+累计提款，本金变化=末NAV−初始100万元。净实付覆盖=(真实付现分配−已发生税)/实付提款，卖出本金和应收不计股息；交易费及税已进NAV，不重复扣。四年提款足额不能证明永续。01普通提款强卖0次但双费1次，且普通财富低于父；04普通强卖4次，即使全期收益胜对照也没有改善提款现金自给。',
        '',
        '| 候选 | 股票持仓均值 | 国债持仓均值 | 全期现金均值 | 新规则期现金均值 | 对近邻现金差 | 最大绝对贡献占比 |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        i=m['item_id'];er=read_json(REPORT/'candidates'/i/'economic-review.json')['account_summary']
        assert er['version']==2 and len(er['roles'])==21
        full=er['roles']['candidate']['periods']['full_cohort'];new=er['roles']['candidate']['periods']['new_rule']
        assert full['sessions']==969 and new['sessions']==968
        e=m['exposures']['candidate'];d=er['differences']['control']['full_cohort']
        lines.append(f"| {i} | {e.get('stocks',0):.2%} | {e.get('government',0):.2%} | {full['mean_cash_weight']:.2%} | {new['mean_cash_weight']:.2%} | {d['mean_cash_weight_gap']:+.2%} | {full['largest_absolute_contribution_share']:.2%} |")
    lines+=['',
        '实际两债、股票切换及非Base必要控制的80个原生角色均按冻结v2目标/实施日历通过。各候选21角色原生v2摘要分别提供全期和新规则期分母、持仓、现金、费用、贡献及差额；未知分类保持未知。真实Base平均股票38.86%、黄金20.29%、国债24.66%、现金16.19%，与本轮约75%目标股票配置不同。',
        '',
        '02对父的1.732pp与近邻12.587pp旧窗正差值得继续观察，但营业利润和扣非归母跨税/归属口径，不能当纯非经常项剔除；两只赢家可解释相当部分净差。03票据加投资现金缺口只是融资需求代理，不是全部有息债或强制偿付；票据缺值缩小池，2024相对近邻转负。04现金剩余×历史派息参与胜父/近邻，但实付分配净覆盖22.39%、普通强卖4次，且未分别识别资本支出与派息乘数。05反向控制失败，不能晋级。01普通提款执行改善未跨双费保持，见补注。',
        '',
        '原资格函数五项均有independent_sample、point_in_time、risk_exposure、switching、withdrawal_stress失败；05另有negative_controls失败。runner区块bootstrap若存在也是已暴露窗口描述性统计，未执行独立功效评价器；17个目标差异日不等于17次独立首发、有效成交或统计功效。历史领先与正式替代资格分列，当前不修改Base或生产。',
        '',
        f"105个角色路径，{inv['unique_account_identities']}唯一账户身份、{inv['physical_manifests']}物理manifest；声明new/reused={inv['role_declared_new']}/{inv['role_declared_reused']}，真实account_result事件new/reused={inv['actual_new_events']}/{inv['actual_reused_events']}。checkpoint计复核，不能当作全额计算节省。代表七步另计，旧参考不重算。",
        '',
        '逐项经济判断与下一轮必要证据见各[候选复盘](candidates/FIRE49-01/review.md)；[01提款补注](candidates/FIRE49-01/withdrawal-stress-addendum.md)、[03风险归因更正](candidates/FIRE49-03/risk-attribution-clarification.md)保留冻结原文。收益前[计划](plan.md)、[源探针](../../artifacts/research-sessions/'+RUN+'/source-probe.json)、[全角色参与摘要](receipts/all-role-participation-summary.json)、[账户清单](receipts/account-inventory.json)、[逐项原生指标](candidate-summary.json)、[中央进度](receipts/task-progress-final.json)可核。',
        '',
        '下轮优先补本轮仍未识别的现金分配来源与投产/融资时点证据，须先读本轮原件和新任务中央合同；不能在同一已暴露窗调阈值或把旧线索称未来确认。本轮没有正式替代。',
        '',
        'NAS归档及异目录原生回读、最终时钟、无lease/pending见receipts/archive.json；原件、错误与更正保留，父任务验收后保全本轮worktree。'
    ]
    p=REPORT/'README.md';assert not p.exists();p.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    conclusion={'conclusion':'FIRE49 completed five distinct same-cohort native comparisons and 5/5 economic reviews. None passes existing scientific or withdrawal-aware deployed Base replacement gates; retain deployed daily Base. FIRE49-02/03/04 have descriptive historical advantages to some necessary controls, but concentration, PIT, risk and spending limits persist; 05 reverse fails. No production change. Next FIRE research must start new task50 and read these originals, not continue this completed task.'}
    write_json(REPORT/'conclusion.json',conclusion)
    print('FIRE49 readable summary and conclusion written',flush=True)

def close():
    l=ledger()
    progress=read_json(REPORT/'receipts/task-progress-final.json')
    assert progress['ready'] and not progress['unbound_results']
    conclusion=read_json(REPORT/'conclusion.json')['conclusion']
    l.decide({'mode':'broad_search','reason':conclusion,
              'next_action':'FIRE49结案；下一获授权FIRE研究须新task50，读本轮原件及更正，保留真实Base、科学门和1872参考。',
              'resume_condition':None})
    refs=[reference(p) for p in sorted(REPORT.rglob('*')) if p.is_file() and p.name not in ('artifact_bundle.json','closeout.json','archive.json')]
    refs += [reference(p) for p in sorted((ROOT/'tools/research'/RUN).glob('*.py'))]
    refs += [reference(p) for p in sorted(OUT.glob('*.json')) if p.name not in ('session.json','artifact_bundle.json')]
    refs += [reference(OUT/'campaign/bank_fire_cashflow/items'/i/'result.json') for i in ITEMS]
    rec=close_session(l,evidence_refs=refs,conclusion=conclusion,document_metadata={})
    write_json(REPORT/'receipts/closeout.json',rec)
    print('closed',rec['task_status'],flush=True)

def archive():
    l=ledger();body,path,_=load_session(l);assert body['status']=='completed'
    rec=read_json(verify_ref(body['closeout_ref'],ROOT))
    p=read_json(verify_ref(rec['result_ref'],ROOT))['delivery_progress']
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    export(summarize(task_logs(body,path)),OUT/'efficiency-final')
    destroot=ROOT/'artifacts/research-sessions'/(RUN+'-readback')
    bundles={};backs={}
    for name,src in (('artifacts',OUT),('reports',REPORT),('code',ROOT/'tools/research'/RUN)):
        bundle=l.store.freeze_tree(src)
        dst=destroot/(name+'-'+bundle['sha256'][:16])
        manifest=read_json(l.store.resolve(bundle['sha256']))
        if not dst.exists():l.store.restore_tree(bundle['sha256'],dst)
        assert all(file_hash(dst/k)==v['sha256'] for k,v in manifest['files'].items())
        bundles[name]=bundle;backs[name]={'path':str(dst),'files':len(manifest['files'])}
        print(name,len(manifest['files']),'SHA readback passed',flush=True)
    restored=Path(backs['artifacts']['path'])
    seen=set();copies=0;rep=set()
    for mp in restored.rglob('manifest.json'):
        if mp.parent.parent.name!='accounts':continue
        m=read_json(mp)
        if 'identity' not in m:continue
        RunStore(mp.parent.parent.parent).load_account(mp.parent.name,m['identity'],required=True)
        if 'representative' in mp.parts:rep.add(mp.parent.name)
        else:seen.add(mp.parent.name);copies+=1
    inv=read_json(REPORT/'receipts/account-inventory.json')
    assert len(seen)==inv['unique_account_identities'] and copies==inv['physical_manifests']
    cache=RunStore(restored/'campaign/_accounts');roles=0
    for item in ITEMS:
        r=read_json(restored/'campaign/bank_fire_cashflow/items'/item/'result.json')
        for ref in {**r['accounts'],**r['base_accounts']}.values():
            cache.load_account(ref['account_id'],ref['identity'],required=True);roles+=1
    assert roles==105
    state=l.status()['state']
    pending=[k for k,v in state['trials'].items() if v['status'] in ('planned','retryable','running')]
    assert not pending and not state['lease']
    proof={'run_id':RUN,'round':49,'status':'completed','N':5,'M':5,'R':5,
           'comparison_attempts':5,'ready':True,'reference_matrix':p['reference_matrix'],
           'reference_replays':0,'roles_native_readback':roles,
           'unique_campaign_account_ids_readback':len(seen),'campaign_manifests_readback':copies,
           'representative_unique_ids_readback':len(rep),'bundles':bundles,'readbacks':backs,
           'closeout_ref':body['closeout_ref'],'storage_measurements':rec['storage_measurements'],
           'evidence_archive':rec['evidence_archive'],'lease':state['lease'],'pending':pending,
           'production_changes':0,'observed_at_utc':datetime.now(timezone.utc).isoformat(),
           'writer_handoff':'completed; parent owns acceptance merge and D-drive preservation'}
    revision=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback',proof)
    assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback')==(proof,revision)
    proof['mysql_revision']=revision
    write_json(REPORT/'receipts/archive.json',proof)
    obj=l.store.stage_object(REPORT/'receipts/archive.json');l.store.register_objects([obj])
    assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256']
    print({'roles':roles,'unique':len(seen),'archive_receipt_sha':obj['sha256']},flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('inventory','summary','close','archive'))
    args=parser.parse_args()
    globals()[args.action]()
