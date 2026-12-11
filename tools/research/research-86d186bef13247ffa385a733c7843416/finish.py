"""FIRE47 final native-account evidence, closeout and independent NAS readback."""
from pathlib import Path
from datetime import datetime, timezone
import argparse,json
from collections import Counter
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.adapters.research_efficiency import summarize,export
from quant_research.continuity.session import reference,task_progress,load_session,task_logs,close_session
from quant_research.continuity.contracts import verify_ref
from study import ROOT,RUN,OUT,REPORT,ledger
CONCLUSION='FIRE47五个不同候选完成同cohort原生比较与5/5经济复盘，1872长期参考继承且旧格零重算；经营利润率与净营运资本有待证描述性线索，正式替代零、生产不变。'

def progress():
    p=task_progress(ledger());write_json(REPORT/'receipts/task-progress.json',p)
    print(json.dumps({k:p[k] for k in ['N','M','R','ready','reference_matrix','unbound_results']},ensure_ascii=False),flush=True)

def inventory():
    l=ledger();body,path,_=load_session(l);s=summarize(task_logs(body,path));export(s,OUT/'efficiency-before-close')
    events=[e for e in s['outcomes'] if e.get('event',e.get('phase'))=='account_result']
    roles=[];implementations={}
    for rp in sorted((OUT/'campaign/bank_fire_cashflow/items').glob('*/result.json')):
        r=read_json(rp)
        for role,ref in {**r['accounts'],**r['base_accounts']}.items():
            roles.append({'item':rp.parent.name,'role':role,'account_id':ref['account_id'],
                          'reused':ref['reused'],'cache_origin':ref.get('cache_origin')})
        implementations[rp.parent.name]={k:r['accounts'][k]['audit']['implementation']
          for k in ['candidate','candidate_cost','candidate_delay','candidate_withdrawal','candidate_withdrawal_cost']}
    manifests=list((OUT/'campaign/_accounts/accounts').glob('*/manifest.json'))
    assert len(roles)==105 and len(implementations)==5
    assert all(v['status']=='passed' for m in implementations.values() for v in m.values())
    for mp in manifests:RunStore(OUT/'campaign/_accounts').load_account(mp.parent.name,read_json(mp)['identity'],required=True)
    counts={'role_paths':len(roles),'unique_role_account_ids':len({r['account_id'] for r in roles}),
      'campaign_manifests':len(manifests),'role_declared_new':sum(not r['reused'] for r in roles),
      'role_declared_reused':sum(r['reused'] for r in roles),'actual_account_result_events':len(events),
      'actual_new_events':sum(e['new_accounts'] for e in events),
      'actual_reused_events':sum(e['reused_accounts'] for e in events),
      'events_by_original_run':dict(Counter(e.get('original_run_id') for e in events)),
      'events_by_cache_origin':dict(Counter(e.get('cache_origin') for e in events)),
      'representative_scope':'Separate January2019 engineering seven-step replay; distinguish it from campaign account computations.',
      'reference_cells_inherited':1872,'inherited_reference_replays':0,
      'scope':'Actual event counts include completed checkpoint revalidation as reused, not saved economic computations.',
      'roles':roles,'events':events,'implementation_audits':implementations}
    write_json(REPORT/'receipts/account-inventory.json',counts)
    print(json.dumps({k:v for k,v in counts.items() if k not in ['roles','events','implementation_audits']},ensure_ascii=False),flush=True)

def summary():
    rows=[read_json(p) for p in sorted((REPORT/'candidates').glob('*/metrics.json'))]
    assert len(rows)==5
    prog=read_json(REPORT/'receipts/task-progress.json');assert prog['ready'] and (prog['N'],prog['M'],prog['R'])==(5,5,5)
    inv=read_json(REPORT/'receipts/account-inventory.json')
    lines=['# FIRE47：广度分散、现金偿债与退休账户经营价值','',CONCLUSION,'',
      f'任务 `{RUN}`，中央研究轮号47，FIRE46已completed。100万元人民币空仓，2022-01-04至2025-12-31共969会话；每60会话形成17次。真实每日Base照原合同，候选只用合法股票及511010/511260固定国债腿。100股整手、10bps最低5元、1% ADV、T+2与双费压力，8%初始储备/首年4%逐年增2%提款均照原合同。','',
      '收益前冻结2项历史改进、2项独立经济问题和1项灵活估值方向；每项候选/控制/父/反向及成本延迟提款角色按同日历独立空仓起账。父与控制等同的独立探索账户按身份复用，非新增候选。目标干预各17/17，只是目标变化，不等于独立财报发布、有效成交或统计功效。全窗已曝光且首发PIT、2019覆盖和未来确认不足。','',
      '| 候选 | 净年化 | 波动 | 回撤幅度 | 对真实Base/pp | 对必要控制/pp | 对强父/pp |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for m in rows:
        c=next(r for r in m['roles'] if r['role']=='candidate');x=m['comparisons'];name=m['name']
        lines.append(f"| [{m['item_id']} {name}](candidates/{m['item_id']}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*x['base:candidate']['normal']['annual_return_gap']:+.3f} | {100*x['control']['normal']['annual_return_gap']:+.3f} | {100*x['parent']['normal']['annual_return_gap']:+.3f} |")
    lines+=['','真实每日Base普通净年化16.643%、波动6.953%、回撤4.632%；五项均落后其收益与风险，原资格函数都未授权替代。01仅比静态同名控制+0.918pp，低于FIRE46-02父1.654pp，单行业一股仍留下600113集中。02经营现金覆盖相对FIRE46-03父+4.590pp，却只比同业近邻+1.253pp且T+2差缩至+0.271pp。03净营运资本相对近邻+4.616pp，04经营利润率+10.027pp，均受少数股票和旧窗阶段影响；05扣非盈利收益率对近邻仅+0.069pp、低于扣非利润/资产强控制2.110pp。03/04是需独立检验的组合线索，不是认证Base。','',
      '| 候选 | 对必要控制普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp |',
      '|---|---:|---:|---:|---:|---:|']
    for m in rows:
        x=m['comparisons']['control']
        lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*x[k]['annual_return_gap']:+.3f}" for k in ['normal','_cost','_delay','_withdrawal','_withdrawal_cost'])+' |')
    lines+=['','必要控制与强父、反向和真实Base的完整角色收益风险在逐项review与metrics。20会话块、2000抽样、seed731的必要控制均值差区间均跨零；该口径与复合年化差不同，不能冒充独立样本功效。','',
      '| 候选 | 提款后NAV/元 | 累计提款/元 | 含提款财富/元 | 本金变化/元 | 实付分配/元 | 已付股息税/元 | 净实付覆盖 | 交易费/元 | 储备不足日 | 被迫卖出 |',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in rows:
        w=next(r for r in m['roles'] if r['role']=='candidate_withdrawal');cash=m['cash_bridges'][0]
        lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['withdrawal_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {cash['principal_change_cny']:+,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['tax_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} | {cash['trade_fee_cny']:,.2f} | {w['reserve_breaches']} | {w['forced_sales']} |")
    lines+=['','提款后NAV和提款分列；含提款财富=NAV+累计提款。本金变化只比较期末NAV与期初100万元，资本变现不算实付分配。净覆盖=(已付现金分配-已发生股息税)/实付提款，交易费已进入NAV不二次扣除。02净覆盖27.15%，03为18.66%，04为26.06%，05为32.11%，所有策略依赖资本或现金支持提款。02/03出现被迫卖出一次；未来未售持仓税款未知。','',
      '## 原生全期与新规则期摘要','',
      '公共v2复盘为每个角色保存全cohort及新规则实际执行期的日期/分母、持仓/现金/费用/逐资产贡献。下表只摘普通候选；股票/国债分类为本报告从已知代码原生持仓核算，公共源未给准入分类处保持unknown。公共未持久化储备余额，不反推。贡献分母是实际净贡献绝对值总和，现金差是权重百分点，二者不能混用。','',
      '| 候选 | 全期会话 | 新规则期会话 | 股票均值 | 国债均值 | 全期现金 | 新规则期现金 | 对控制现金差 | 最大绝对贡献占比 |',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in rows:
        item=m['item_id'];a=read_json(REPORT/'candidates'/item/'economic-review.json')['account_summary'];assert a['version']==2
        full=a['roles']['candidate']['periods']['full_cohort'];new=a['roles']['candidate']['periods']['new_rule']
        diff=a['differences']['control']['full_cohort'];ex=m['exposures']['candidate']
        lines.append(f"| {item} | {full['sessions']} | {new['sessions']} | {ex.get('stocks',0):.2%} | {ex.get('government',0):.2%} | {full['mean_cash_weight']:.2%} | {new['mean_cash_weight']:.2%} | {diff['mean_cash_weight_gap']:+.2%} | {full['largest_absolute_contribution_share']:.2%} |")
    lines+=['','全期为2022-01-04—2025-12-31共969会话；新规则期从2022-01-05执行起至2025-12-31共968会话，是同账户预热解释，不是独立起账或样本外。真实Base实际平均股票38.862%、国债24.657%、黄金20.289%、现金16.191%；候选不同配置对Base差不可纯归股票信号。完整差异与未知分类在各economic-review.json。','',
      '## 资格、勘误与交付','',
      '五项原生资格均通过执行/容量/现金桥，但未通过独立样本、首发PIT、风险暴露、switching和提款压力，生产策略、调度、资金不变。01行业分散的回撤取舍不能弥补父收益损失；02旧窗线索需确认现金覆盖和被迫卖出；03/04强近邻差仍受股票集中和高风险限制；05估值分母没有额外价值。下一步若有新授权与独立合法窗口，再按各review的最小反例检验，不在旧窗寻阈值。','',
      '[父策略标签及02覆盖措辞勘误](parent-label-correction.md)保留冻结旧字节：01/02英文说明误写FIRE47-02/03，目标矩阵与FIRE46-02/03原父17期逐格相同；02实际净分配覆盖27.15%。','',
      f"账户角色路径105、唯一研究账户{inv['unique_role_account_ids']}、manifest{inv['campaign_manifests']}；角色new/reused={inv['role_declared_new']}/{inv['role_declared_reused']}，真实account_result事件new/reused={inv['actual_new_events']}/{inv['actual_reused_events']}。checkpoint复验属于reused事件，不声称等同节省经济计算；代表七步工程账户不计候选。1872/1872长期参考自动继承，旧格重算0；国债理论期初买持仅作已冻结机会成本，理论容量例外不当可执行无风险腿。",'',
      '第一项完整账户组后先完成经济复盘再运行第二项，其余也逐项完成。NAS归档/异目录逐SHA与原生读账、最终中央completed和无lease/pending由closeout与archive回执核实。','',
      '[收益前计划](plan.md)、[输入/时点/单位核对](input-evidence.md)、[全指标](candidate-summary.json)、[账户清单](receipts/account-inventory.json)、[中央进度](receipts/task-progress.json)。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    write_json(REPORT/'candidate-summary.json',rows)
    print('summary written',flush=True)

def close():
    l=ledger();l.decide({'mode':'broad_search','reason':CONCLUSION,
      'next_action':'FIRE47已结案；下一轮如获授权须新task48。维持真实每日Base、合法资产/60会话形成与继承长期参考，旧窗不作独立确认。',
      'resume_condition':None})
    refs=[reference(REPORT/'candidate-summary.json')]+[reference(p) for p in (REPORT/'receipts').glob('*.json')]
    refs += [reference(p) for p in (ROOT/'tools/research'/RUN).glob('*.py')]
    refs += [reference(p) for p in OUT.glob('*.json') if p.name not in ['session.json','artifact_bundle.json']]
    rec=close_session(l,evidence_refs=refs,conclusion=CONCLUSION,document_metadata={})
    write_json(REPORT/'receipts/closeout.json',rec)
    print('closed',rec['task_status'],flush=True)

def archive():
    l=ledger();body,path,_=load_session(l);assert body['status']=='completed'
    rec=read_json(verify_ref(body['closeout_ref'],ROOT));result=read_json(verify_ref(rec['result_ref'],ROOT));p=result['delivery_progress']
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    export(summarize(task_logs(body,path)),OUT/'efficiency-final')
    location=Path('D:/bt_shared_data/quant_research/fire47-readback');bundles={};backs={}
    for name,root in [('artifacts',OUT),('reports',REPORT),('code',ROOT/'tools/research'/RUN)]:
        b=l.store.freeze_tree(root);dest=location/(name+'-'+b['sha256'][:16]);manifest=read_json(l.store.resolve(b['sha256']))
        if not dest.exists():l.store.restore_tree(b['sha256'],dest)
        assert all(file_hash(dest/k)==v['sha256'] for k,v in manifest['files'].items())
        bundles[name]=b;backs[name]={'path':str(dest),'files':len(manifest['files'])}
        print(name,len(manifest['files']),'SHA readback passed',flush=True)
    restored=Path(backs['artifacts']['path']);seen=set();copies=0;repids=set();repcopies=0
    for mp in restored.rglob('manifest.json'):
        if mp.parent.parent.name!='accounts':continue
        m=read_json(mp)
        if 'identity' not in m:continue
        RunStore(mp.parent.parent.parent).load_account(mp.parent.name,m['identity'],required=True)
        if 'representative' in mp.parts:repids.add(mp.parent.name);repcopies+=1
        else:seen.add(mp.parent.name);copies+=1
    state=l.status()['state'];assert not state['lease']
    pending=[k for k,v in state['trials'].items() if v['status'] in ('planned','retryable','running')];assert not pending
    inv=read_json(REPORT/'receipts/account-inventory.json');assert len(seen)==inv['unique_role_account_ids'] and len(repids)==1
    proof={'run_id':RUN,'status':'completed','N':5,'M':5,'R':5,'ready':True,'reference_matrix':p['reference_matrix'],
      'inherited_accounts_recomputed':0,'unique_campaign_account_ids_readback':len(seen),
      'campaign_manifests_readback':copies,'representative_unique_ids_readback':len(repids),
      'representative_manifests_readback':repcopies,'account_inventory_ref':reference(REPORT/'receipts/account-inventory.json'),
      'bundles':bundles,'readbacks':backs,'closeout_ref':body['closeout_ref'],
      'storage_measurements':rec['storage_measurements'],'evidence_archive':rec['evidence_archive'],
      'lease':state['lease'],'pending':pending,'production_changes':0,
      'observed_at_utc':datetime.now(timezone.utc).isoformat(),
      'writer_handoff':'completed; parent owns final integration and cleanup after process check'}
    rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback',proof)
    assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback')==(proof,rev)
    proof['mysql_revision']=rev;write_json(REPORT/'receipts/archive.json',proof)
    obj=l.store.stage_object(REPORT/'receipts/archive.json');l.store.register_objects([obj]);l.store.resolve(obj['sha256'])
    print(json.dumps({'campaign_accounts':len(seen),'representative_accounts':len(repids),'archive_receipt_sha':obj['sha256']}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['progress','inventory','summary','close','archive']);args=p.parse_args();globals()[args.action]()