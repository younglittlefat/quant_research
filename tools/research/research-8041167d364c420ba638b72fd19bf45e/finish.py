"""Whole-task verification, existing closeout, and independent NAS readback."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.continuity.session import reference,close_session,load_session,task_progress
from quant_research.continuity.contracts import verify_ref
from study_v2 import ROOT,RUN,OUT,REPORT,ledger
CONCLUSION='FIRE44完成5个合同内候选完整同cohort比较和全部6个已回测候选经济复盘；初始1项合同外部分回测及2项零执行拒绝均保留，不凑5项。1872长期参考继承、旧参考重算0；正式替代0、生产不变。'
def summary():
 rows=[read_json(p) for p in sorted((REPORT/'candidates').glob('*/metrics.json'))];assert len(rows)==5
 cash=read_json(REPORT/'cash-control-summary.json');progress=read_json(REPORT/'receipts/task-progress.json');assert progress['ready'] and (progress['N'],progress['M'],progress['R'])==(5,6,6)
 lines=['# FIRE44：合同内价格机制与会计篮子改进','',CONCLUSION,'',f'任务 `{RUN}`；100万元空仓，2022-01-04—2025-12-31，969交易日。五个合法候选均60交易日形成、原始价格和真实权益、100股整手、10bps最低5元、1% ADV；成本翻倍、T+2、提款和提款成本场景完整。真实Base bank_fire_i9a3_exdiv_reentry_margin_veto 按原daily carry。','',
 '| 候选 | 净年化收益 | 年化波动 | 最大回撤幅度 | 相对Base/pp | 相对必要控制/pp |','|---|---:|---:|---:|---:|---:|']
 for r in rows:
  c=next(x for x in r['roles'] if x['role']=='candidate');ctrl=next(x for x in r['roles'] if x['role']=='control')
  lines.append(f"| [{r['item_id']} {r['name']}](candidates/{r['item_id']}/review.md) | {100*c['annual_return']:.3f}% | {100*c['annual_volatility']:.3f}% | {-100*c['max_drawdown']:.3f}% | {100*r['base_comparison']['annual_return_gap']:+.3f} | {100*(c['annual_return']-ctrl['annual_return']):+.3f} |")
 b=next(x for x in rows[0]['roles'] if x['role']=='base:candidate');g=rows[0]['treasury_reference']['metrics']
 lines+=['',f"同源同cohort实际Base为{100*b['annual_return']:.3f}%年化收益、{100*b['annual_volatility']:.3f}%年化波动、{-100*b['max_drawdown']:.3f}%回撤幅度。继承同日期理论国债为{100*g['annual_return']:.3f}%/{100*g['annual_volatility']:.3f}%/{-100*g['max_drawdown']:.3f}%；其v2来源和理论容量豁免与新v3账户不同，仅作机会成本参考。",'',
 '| 候选 | 累计提款/元 | 期末资产/元 | 含提款财富/元 | 已付分配净税/提款 | 未满足/元 | 被迫卖出次数 |','|---|---:|---:|---:|---:|---:|---:|']
 for r in rows:
  w=next(x for x in r['roles'] if x['role']=='candidate_withdrawal');extra=next(x for x in cash if x['item_id']==r['item_id'])['cash_bridges'][0]
  lines.append(f"| {r['item_id']} | {w['withdrawal_cny']:,.2f} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {100*extra['paid_distribution_coverage']:.2f}% | {w['unmet_withdrawal_cny']:,.2f} | {w['forced_sales']} |")
 lines+=['','提款准备金固定8万元、首年4万元逐年增2%；四年已付提款不等于永续FIRE。各候选报告以实际支付日区分已付分配/应收股息、股息税/交易费，现金桥与真实股债现金暴露见cash-control-addendum.md，未将payout分红年度频次误当股息率。','',
 '03/04分别为独立动量和价值机制，同行业风险近邻同75%股票预算。06/07改进原会计父篮子的换手与价格确认，直接父公式是minrank(-应收/总资产，经营现金/流通市值)，再按当日横截面行业/规模/流动性/beta/波动残差选股；未凭名称把经营现金当已付股息。08在03/04收益前固定5+5选股，并回读两单项作取舍。五项都是已知家族variant，不因旧原件缺失宣称学术新机制。','',
 '原01/02/05设计误把部署Base的daily carry与黄金benchmark例外当成候选授权。中央候选实际只允许60日形成及股票/两国债。原01产生5个普通/成本账户后T+2期初缺前置目标而失败，随后合同审查拒绝；五账户全部复盘，N不计。原02/05零回测blocked，其冻结工作清单与分母保留。原01普通年化15.734%、波动6.907%、回撤幅度4.771%，普通结果不能弥补合同及缺失场景。共享Base后来成为可回读时追加新版部分复盘，原版原字节保持。','',
 '另保留收益前05的365日真实零付款预筛及730日年平均实付款修订；该修订最终因合同不符没有执行。holding_sessions=60的旧元数据与01/02/05真实daily mode不符，单独勘误，未修改冻结方案或伪造60日账户。','',
 '按item恢复只改本轮私有调度函数的一个loop选择器，未改公共源码、原plan、目标、账户身份、执行、审计、Base或统计门；原runtime/plan校验仍执行。每次delivery-summary只代表当次validated集合，原失败及每次摘要留存，最终分母以中央所有comparison为准。','',
 '首个合同内完整候选03的六项复盘和提款现金桥登记后才执行04；原01部分失败也先复盘。17或13个目标形成干预不等于独立统计信息次数，当前供应商版本和已暴露2022—2025不具首发PIT/未来确认资格。实际资格回执和bootstrap保留，无正式替代。','',
 '完整进度N=5、M=6、R=6，1872长期参考全部继承并整体核验，重算0。真实NAS归档及异目录回读、最终completed状态见receipts/closeout.json和archive.json。任务时间自2026-09-22T12:26:15.796128Z开始；启动前读文件时间未知；设计/会计/归档分阶段与根总时钟不相加。','',
 '入口：[补充冻结计划](supplemental-plan.md)、[原计划](plan.md)、[输入更正](input-correction.md)、[边界说明](method-boundary.md)、[元数据勘误](metadata-correction.md)、[全部完整指标](candidate-summary.json)、[原失败部分复盘](candidates/FIRE44-01/partial-review.md)、[最新部分复盘](candidates/FIRE44-01/final-partial-review.md)。']
 lines += ['', '逐项经济解释见[economic-findings.md](economic-findings.md)，实际父审查、执行失败和恢复边界见[execution-corrections.md](execution-corrections.md)，残差拟合池差见[pool-disclosure.md](pool-disclosure.md)。', '', '账户清点：105条完整角色引用，60个不同账户身份、70份账户manifest（含原01独有5个部分账户，Base/父项副本不计新身份）；代表验证另1账户。原01最终部分复盘可见5个原账户及5个共享Base角色。']
 (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8');write_json(REPORT/'candidate-summary.json',rows);print('summary written',flush=True)
def progress():
 p=task_progress(ledger());write_json(REPORT/'receipts/task-progress.json',p);print(json.dumps({k:p[k] for k in ['N','M','R','ready','reference_matrix','unbound_results']},ensure_ascii=False),flush=True)
def close():
 l=ledger();l.decide({'mode':'broad_search','reason':CONCLUSION,'next_action':'FIRE44已结案；下一新轮45。保留合同外初始失败，候选范围必须从实际constraints核对；当前无正式替代或未来确认资格，新目标再新建task继承1872参考。','resume_condition':None})
 refs=[reference(REPORT/'candidate-summary.json'),reference(REPORT/'cash-control-summary.json'),reference(REPORT/'receipts/task-progress.json')]
 refs += [reference(p) for pattern in ['*designs.json','*feasibility.json','*preflight.json','*availability.json','actual-mandate.json','yield-precheck-failure.json','pool-diagnostics.json'] for p in OUT.glob(pattern)]
 refs += [reference(p) for p in (ROOT/'tools/research'/RUN).glob('*.py')]+[reference(p) for p in (REPORT/'receipts').glob('*.json')]
 rec=close_session(l,evidence_refs=refs,conclusion=CONCLUSION);write_json(REPORT/'receipts/closeout.json',rec);print('closed',rec['task_status'],flush=True)
def archive():
 l=ledger();body,_,_=load_session(l);assert body['status']=='completed';rec=read_json(verify_ref(body['closeout_ref'],ROOT));result=read_json(verify_ref(rec['result_ref'],ROOT));p=result['delivery_progress'];assert p['ready'] and (p['N'],p['M'],p['R'])==(5,6,6)
 location=Path('D:/bt_shared_data/quant_research/fire44-readback');bundles={};backs={}
 for name,root in [('artifacts',OUT),('reports',REPORT),('code',ROOT/'tools/research'/RUN)]:
  b=l.store.freeze_tree(root);dest=location/(name+'-'+b['sha256'][:16]);manifest=read_json(l.store.resolve(b['sha256']));
  if not dest.exists():l.store.restore_tree(b['sha256'],dest)
  assert all(file_hash(dest/k)==v['sha256'] for k,v in manifest['files'].items());bundles[name]=b;backs[name]={'path':str(dest),'files':len(manifest['files'])};print(name,len(manifest['files']),'readback passed',flush=True)
 restored=Path(backs['artifacts']['path']);seen=set();manifests=0
 for campaign in ['campaign','campaign-supplemental']:
  cache=RunStore(restored/campaign/'_accounts')
  for mp in (cache.root/'accounts').glob('*/manifest.json'):
   m=read_json(mp);cache.load_account(mp.parent.name,m['identity'],required=True);seen.add(mp.parent.name);manifests+=1
 state=l.status()['state'];proof={'run_id':RUN,'status':'completed','N':5,'M':6,'R':6,'ready':True,'reference_matrix':p['reference_matrix'],'inherited_accounts_recomputed':0,'unique_account_ids_readback':len(seen),'account_manifests_readback':manifests,'bundles':bundles,'readbacks':backs,'closeout_ref':body['closeout_ref'],'storage_measurements':rec['storage_measurements'],'evidence_archive':rec['evidence_archive'],'lease':state['lease'],'pending':[k for k,v in state['trials'].items() if v['status'] in ('planned','retryable','running')],'production_changes':0,'observed_at_utc':datetime.now(timezone.utc).isoformat(),'writer_handoff':'complete; no backtest workers remain; parent owns final integration and cleanup'}
 rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback',proof);assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback')==(proof,rev);proof['mysql_revision']=rev;write_json(REPORT/'receipts/archive.json',proof);obj=l.store.stage_object(REPORT/'receipts/archive.json');l.store.register_objects([obj]);l.store.resolve(obj['sha256']);print(json.dumps({'unique_accounts':len(seen),'archive_receipt_sha':obj['sha256']}),flush=True)
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('action',choices=['summary','progress','close','archive']);args=ap.parse_args();globals()[args.action]()
