"""Summarize, standard closeout, then independent-directory durable readback."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.continuity.session import reference,close_session,load_session
from quant_research.continuity.contracts import verify_ref
from study import ROOT,RUN,OUT,REPORT,ledger

CONCLUSION='Round8 FIRE完成5个新会计双条件variant，各11原生角色+5真实部署Base同cohort比较，所有5个经济复盘；首份先复盘再运行后续。1872长期参考自动继承且本轮不重算，结案实际再核验。所有候选未满足原科学替代资格，保留部署Base，生产不变。'

def summary():
    rows=[read_json(p) for p in sorted((REPORT/'candidates').glob('*/metrics.json'))]
    assert len(rows)==5
    lines=['# Round8 FIRE 研究结果','',CONCLUSION,'',f'任务 `{RUN}`；本金100万元，2022-01-04—2025-12-31，共969交易日，每个账户空仓开始。',
      '部署Base：bank_fire_i9a3_exdiv_reentry_margin_veto。候选与Base使用相同v3来源、真实原生现金账户、费用及执行条件。所有数值为独立原生账户实算，不缩放旧本金。','',
      '| 候选 | 年化收益 | 相对Base收益/百分点 | 年化波动 | 最大回撤 | 总成本/元 | 资格 |',
      '|---|---:|---:|---:|---:|---:|---|']
    for r in rows:
        c=next(x for x in r['roles'] if x['role']=='candidate')
        lines.append(f"| [{r['item_id']} {r['name']}](candidates/{r['item_id']}/review.md) | {100*c['annual_return']:.2f}% | {100*r['base_comparison']['annual_return_gap']:+.2f} | {100*c['annual_volatility']:.2f}% | {100*c['max_drawdown']:.2f}% | {c['cost_cny']:,.2f} | 不获正式替代 |")
    b=next(x for x in rows[0]['roles'] if x['role']=='base:candidate');g=rows[0]['treasury_reference']['metrics']
    lines += ['',f"Base普通账户年化收益{100*b['annual_return']:.2f}%、年化波动{100*b['annual_volatility']:.2f}%、最大回撤{100*b['max_drawdown']:.2f}%，总成本{b['cost_cny']:,.2f}元。完整各角色费用、税款、提款、行业匹配控制、反向控制及分年度结果在各候选复盘。",'',
      f"继承理论国债相同日期和100万元普通格，年化收益{100*g['annual_return']:.2f}%、波动{100*g['annual_volatility']:.2f}%、最大回撤{100*g['max_drawdown']:.2f}%。该格源为v2、理论期初全买豁免ADV，候选为v3且不豁免，作为机会成本单列，不当作严格同源收益增量或因果证据。",'',
      '五项属于历史会计单项的不同联合筛选变体；已读取原单项失败。minrank之后仍做行业/风险残差，不能把名称或分数解释成硬阈值、真实可分配现金或研发现金产出。没有新增百万单项父策略反事实，不把相对Base差异归因于单个新增指标。', '',
      '每候选11原生角色+5真实Base场景，共80个角色引用；Base五场景跨五候选复用，实际60个不同账户。原1872参考账户不重算，不计新候选数量。N/M/R=5/5/5；原资格函数逐项实际计算，既有统计回执保留；source-PIT和独立样本限制不放宽。','',
      '首份复盘见 receipts/FIRE-R8-01-review-order.json，登记时只有第一候选完成，后四项尚未计算；父任务已按原账户独立抽核首份。最终整体ready及参考逐格再核验以 receipts/closeout.json 指向的冻结 result.delivery_progress 为准；归档连接次数/对象数也从该真实回执读取。','',
      '计时：新任务自2026-09-21T00:32:02.728854Z开始；接手阅读至task之前约2分钟未完整计时，保持未知。history_and_design阶段包括首个代表验证/回测及首次经济复盘，其子进程另有明确账户阶段，重叠不累加。没有重启旧任务或抹掉旧缺口。','',
      '文档入口：[冻结方案](plan.md)、[候选汇总原件](candidate-summary.json)、[代表回执](receipts/representative.json)、[自动继承回执](receipts/task-start.json)。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    write_json(REPORT/'candidate-summary.json',rows)
    print('summary created',flush=True)

def close():
    l=ledger()
    body,_,_=load_session(l)
    if body['status']!='completed':
        l.decide({'mode':'broad_search','reason':CONCLUSION,
            'next_action':'Round8新任务完成后，若用户新开FIRE一轮，新建task继承完整1872长期参考；财务75%股票组合风险明显高于部署Base，优先研究有明确风险预算和数据可用性的独立方向，不能把旧五双条件继续调参冒充新机制。',
            'resume_condition':None})
    refs=[reference(REPORT/'candidate-summary.json'),reference(OUT/'designs.json'),reference(OUT/'availability.json')]
    refs += [reference(p) for p in sorted((ROOT/'tools/research'/RUN).glob('*.py'))]
    refs += [reference(p) for p in sorted((REPORT/'receipts').glob('*-review-order.json'))]
    receipt=close_session(l,evidence_refs=refs,conclusion=CONCLUSION)
    write_json(REPORT/'receipts/closeout.json',receipt)
    print(json.dumps({'task_status':receipt['task_status'],'storage_measurements':receipt.get('storage_measurements'),
        'evidence_archive':receipt.get('evidence_archive'),'result_ref':receipt['result_ref']},ensure_ascii=False),flush=True)

def archive():
    l=ledger();body,_,_=load_session(l);assert body['status']=='completed'
    receipt=read_json(verify_ref(body['closeout_ref'],ROOT));result=read_json(verify_ref(receipt['result_ref'],ROOT));p=result['delivery_progress']
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    location=Path('D:/bt_shared_data/quant_research/round8-fire-readback');bundles={};backs={}
    for name,root in [('artifacts',OUT),('reports',REPORT),('code',ROOT/'tools/research'/RUN)]:
        b=l.store.freeze_tree(root);dest=location/(name+'-'+b['sha256'][:16]);m=read_json(l.store.resolve(b['sha256']))
        if not dest.exists():l.store.restore_tree(b['sha256'],dest)
        assert all(file_hash(dest/k)==v['sha256'] for k,v in m['files'].items())
        bundles[name]=b;backs[name]={'path':str(dest),'files':len(m['files'])};print(name,len(m['files']),'readback passed',flush=True)
    restored=Path(backs['artifacts']['path']);cache=RunStore(restored/'campaign/_accounts');seen=set()
    for f in (restored/'campaign/bank_fire_cashflow/items').glob('*/result.json'):
        r=read_json(f)
        for a in {**r['accounts'],**r['base_accounts']}.values():
            if a['account_id'] not in seen:cache.load_account(a['account_id'],a['identity'],required=True);seen.add(a['account_id'])
    assert len(seen)==60
    state=l.status()['state']
    proof={'run_id':RUN,'status':'completed','N':p['N'],'M':p['M'],'R':p['R'],'ready':p['ready'],
        'reference_matrix':p['reference_matrix'],'new_unique_accounts_readback':len(seen),'inherited_accounts_recomputed':0,
        'bundles':bundles,'readbacks':backs,'closeout_ref':body['closeout_ref'],'storage_measurements':receipt['storage_measurements'],
        'evidence_archive':receipt['evidence_archive'],'lease':state['lease'],
        'pending':[k for k,v in state['trials'].items() if v['status'] in ('planned','retryable','running')],
        'production_changes':0,'writer_handoff':'after this archive receipt, stop writing until parent requests changes',
        'observed_at_utc':datetime.now(timezone.utc).isoformat()}
    rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback',proof)
    assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback')==(proof,rev)
    proof['mysql_revision']=rev
    write_json(REPORT/'receipts/archive.json',proof)
    obj=l.store.stage_object(REPORT/'receipts/archive.json');l.store.register_objects([obj]);l.store.resolve(obj['sha256'])
    print(json.dumps({'readback_unique_accounts':len(seen),'receipt_sha256':obj['sha256'],'mysql_revision':rev},ensure_ascii=False),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['summary','close','archive']);args=ap.parse_args();globals()[args.action]()
