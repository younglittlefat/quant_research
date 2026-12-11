"""Original task closeout and independently restored native account verification."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json
from collections import Counter
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.adapters.research_efficiency import summarize,export
from quant_research.continuity.session import reference,task_progress,load_session,task_logs,stage_session,close_session
from quant_research.continuity.contracts import verify_ref
from study import ROOT,RUN,OUT,REPORT,ledger
CONCLUSION='FIRE45完成5个不同新候选完整同cohort比较及5/5经济复盘；1872长期参考继承并核原件，旧参考重算0。全部真实候选实施通过，正式替代0、生产不变。'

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
            roles.append({'item':rp.parent.name,'role':role,'account_id':ref['account_id'],'reused':ref['reused'],'cache_origin':ref.get('cache_origin')})
        implementations[rp.parent.name]={k:r['accounts'][k]['audit']['implementation'] for k in ['candidate','candidate_cost','candidate_delay','candidate_withdrawal','candidate_withdrawal_cost']}
    manifests=list((OUT/'campaign/_accounts/accounts').glob('*/manifest.json'))
    assert len(roles)==105 and len(implementations)==5
    assert all(v['status']=='passed' for m in implementations.values() for v in m.values())
    for mp in manifests:RunStore(OUT/'campaign/_accounts').load_account(mp.parent.name,read_json(mp)['identity'],required=True)
    counts={'role_paths':len(roles),'unique_role_account_ids':len({r['account_id'] for r in roles}),
      'campaign_manifests':len(manifests),'role_declared_new':sum(not r['reused'] for r in roles),'role_declared_reused':sum(r['reused'] for r in roles),
      'actual_account_result_events':len(events),'actual_new_events':sum(e['new_accounts'] for e in events),
      'actual_reused_events':sum(e['reused_accounts'] for e in events),'events_by_original_run':dict(Counter(e.get('original_run_id') for e in events)),
      'events_by_cache_origin':dict(Counter(e.get('cache_origin') for e in events)),
      'representative_scope':'One separate January2019 engineering replay; event counts include it if emitted. Three saved/readback copies do not imply three computations.',
      'reference_cells_inherited':1872,'inherited_reference_replays':0,
      'scope':'Actual event counts and unique identities are separate. Verified checkpoint events are repeated read-only validation, counted as reused events but not computations or new role paths.',
      'roles':roles,'events':events,'implementation_audits':implementations}
    write_json(REPORT/'receipts/account-inventory.json',counts)
    print(json.dumps({k:v for k,v in counts.items() if k not in ['roles','events','implementation_audits']},ensure_ascii=False),flush=True)

def summary():
    rows=[read_json(p) for p in sorted((REPORT/'candidates').glob('*/metrics.json'))];assert len(rows)==5
    p=read_json(REPORT/'receipts/task-progress.json');assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    inv=read_json(REPORT/'receipts/account-inventory.json')
    lines=['# FIRE45：现金支出约束、独立选股与市场广度预算','',CONCLUSION,'',
      f'任务 `{RUN}`，前轮FIRE44 `research-8041167d364c420ba638b72fd19bf45e`。100万元空仓，2022-01-04—2025-12-31，969会话；60会话形成共17期，100股整手、10bps最低5元、1% ADV，普通T+1、延迟T+2、两倍费用与两种提款场景。真实每日Base及其黄金例外仅用于Base。','',
      '| 候选 | 年化收益 | 年化波动 | 最大回撤幅度 | 相对Base/pp | 相对必要控制/pp |','|---|---:|---:|---:|---:|---:|']
    for m in rows:
        c=next(r for r in m['roles'] if r['role']=='candidate')
        lines.append(f"| [{m['item_id']} {m['name']}](candidates/{m['item_id']}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*m['comparisons']['base:candidate']['normal']['annual_return_gap']:+.3f} | {100*m['comparisons']['control']['normal']['annual_return_gap']:+.3f} |")
    lines+=['','真实Base普通收益/波动/回撤为16.643%/6.953%/4.632%。理论国债同日期参考为3.077%/1.596%/1.557%，其v2来源和理论容量豁免与本轮v3真实账户不同，仅作机会成本，不能称同源可执行无风险对照。长期1872格参考全部继承、核原件且重算0，不计本轮5项。','',
      '| 候选 | 对必要控制普通/pp | 两倍费用/pp | T+2/pp | 提款/pp | 提款加费用/pp |','|---|---:|---:|---:|---:|---:|']
    for m in rows:
        c=m['comparisons']['control'];lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*c[k]['annual_return_gap']:+.3f}" for k in ['normal','_cost','_delay','_withdrawal','_withdrawal_cost'])+' |')
    lines+=['','| 候选 | 目标干预日期数 | 块均值年化差区间 | 单侧p |','|---|---:|---|---:|']
    for m in rows:
        r=read_json(OUT/'campaign/bank_fire_cashflow/items'/m['item_id']/'result.json');q=r['inference']
        lines.append(f"| {m['item_id']} | {r['interventions']} | [{q['mean_excess_ci_low']:.3%}, {q['mean_excess_ci_high']:.3%}] | {q['one_sided_p']:.4f} |")
    lines+=['','原runner为20会话块、2000次bootstrap、seed731，对必要控制的均值差区间；与复合年化差不是同一统计量。全部为历史暴露探索窗，未执行新的独立功效计算；原12次目标干预门通过不等于统计确认。']
    lines+=['','| 候选 | 实际平均股票 | 普通总费用/元 | 提款期末资产/元 | 本金变化/元 | 净已付分配覆盖 | 被迫卖出 |','|---|---:|---:|---:|---:|---:|---:|']
    for m in rows:
        c=next(r for r in m['roles'] if r['role']=='candidate');w=next(r for r in m['roles'] if r['role']=='candidate_withdrawal');cash=m['cash_bridges'][0]
        lines.append(f"| {m['item_id']} | {m['exposures']['candidate']['stocks']:.3%} | {c['cost_cny']:,.2f} | {w['terminal_nav_cny']:,.2f} | {cash['principal_change_cny']:+,.2f} | {cash['net_paid_coverage']:.2%} | {w['forced_sales']} |")
    lines+=['','各候选提款累计164,864.32元，起始储备80,000元，首年40,000元逐年增2%；未付和储备不足按各原账户分别判断。04普通及提款加费用均出现7个储备不足日，普通最低现金76,617元；支付完成不等于储备安全。现金桥逐项区分实付分配、已发生股息税、交易费、买卖资产和资本消耗；四年支付不是永续FIRE证据。','',
      '两个已有改进、两个独立探索、一个灵活配置均为已知家族变体。原公式、强控制、经济机会和停止规则在收益前冻结；独立探索是本轮独立问题，不因关键词无命中宣称历史或学术新颖。01/05以FIRE44-03真实动量为父，02以FIRE44-06保留为父；03/04用同业规模/ADV/beta近邻，另有逆向控制。实际目标干预为17/15/17/17/17，不能替代独立发布数、成交干预或功效。每项原bootstrap保留，未新增正式统计资格。','',
      '全部五项新规则实际有成交，两必需国债均被普通及压力账户买入和持有，25份实施检查通过。不是因条件未触发而得到零收益；负结果、弱增量与宽区间分别在复盘解释。合法描述性账户仍缺首发PIT、完整2019范围和未来独立确认，5项均不得正式替代。','',
      f"账户效率：105个角色路径、{inv['unique_role_account_ids']}个唯一研究账户身份、{inv['campaign_manifests']}份研究账户manifest；角色记录new/reused={inv['role_declared_new']}/{inv['role_declared_reused']}。真实account_result事件new/reused={inv['actual_new_events']}/{inv['actual_reused_events']}，具体运行归属见回执，代表工程账户单列。共享原生campaign/_accounts按完整身份读取，身份去重和实际免重算分别报告；未添加缓存框架。TREND58曾报告111路径/69身份却111次计算，该限制不能用本lane缓存成功掩盖。",'',
      '实际266个account_result事件由66次计算（65研究账户+1代表工程账户）、40次同身份角色复用、160次已完成checkpoint重验组成。200次reused事件不能冒称省了200个新角色账户。第五项75%父与第一项父经济结果相同，但完整冻结身份不同，仍诚实记录5个新计算；未据收益相同绕过身份校验，差异原件见artifacts的parent-cache-identity-proof.json。','',
      '首项完整比较后立即完成经济复盘并登记，再执行第二项；之后也逐项复盘后继续。前轮44错误在账户后暴露候选资产/频率越界，本轮从中央合同先核合法载体、60会话形成和真实股债持仓；75%股票仅为设计选择，第五项主动改变风险预算。前轮把保留增益归于节省成本的空间，本轮通过真实成本/个股分解收窄；02仅小幅改善且延迟反转，01软极端上涨约束显著损害动量，不将它称硬排除。','',
      '错误及发现阶段：公共prepare_check错误读取FIRE快照内不存在的股票formation_features，在零账户预检发现；父修正股票snapshot路由并用真实快照及回归确认，接续同一task和时钟。私有输入probe越过2025末日，在零目标/零账户阶段发现并筛回合同截止日期；原代码与失败保留。第二项原CFO>0门槛预筛为0/17目标差，零账户撤下并用实质不同资本开支现金约束重冻；旧计划和字节保留，不计第六项。父提供公共修复及审查，没有提供候选公式或经济答案，已读首项并确认无经济纠偏。','',
      '研究没有因跨轮改变名字就获得样本外资格。01关闭当前软合成实现，02保留弱增量但不升Base，03/04与05的具体判断、未排除解释及最小改变判断证据见各卡；不依据已暴露窗口调参追赢家。','',
      '整体进度N=5、M=5、R=5，ready包括1872参考。最终中央completed及无lease/pending以[closeout](receipts/closeout.json)和[NAS独立回读](receipts/archive.json)为准。任务从2026-09-22T17:23:59.388681Z连续计时，补丁等待未重置；阶段工作量不与根历时相加，启动前时间未知。','',
      '入口：[收益前原计划](plan.md)、[第二项替代后的冻结计划](plan-v2.md)、[源输入复核](input-evidence.md)、[全指标](candidate-summary.json)、[实际new/reused事件与实施检查](receipts/account-inventory.json)、[整体进度](receipts/task-progress.json)。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');write_json(REPORT/'candidate-summary.json',rows)
    print('summary written',flush=True)

def close():
    l=ledger();l.decide({'mode':'broad_search','reason':CONCLUSION,'next_action':'FIRE45已结案；下一轮新task46。保持现有真实Base、合法候选资产/60会话形成和1872参考，已暴露窗口不作独立确认。','resume_condition':None})
    refs=[reference(REPORT/'candidate-summary.json')]+[reference(p) for p in (REPORT/'receipts').glob('*.json')]
    refs += [reference(p) for p in (ROOT/'tools/research'/RUN).glob('*.py')]
    refs += [reference(p) for p in OUT.glob('*.json') if p.name not in ['session.json','artifact_bundle.json']]
    refs += [reference(p) for p in OUT.glob('study.*.py')]
    metadata={'docs/research-efficiency-round10-requirements.md':{
      'status':'current','purpose':'用户授权Round10公共实施、验收及跨轮研究要求；在本task开始后由父main更新并随公共修复同步。',
      'retention_reason':'保留本轮实际遵循的公共版本及父集成事实；FIRE研究者未修改此文档，旧版本仍由Git/NAS及原task引用保留。',
      'related_run_ids':[RUN]}}
    rec=close_session(l,evidence_refs=refs,conclusion=CONCLUSION,document_metadata=metadata);write_json(REPORT/'receipts/closeout.json',rec)
    print('closed',rec['task_status'],flush=True)

def archive():
    l=ledger();body,path,_=load_session(l);assert body['status']=='completed'
    rec=read_json(verify_ref(body['closeout_ref'],ROOT));result=read_json(verify_ref(rec['result_ref'],ROOT));p=result['delivery_progress']
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    export(summarize(task_logs(body,path)),OUT/'efficiency-final')
    location=Path('D:/bt_shared_data/quant_research/fire45-readback');bundles={};backs={}
    for name,root in [('artifacts',OUT),('reports',REPORT),('code',ROOT/'tools/research'/RUN)]:
        b=l.store.freeze_tree(root);dest=location/(name+'-'+b['sha256'][:16]);manifest=read_json(l.store.resolve(b['sha256']))
        if not dest.exists():l.store.restore_tree(b['sha256'],dest)
        assert all(file_hash(dest/k)==v['sha256'] for k,v in manifest['files'].items())
        bundles[name]=b;backs[name]={'path':str(dest),'files':len(manifest['files'])};print(name,len(manifest['files']),'SHA readback passed',flush=True)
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
    proof={'run_id':RUN,'status':'completed','N':5,'M':5,'R':5,'ready':True,'reference_matrix':p['reference_matrix'],
      'inherited_accounts_recomputed':0,'unique_campaign_account_ids_readback':len(seen),'campaign_manifests_readback':copies,
      'representative_unique_ids_readback':len(repids),'representative_manifests_readback':repcopies,
      'account_inventory_ref':reference(REPORT/'receipts/account-inventory.json'),'bundles':bundles,'readbacks':backs,
      'closeout_ref':body['closeout_ref'],'storage_measurements':rec['storage_measurements'],'evidence_archive':rec['evidence_archive'],
      'lease':state['lease'],'pending':pending,'production_changes':0,'observed_at_utc':datetime.now(timezone.utc).isoformat(),
      'writer_handoff':'completed; parent owns final integration and cleanup after process check'}
    inv=read_json(REPORT/'receipts/account-inventory.json');assert len(seen)==inv['unique_role_account_ids'] and len(repids)==1
    rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback',proof)
    assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback')==(proof,rev)
    proof['mysql_revision']=rev;write_json(REPORT/'receipts/archive.json',proof)
    obj=l.store.stage_object(REPORT/'receipts/archive.json');l.store.register_objects([obj]);l.store.resolve(obj['sha256'])
    print(json.dumps({'campaign_accounts':len(seen),'representative_accounts':len(repids),'archive_receipt_sha':obj['sha256']}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['progress','inventory','summary','close','archive']);args=p.parse_args();globals()[args.action]()
