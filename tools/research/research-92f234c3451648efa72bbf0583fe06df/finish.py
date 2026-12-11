"""Summarize, standard closeout, then independent-directory durable readback."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.continuity.session import reference,close_session,load_session
from quant_research.continuity.contracts import verify_ref
from study_v3 import ROOT,RUN,OUT,REPORT,ledger

CONCLUSION='FIRE研究43完成五个不同候选，2个风险分配改进、2个独立配置探索、1个预固定组合；真实Base与必要对照同cohort、全部经济复盘。1872长期参考自动继承且本轮重算0，原来源/未来资格和生产保持。'

def summary():
    rows=[read_json(p) for p in sorted((REPORT/'candidates').glob('*/metrics.json'))];assert len(rows)==5
    lines=['# FIRE研究43：风险分配与独立配置结果','',CONCLUSION,'',f'任务 `{RUN}`；100万元各账户空仓，2022-01-04—2025-12-31，共969交易日。研究43不同于工程Round9。',
      '全部使用v3原始行情/真实权益与现金账户，60交易日形成，T+1、100股整手、10bps最低5元、1% ADV。真实部署Base bank_fire_i9a3_exdiv_reentry_margin_veto 仍按原每日carry；候选成本翻倍、T+2与原提款情景齐全。研究资金不是生产资金。','',
      '| 候选 | 年化收益 | 相对Base/pp | 年化波动 | 最大回撤 | 控制收益差/pp | 普通总费用/元 |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        c=next(x for x in r['roles'] if x['role']=='candidate');ctrl=next(x for x in r['roles'] if x['role']=='control')
        lines.append(f"| [{r['item_id']} {r['name']}](candidates/{r['item_id']}/review.md) | {100*c['annual_return']:.3f}% | {100*r['base_comparison']['annual_return_gap']:+.3f} | {100*c['annual_volatility']:.3f}% | {100*c['max_drawdown']:.3f}% | {100*(c['annual_return']-ctrl['annual_return']):+.3f} | {c['cost_cny']:,.2f} |")
    b=next(x for x in rows[0]['roles'] if x['role']=='base:candidate');g=rows[0]['treasury_reference']['metrics']
    lines += ['',f"真实Base普通收益/波动/最大回撤{100*b['annual_return']:.3f}%/{100*b['annual_volatility']:.3f}%/{100*b['max_drawdown']:.3f}%。继承的同日期理论国债为{100*g['annual_return']:.3f}%/{100*g['annual_volatility']:.3f}%/{100*g['max_drawdown']:.3f}%；后者v2与新账户v3不同，并独有理论容量豁免，单列机会成本，不能当严格同源增量。",'',
      '| 候选 | 累计提款/元 | 期末资产/元 | 含提款财富/元 | 未满足/元 | 储备不足日 | 被迫卖出次数 |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        w=next(x for x in r['roles'] if x['role']=='candidate_withdrawal')
        lines.append(f"| {r['item_id']} | {w['withdrawal_cny']:,.2f} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {w['unmet_withdrawal_cny']:,.2f} | {w['reserve_breaches']} | {w['forced_sales']} |")
    lines += ['','提款采用原8万元准备金、首年4万元支出每年加2%；提款率与策略目标现金是两个概念。能连续提完四年不意味着收益足以无限支持FIRE：本金、股息、债券及卖出现金可以共同支付；总财富和期末资产必须一起看，短历史不能证明永续退休。','',
      '前两项必要控制为同股固定25%等权，直接父项同源百万75%股票；第三为行业/规模/流动性/beta近邻，第四为两债各42.5%，第五为独立两项控制各半并与单项比较。每候选保留原11角色、父项5场景、真实Base5场景；相同身份账户复用，不用账户角色或压力场景凑五个候选。完整普通/费用/延迟/提款风险和独特结论见逐候选复盘。','',
      '五候选如实为已知机制家族的variant，两个独立方向脱离Base与会计双指标选股，独立不等于学术首创。第1项是Σw×vol120完全相关风险代理，不是协方差预测；第2项逆vol120，不是下行半方差。vol120按历史调整收益rolling(120,min_periods=100).std()*sqrt(252)，payout为过去3财政年已实施分红年度数/3，不是股息率。原源代码副本SHA与manifest code_hash一致。','',
      '原63日股票风险版本因原生行情缺格在目标阶段停止，0账户；未填零、删股票、缩cohort或重置研究号。保留plan.md/study.py及失败，收益前input-correction.md、study_v3.py与designs-v3/feasibility-v3为实际执行定义。17项实际目标干预不等于17个独立发布或统计功效；资格函数与bootstrap实际回执分列。','',
      '原样本全部已暴露，source-PIT、完整2019起点候选数据和未来确认不足，全部无正式替代资格。负结果只约束本次实现，不能据此否定全部防守/低波/国债机制。未依据结果修改方向/窗口/配比。','',
      '首个候选完整经济复盘登记后才开始第二项；各项研究轮号43，下一新task44。N/M/R=5/5/5；1872参考自动接续/整体closeout再核验，本轮旧参考重算0。NAS异目录回读与最终completed状态见receipts/closeout.json及archive.json。','',
      '时间自2026-09-22T08:15:31.320Z起；此前接手阅读未计入原任务时钟，保持未知。设计/阅读父span包括子过程，不与子阶段耗时相加。','',
      '完整账户为105个角色引用、60个不同账户；未将复用控制/父项/情景重复计候选。每项补充现金桥、已付分配覆盖和父控制压力差见该候选cash-control-addendum.md及cash-control-details.json。', '',
      'v3相对v2只把最后实际来源/目标预检事件卡纳入执行，经济定义不变。原v1/v2设计和card保持历史原件，实际campaign绑定designs-v3/feasibility-v3与study_v3。', '',
      '证据：[原冻结方案](plan.md)、[输入缺口更正](input-correction.md)、[完整候选指标](candidate-summary.json)、[代表验证](receipts/representative.json)。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');write_json(REPORT/'candidate-summary.json',rows);print('summary created',flush=True)

def close():
    l=ledger()
    body,_,_=load_session(l)
    if body['status']!='completed':
        l.decide({'mode':'broad_search','reason':CONCLUSION,
            'next_action':'FIRE43已完成，下一新用户轮次新建task继承1872参考及研究44；已暴露窗口不作未来资格。先读本轮实际风险/现金/提款取舍，不按负结果微调阈值；有新经济依据再选择独立方向。',
            'resume_condition':None})
    refs=[reference(REPORT/'candidate-summary.json'),reference(REPORT/'cash-control-summary.json'),reference(OUT/'designs-v3.json'),reference(OUT/'feasibility-v3.json'),reference(OUT/'target-preflight.json'),reference(REPORT/'receipts/source-feature-definition.py'),reference(REPORT/'receipts/representative.json')]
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
    location=Path('D:/bt_shared_data/quant_research/round9-fire-readback');bundles={};backs={}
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
    assert len(seen)>=45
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
