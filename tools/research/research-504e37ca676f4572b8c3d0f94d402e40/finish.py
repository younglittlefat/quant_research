"""FIRE46 final native-account evidence, closeout and independent NAS readback."""
from pathlib import Path
from datetime import datetime, timezone
import argparse,json
from collections import Counter
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.adapters.research_efficiency import summarize,export
from quant_research.continuity.session import reference,task_progress,load_session,task_logs,close_session
from quant_research.continuity.contracts import verify_ref
from study import ROOT,RUN,OUT,REPORT,ledger
CONCLUSION='FIRE46五个不同候选完成同cohort原生比较与5/5经济复盘，1872长期参考继承且旧格零重算；正式替代零、生产不变。'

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
    lines=['# FIRE46：自筹现金延续、行业广度与退休账户财务质量','',CONCLUSION,'',
      f'任务 `{RUN}`，中央研究轮号46，前轮FIRE45已completed。100万元人民币空仓，2022-01-04至2025-12-31的969真实会话，每60会话形成17次。候选仅准入股票与511010/511260，两债均为事前必要固定储备腿；真实每日Base及黄金例外只用于Base。原生100股整手、10bps最低5元、1% ADV、普通T+1、双费、T+2和原8%储备/首年4%逐年增2%提款合同不变。','',
      '收益前方案采用2个历史改进、2个独立经济问题、1个灵活候选，均是已知家族变体；控制、父、压力与1872格旧参考不凑数。各项目标干预实际为15/17/17/17/17次，不能当成独立发布、成交干预或功效。此前完成的FIRE45原账与精确storage检索已读，未命中不能证明新颖。','',
      '| 候选 | 年化净收益 | 波动 | 最大回撤幅度 | 相对真实Base/pp | 相对必要控制/pp | 相对直接父/pp |','|---|---:|---:|---:|---:|---:|---:|']
    for m in rows:
        c=next(r for r in m['roles'] if r['role']=='candidate');x=m['comparisons']
        lines.append(f"| [{m['item_id']} {m['name']}](candidates/{m['item_id']}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*x['base:candidate']['normal']['annual_return_gap']:+.3f} | {100*x['control']['normal']['annual_return_gap']:+.3f} | {100*x['parent']['normal']['annual_return_gap']:+.3f} |")
    lines+=['','真实每日Base普通年化16.643%、波动6.953%、回撤4.632%；五项均未同时改善Base收益风险，原资格函数全部未授权正式替代。03相对同行近邻+4.734pp仍仅自身年化0.790%，股票净贡献4,687元、两债26,045元，且单股003010盈利65,434元大于总净利；其组合差不能自动归因双财务信号。02相对静态同名篮子+0.272pp，但相对FIRE45-05个股广度父-0.242pp；600113正差31,423元仍超过对静态总净差12,983元，未解除前轮集中疑问。','',
      '| 候选 | 必要控制普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp |','|---|---:|---:|---:|---:|---:|']
    for m in rows:
        x=m['comparisons']['control'];lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*x[k]['annual_return_gap']:+.3f}" for k in ['normal','_cost','_delay','_withdrawal','_withdrawal_cost'])+' |')
    lines+=['','所有五项压力情景与直接父也在各review列出。01节省约5,015元费用但净利润少约121,636元；02低权益配置的弱静态增益仍低于直接父；03近邻差有组合线索却无法胜过Base；04/05的联合财务信号大幅落后近邻，负结果完整保留。区块bootstrap为20会话、2000抽样、seed731，对必要控制均值差区间与复合年化差口径不同；全部历史窗口已暴露，未做新的独立功效证明。','',
      '| 候选 | 提款后期末NAV/元 | 累计提款/元 | 含提款财富/元 | 本金变化/元 | 实付分配/元 | 已付股息税/元 | 净实付分配覆盖 | 交易费/元 | 储备不足日 | 被迫卖出 |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in rows:
        w=next(r for r in m['roles'] if r['role']=='candidate_withdrawal');cash=m['cash_bridges'][0]
        lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['withdrawal_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {cash['principal_change_cny']:+,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['tax_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} | {cash['trade_fee_cny']:,.2f} | {w['reserve_breaches']} | {w['forced_sales']} |")
    lines+=['','提款后的账户净资产和已提款金额分开列；含提款财富=期末NAV+累计已提款，仅用于解释财富，不把资本上涨算作分配。分配覆盖使用原生已付现金减已发生股息税除以实付提款，交易费已进NAV且不二次扣除。未来持仓潜在税款未知。各候选原生现金桥、买卖、应收与未付金额见review/metrics；四年无未付不能证明永续FIRE。05期末本金比初始少246,321元且有1次被迫卖出，净已付分配仅覆盖13.45%。','',
      '## Round11公共账户摘要v2','',
      '公共复盘对每个真实角色保留全cohort与新规则期的原生日历、分母、资产贡献、现金、费用和已付分配。下表只摘候选普通账户；实际股票/国债拆分另用原生持仓按已知代码核算。公共源未提供准入资产分类的部分保持unknown，不按代码猜测填入公共摘要；公共储备余额未持久化，不反推出余额。','',
      '| 候选 | 全期日期/会话 | 新规则期日期/会话 | 股票均值 | 国债均值 | 全期现金 | 新规则期现金 | 对必要控制现金差 | 最大绝对贡献占比 |','|---|---|---|---:|---:|---:|---:|---:|---:|']
    for m in rows:
        item=m['item_id'];a=read_json(REPORT/'candidates'/item/'economic-review.json')['account_summary'];assert a['version']==2
        full=a['roles']['candidate']['periods']['full_cohort'];new=a['roles']['candidate']['periods']['new_rule']
        diff=a['differences']['control']['full_cohort'];ex=m['exposures']['candidate']
        lines.append(f"| {item} | {full['start']}—{full['end']} / {full['sessions']} | {new['start']}—{new['end']} / {new['sessions']} | {ex.get('stocks',0):.2%} | {ex.get('government',0):.2%} | {full['mean_cash_weight']:.2%} | {new['mean_cash_weight']:.2%} | {diff['mean_cash_weight_gap']:+.2%} | {full['largest_absolute_contribution_share']:.2%} |")
    lines+=['','新规则期是2022-01-05—2025-12-31、968会话，仅从首次实际执行日起解释共同起账后的账户；全期是2022-01-04—2025-12-31、969会话。二者不是独立新cohort或样本外。真实Base全期平均现金16.191%，股票38.862%、国债24.657%、黄金20.289%；它的经济配置与候选不同，不能把候选对Base差额当纯股票信号。各经济review.json保留完整逐资产贡献和两段差表，未知类别按unknown原样保留。','',
      '## 研究判断与资格','',
      '01在同池直接父比较下节费不足以补选股路径损失；02行业聚合没有修复600113集中；03相对近邻的弱线索受债券及单股贡献限制；04销售效率/库存、05分配史/经营现金的精确定义失败。每项review分别列旧判断增强/削弱、未排除解释、改变判断的最小证据及重开边界。现有2022—2025窗口不生成独立样本；首发PIT、完整2019范围、未来确认、风险与提款门槛仍按原资格函数逐项核。没有历史领先新Base，也没有正式替代资格；生产策略、调度和资金不变。','',
      f"账户角色路径105、实际唯一研究身份{inv['unique_role_account_ids']}、manifest{inv['campaign_manifests']}；角色new/reused={inv['role_declared_new']}/{inv['role_declared_reused']}，真实account_result事件new/reused={inv['actual_new_events']}/{inv['actual_reused_events']}。checkpoint重验计reused事件，不能说每次都节省一次账户计算。单独代表七步工程账户不计研究身份与五项。旧1872/1872参考全部自动继承且重算0；理论国债同日期普通年化约3.077%仅为旧v2来源、理论容量豁免的机会成本，不当可执行无风险腿。",'',
      '首项完整结果后已先做六维经济复盘并登记，才运行第二项，其余也逐项登记。冻结前无收益预筛失败；本轮脚本与账户原件均保留。最终中央completed、无lease/pending及NAS三目录异位置逐SHA与原生账户回读由closeout、archive回执确认。','',
      '[收益前计划](plan.md)、[输入时点证据](input-evidence.md)、[全指标](candidate-summary.json)、[账户new/reused及实施检查](receipts/account-inventory.json)、[中央进度](receipts/task-progress.json)。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    write_json(REPORT/'candidate-summary.json',rows)
    print('summary written',flush=True)

def close():
    l=ledger();l.decide({'mode':'broad_search','reason':CONCLUSION,
      'next_action':'FIRE46已结案；下一轮如获授权须新task47。维持真实每日Base、合法资产/60会话形成与继承长期参考，旧窗不作独立确认。',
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
    location=Path('D:/bt_shared_data/quant_research/fire46-readback');bundles={};backs={}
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