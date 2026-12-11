"""FIRE47 final accounting and immutable readback; corrected evidence is authoritative."""
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
import argparse,json
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.adapters.research_efficiency import summarize,export
from quant_research.continuity.session import reference,task_progress,load_session,task_logs,close_session,record_delivery
from quant_research.continuity.contracts import verify_ref
from study_corrected import ROOT,RUN,OUT,REPORT,ledger

CONCLUSION='FIRE47五个经济机制经九次完整比较及九份经济复盘；最终有效者为原01与550日时效修正版02—05。旧02—05实现失效只留审计证据。03/04旧窗描述性线索待独立验证；01/02/05当前实现不具增量，五项均未取代真实每日Base或通过原科学门，生产不变。'
ITEMS=[f'FIRE47-{n:02}' for n in range(1,6)]

def paths():
    return [('original',OUT/'campaign',REPORT/'candidates'),('corrected',OUT/'campaign-corrected',REPORT/'corrected-candidates')]

def mark_old():
    l=ledger();incident=reference(REPORT/'source-expiry-incident.md')
    for item in ITEMS[1:]:
        old=OUT/'campaign/bank_fire_cashflow/items'/item/'result.json'
        new=OUT/'campaign-corrected/bank_fire_cashflow/items'/item/'result.json'
        a,b=read_json(old),read_json(new)
        payload={'schema':'fire47_source_expiry_invalid_attempt_v1','item_id':item,
            'delivery_comparison_id':a['delivery_comparison_id'],'status':'blocked',
            'reason':'Raw annual custom factor ignored native 550-calendar-day expiry; completed old economic comparison invalid as a legal source-timed strategy.',
            'original_result_ref':reference(old),'corrected_result_ref':reference(new),'incident_ref':incident,
            'machine_note':'Additional blocked delivery annotates old implementation. Public inspect_comparison still sees first completed old result; it does not revoke comparability. Final judgment uses corrected comparison only.'}
        p=REPORT/'receipts'/(item+'-source-expiry-invalid.json');write_json(p,payload)
        record_delivery(l,item_id=a['delivery_comparison_id']+':source-expiry-invalid',comparison_id=a['delivery_comparison_id'],
                        classification='variant',status='blocked',result_ref=reference(p))
    print('four invalid implementation annotations registered',flush=True)

def progress():
    p=task_progress(ledger());write_json(REPORT/'receipts/task-progress-final.json',p)
    assert p['ready'] and p['reference_matrix_ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    rows=p['candidates'];assert len(rows)==9 and all(x['comparable'] and x['economic_review'] for x in rows)
    assert not p['unbound_results'] and p['reference_matrix']['completed']==p['reference_matrix']['reviewed']==1872
    print({'N':p['N'],'M':p['M'],'R':p['R'],'attempts':len(rows),'ready':p['ready']},flush=True)

def inventory():
    l=ledger();body,path,_=load_session(l);s=summarize(task_logs(body,path));export(s,OUT/'efficiency-before-close')
    events=[e for e in s['outcomes'] if e.get('event',e.get('phase'))=='account_result']
    rows=[];physical=[];ids=set();audits={}
    for version,root,_ in paths():
        cache=RunStore(root/'_accounts')
        for rp in sorted((root/'bank_fire_cashflow/items').glob('*/result.json')):
            result=read_json(rp);item=rp.parent.name
            for role,ref in {**result['accounts'],**result['base_accounts']}.items():
                assert ref['audit']['status']=='passed'
                rows.append({'version':version,'item':item,'role':role,'account_id':ref['account_id'],
                    'reused':ref['reused'],'cache_origin':ref.get('cache_origin')})
            audits[version+':'+item]={r:result['accounts'][r]['audit']['implementation']
                for r in ['candidate','candidate_cost','candidate_delay','candidate_withdrawal','candidate_withdrawal_cost']}
        for mp in sorted((root/'_accounts/accounts').glob('*/manifest.json')):
            cache.load_account(mp.parent.name,read_json(mp)['identity'],required=True)
            physical.append({'version':version,'account_id':mp.parent.name,'manifest_sha256':file_hash(mp)})
            ids.add(mp.parent.name)
    assert len(rows)==189 and len(audits)==9 and all(v['status']=='passed' for d in audits.values() for v in d.values())
    result={'run_id':RUN,'mechanisms':5,'actual_attempts':9,'reviewed_attempts':9,'role_paths':len(rows),
       'physical_manifests':len(physical),'unique_account_identities':len(ids),
       'role_declared_new':sum(not x['reused'] for x in rows),'role_declared_reused':sum(x['reused'] for x in rows),
       'actual_account_result_events':len(events),'actual_new_events':sum(e['new_accounts'] for e in events),
       'actual_reused_events':sum(e['reused_accounts'] for e in events),
       'events_by_cache_origin':dict(Counter(e.get('cache_origin') for e in events)),
       'events_by_original_run':dict(Counter(e.get('original_run_id') for e in events)),
       'method':'Separate campaign roots caused real repeated computation for legal parent/Base when no shared cache was supplied; checkpoints are verification reuse, not saved original research compute. January2019 representative excluded from nine campaign attempts.',
       'reference_cells_inherited':1872,'reference_cells_recomputed':0,'roles':rows,'physical':physical,'implementation_audits':audits}
    write_json(REPORT/'receipts/account-inventory-final.json',result)
    print({k:v for k,v in result.items() if k not in ['roles','physical','implementation_audits']},flush=True)

def summary():
    valid=[]
    for item in ITEMS:
        folder=REPORT/('candidates' if item==ITEMS[0] else 'corrected-candidates')/item
        m=read_json(folder/'metrics.json');e=read_json(folder/'economic-review.json')
        assert e['account_summary']['version']==2
        valid.append(m)
    invalid=[{'item':item,'original_result_ref':reference(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json'),
        'original_review_ref':reference(REPORT/'candidates'/item/'economic-review.json'),
        'corrected_result_ref':reference(OUT/'campaign-corrected/bank_fire_cashflow/items'/item/'result.json')}
        for item in ITEMS[1:]]
    inv=read_json(REPORT/'receipts/account-inventory-final.json');p=read_json(REPORT/'receipts/task-progress-final.json')
    assert p['ready'] and len(p['candidates'])==9
    write_json(REPORT/'candidate-summary-final.json',{'valid_candidates':valid,'invalid_original_attempts':invalid,
      'counting':{'N':5,'M':5,'R':5,'actual_attempts':9,'attempt_reviews':9},
      'source_age_evidence':reference(OUT/'corrected-v2-availability.json'),
      'target_age_evidence':reference(OUT/'corrected-v2-target-preflight.json'),
      'old_source_audit':reference(REPORT/'receipts/source-expiry-original-audit.json')})
    lines=['# FIRE47：五个有效机制、四次时效错误重试','',CONCLUSION,'',
      f'中央任务 `{RUN}`，轮次47。100万元空仓、2022-01-04—2025-12-31相同969会话、每60会话形成17次；实际每日Base、股票与511010/511260国债、整手/容量/10bps最低5元、T+2/双费、8万元初始储备和逐年增长提款均按原合同。01为原有效比较；02—05的旧provider遗漏财报550日到期掩码，其账户和复盘只作为实现错误证据，修正版全账户与复盘才作有效判断。原五个机制、formula_key和经济参数未改变。','',
      '| 最终有效比较 | 净年化 | 波动 | 回撤幅度 | 对必要控制/pp | 对强父/pp | 对真实Base/pp |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for m in valid:
        item=m['item_id'];c=next(x for x in m['roles'] if x['role']=='candidate');x=m['comparisons'];dir='candidates' if item==ITEMS[0] else 'corrected-candidates'
        lines.append(f"| [{item} {m['name']}]({dir}/{item}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*x['control']['normal']['annual_return_gap']:+.3f} | {100*x['parent']['normal']['annual_return_gap']:+.3f} | {100*x['base:candidate']['normal']['annual_return_gap']:+.3f} |")
    lines+=['','真实每日Base普通净年化16.643%、波动6.953%、回撤4.632%，五项收益与风险均未取代它。01行业分散比静态同名控制+0.918pp，仍低FIRE46-02直接父1.654pp且单股集中。02修正后对FIRE46-03合法双条件父+3.064pp，却对同业近邻−0.146pp、T+2近邻−1.017pp，关闭强现金增量主张。03修正后对近邻+3.691pp，但提款储备不足18日、被迫卖出3次。04修正后对近邻+7.528pp，但少数股票支配，20会话块均值差区间跨零、单侧p=0.127。03/04仅为旧窗待证组合线索，不是统计/首发PIT资格。05修正后对近邻−1.285pp、对有效利润/资产强父−3.770pp、反向也更好，关闭本估值定义。','',
      '02强父仅用原生已过期掩码的`balance_resilience`与`recurring_earnings`，目标合法且收益0.790%。05原强父的扣非利润/资产曾有5/170超龄目标，旧父值无效；修正版强父和候选同样550日掩码，净年化5.324%，旧值不得作直接收益改善证据。其他原03—05近邻、反向也有超龄目标，均以修正版替换。','',
      '| 最终有效比较 | 控制普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp |',
      '|---|---:|---:|---:|---:|---:|']
    for m in valid:
        x=m['comparisons']['control'];lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*x[k]['annual_return_gap']:+.3f}" for k in ['normal','_cost','_delay','_withdrawal','_withdrawal_cost'])+' |')
    lines+=['','| 最终有效比较 | 提款后NAV/元 | 累计提款/元 | 含提款财富/元 | 本金变化/元 | 实付分配/元 | 已发生股息税/元 | 净分配覆盖 | 储备不足日 | 被迫卖出 |',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in valid:
        w=next(x for x in m['roles'] if x['role']=='candidate_withdrawal');cash=m['cash_bridges'][0]
        lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['withdrawal_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {cash['principal_change_cny']:+,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['tax_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} | {w['reserve_breaches']} | {w['forced_sales']} |")
    lines+=['','净分配覆盖=(实际已付分配−已发生股息税)/实付提款；含提款财富=NAV+累计提款，本金变化=期末NAV−初始100万元，不能把卖出或未付应收当分配。真实交易费已进NAV。未来未售持仓税款未知，旧窗提款支付不代表永续。','',
      '## 原生全期与新规则期','',
      '所有最终有效候选的v2原生摘要涵盖969会话全期及首次形成后968会话新规则期，后者是同账户预热解释，不是独立起账。股票/国债为实际持仓市值/NAV，现金是权重；最大绝对贡献占比以绝对净贡献总额为分母，不能混为现金百分点。','',
      '| 候选 | 全期日 | 新规则期日 | 股票均值 | 国债均值 | 全期现金 | 新规则期现金 | 对控制现金差 | 最大绝对贡献占比 |',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in valid:
        item=m['item_id'];dir='candidates' if item==ITEMS[0] else 'corrected-candidates'
        a=read_json(REPORT/dir/item/'economic-review.json')['account_summary'];full=a['roles']['candidate']['periods']['full_cohort'];new=a['roles']['candidate']['periods']['new_rule'];diff=a['differences']['control']['full_cohort'];ex=m['exposures']['candidate']
        assert full['sessions']==969 and new['sessions']==968
        lines.append(f"| {item} | {full['sessions']} | {new['sessions']} | {ex.get('stocks',0):.2%} | {ex.get('government',0):.2%} | {full['mean_cash_weight']:.2%} | {new['mean_cash_weight']:.2%} | {diff['mean_cash_weight_gap']:+.2%} | {full['largest_absolute_contribution_share']:.2%} |")
    lines+=['','原生v2各角色完整持仓、现金、费用、贡献和账户差额均在对应`economic-review.json`；公共分类未知项保留unknown，不能推算未持久化的储备余额。平均股票配置约74%与真实Base约39%不同，收益差不能纯归信号。','',
      '## 科学门、计数与保全','',
      '五项均未通过独立首发PIT、未来样本、活动/功效及风险/提款全部原门；目标17次不是17次独立财报发布或有效成交。组合可能有本窗线索但无生产授权。中央N/M/R=5/5/5按经济机制去重；真实完成9次完整比较及9份复盘，旧四次机器比较仍会显示“comparable”，追加blocked注记不撤销其机器标签，父级验收须按源时效报告只认五个合法结果。','',
      f"研究角色路径{inv['role_paths']}、物理manifest{inv['physical_manifests']}、唯一账户身份{inv['unique_account_identities']}；角色声明new/reused={inv['role_declared_new']}/{inv['role_declared_reused']}，真实account_result事件new/reused={inv['actual_new_events']}/{inv['actual_reused_events']}。独立campaign root重算了原可用父/Base的部分账户，如实记新增计算；checkpoint readback不折算缓存节省。1872/1872参考原件自动继承、重算0。",'',
      '[原时效事故与逐角色影响](source-expiry-incident.md)、[辅助投影误覆盖记录](auxiliary-projection-incident.md)、[修复收益前计划](source-expiry-correction-plan.md)、[旧完整审计](receipts/source-expiry-original-audit.json)、[修复全池与目标年龄](../../artifacts/research-sessions/'+RUN+'/corrected-v2-availability.json)、[最终逐项指标](candidate-summary-final.json)、[最终账户清单](receipts/account-inventory-final.json)、[中央进度](receipts/task-progress-final.json)。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('final summary written',flush=True)

def close():
    l=ledger();l.decide({'mode':'broad_search','reason':CONCLUSION,
      'next_action':'FIRE47已结案；未来若授权新研究，应新任务48并保持真实每日Base、原科学门和继承长期参考。',
      'resume_condition':None})
    refs=[reference(REPORT/name) for name in ['README.md','candidate-summary-final.json','source-expiry-incident.md','source-expiry-correction-plan.md','auxiliary-projection-incident.md','plan.md','input-evidence.md']]
    refs += [reference(p) for p in sorted((REPORT/'receipts').glob('*.json'))]
    refs += [reference(p) for p in sorted((ROOT/'tools/research'/RUN).glob('*.py'))]
    refs += [reference(p) for p in sorted(OUT.glob('*.json')) if p.name not in ('session.json','artifact_bundle.json')]
    rec=close_session(l,evidence_refs=refs,conclusion=CONCLUSION,document_metadata={})
    write_json(REPORT/'receipts/closeout.json',rec)
    print('closed',rec['task_status'],reference(REPORT/'receipts/closeout.json')['sha256'],flush=True)

def archive():
    l=ledger();body,path,_=load_session(l);assert body['status']=='completed'
    rec=read_json(verify_ref(body['closeout_ref'],ROOT));result=read_json(verify_ref(rec['result_ref'],ROOT));p=result['delivery_progress']
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5) and len(p['candidates'])==9
    export(summarize(task_logs(body,path)),OUT/'efficiency-final')
    destroot=Path('D:/bt_shared_data/quant_research/fire47-readback');bundles={};backs={}
    for name,src in [('artifacts',OUT),('reports',REPORT),('code',ROOT/'tools/research'/RUN)]:
        bundle=l.store.freeze_tree(src);dst=destroot/(name+'-'+bundle['sha256'][:16]);manifest=read_json(l.store.resolve(bundle['sha256']))
        if not dst.exists():l.store.restore_tree(bundle['sha256'],dst)
        assert all(file_hash(dst/k)==v['sha256'] for k,v in manifest['files'].items())
        bundles[name]=bundle;backs[name]={'path':str(dst),'files':len(manifest['files'])}
        print(name,len(manifest['files']),'SHA readback passed',flush=True)
    restored=Path(backs['artifacts']['path']);seen=set();copies=0;repids=set();repcopies=0
    for mp in restored.rglob('manifest.json'):
        if mp.parent.parent.name!='accounts':continue
        m=read_json(mp)
        if 'identity' not in m:continue
        RunStore(mp.parent.parent.parent).load_account(mp.parent.name,m['identity'],required=True)
        if 'representative' in mp.parts or 'representative-correction-runtime' in mp.parts:
            repids.add(mp.parent.name);repcopies+=1
        else:seen.add(mp.parent.name);copies+=1
    inv=read_json(REPORT/'receipts/account-inventory-final.json')
    assert len(seen)==inv['unique_account_identities'] and copies==inv['physical_manifests']
    state=l.status()['state'];assert not state['lease'];pending=[k for k,v in state['trials'].items() if v['status'] in ('planned','retryable','running')];assert not pending
    proof={'run_id':RUN,'status':'completed','N':5,'M':5,'R':5,'actual_attempts':9,'attempt_reviews':9,'ready':True,
      'reference_matrix':p['reference_matrix'],'inherited_reference_replays':0,
      'unique_campaign_account_ids_readback':len(seen),'campaign_manifests_readback':copies,
      'representative_unique_ids_readback':len(repids),'representative_manifests_readback':repcopies,
      'inventory_ref':reference(REPORT/'receipts/account-inventory-final.json'),'bundles':bundles,'readbacks':backs,
      'closeout_ref':body['closeout_ref'],'storage_measurements':rec['storage_measurements'],
      'evidence_archive':rec['evidence_archive'],'lease':state['lease'],'pending':pending,'production_changes':0,
      'observed_at_utc':datetime.now(timezone.utc).isoformat(),
      'writer_handoff':'completed; parent owns independent acceptance, integration and cleanup'}
    revision=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback',proof)
    assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback')==(proof,revision)
    proof['mysql_revision']=revision;write_json(REPORT/'receipts/archive.json',proof)
    obj=l.store.stage_object(REPORT/'receipts/archive.json');l.store.register_objects([obj]);l.store.resolve(obj['sha256'])
    print({'campaign_accounts':len(seen),'physical_manifests':copies,'representative_accounts':len(repids),
      'archive_receipt_sha':obj['sha256']},flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['mark_old','progress','inventory','summary','close','archive']);args=p.parse_args();globals()[args.action]()
