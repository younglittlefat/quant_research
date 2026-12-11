from common import *
import sys,json,shutil
from quant_research.adapters.storage import RunStore

def definitions():return read_json(ART/'active-designs.json')['definitions']
def files():return [p for p in CODE.iterdir() if p.is_file()]
def pending(s):return {k:t['status'] for k,t in s['trials'].items() if t['status'] in ('planned','retryable','running')}

def summary():
 l=MySQLResearchLedger(LANE,workspace=ROOT);progress=session.task_progress(l);rows=[];ids=set();new=reused=0
 for d in definitions():
  f=ART/'candidates'/d['item_id'];e=f/'evaluation';v=read_json(e/'development-review.json');accounts=read_json(e/'accounts.json');judgment=read_json(REPORT/'candidates'/d['item_id']/'current-judgment.json');r=read_json(e/'result.json')
  for x in accounts.values():ids.add(x['account_id']);reused+=int(x['reused']);new+=int(not x['reused'])
  rows.append({'item_id':d['item_id'],'name':d['name'],'judgment':judgment,'result_ref':ref(e/'result.json'),'review_ref':ref(REPORT/'candidates'/d['item_id']/'review.md'),'bundle':read_json(f/'evaluation-receipt.json')['bundle'],'accounts':{role:{k:x[k] for k in ('account_id','manifest_sha256','reused','cache_origin')} for role,x in accounts.items()},'accounts_ref':ref(e/'accounts.json'),'metrics':v['roles'],'comparisons':v['comparisons'],'scientific_gates':r['gates'],'complete':r['descriptive_comparison_complete']})
 matrix={'run_id':RUN,'round_number':246,'batch_round':'2/10','comparisons':5,'formal_role_paths':sum(len(x['accounts']) for x in rows),'formal_unique_account_ids':len(ids),'actual_new_role_paths':new,'actual_reused_role_paths':reused,'rows':rows};write_json(REPORT/'receipts/economic-matrix.json',matrix);write_json(REPORT/'acceptance-progress.json',progress)
 lines=['# 自适应ETF第246轮：第2/10轮交付','',f"五个不同完整候选、每项四角色×三情景，共{matrix['formal_role_paths']}角色路径、{len(ids)}唯一账户ID；执行回执实际new/reused={new}/{reused}。中央N/M/R={progress['N']}/{progress['M']}/{progress['R']}，ready={progress['ready']}，全部有账尝试复盘率{progress['economic_review_rate']}。真实609日2021-07-01—2023-12-29、5万元空仓、44ETF Base、100份整手/最低5元佣金；普通5bps T+1、成本20bps T+1、延迟5bps T+2。此窗已曝光，五项均未通过原科学门，不能替代生产。",'', '|候选|情景|净年化|波动|最大回撤|对Base差pp|对主要控制差pp|对固定差pp|','|---|---|---:|---:|---:|---:|---:|---:|']
 for row in rows:
  for s in ('normal','cost','delay'):
   v=row['metrics']['information:'+s]['metrics'];g=row['comparisons'];lines.append(f"|{row['item_id']}|{s}|{v['annual_return']*100:.3f}%|{v['annual_volatility']*100:.3f}%|{v['max_drawdown']*100:.3f}%|{g['deployed:'+s]['annual_return_gap']*100:+.3f}|{g['matched:'+s]['annual_return_gap']*100:+.3f}|{g['fixed:'+s]['annual_return_gap']*100:+.3f}|")
 for row in rows:lines+=['',row['item_id']+' '+row['name']+'：'+row['judgment']['decision']+' 详情见[candidate review](candidates/'+row['item_id']+'/review.md)。']
 lines += ['', '02净贡献补注：普通新规则段相对固定各半，MID +1583.90元、RED -1615.05元，合计约-31.15元；这些已包含429.57元实际费用差，费用差只作解释，不能再扣。原正式复盘字节保留，详见两份precision-note附注。', '', 'matched精确父01/02为旧冻结代码在当前相同来源26796单元重放目标差0，不是旧目标文件字节身份。01/04 fixed为同TEN核心六行业等权；02固定MID/RED各半；03商品各1/3；05固定CN/RED各半。全部必要控制原生账和具体风险/现金/费用/贡献进入复盘，不只比较弱父。封顶前同Base名义gross，独立完整44Cov63封顶后仓位现金不同。', '', '原12目标/有效事件、42活动收益日、1pp80%功效和收益/Sharpe/风险/压力、PIT/容量/未来252新日确认不变。matched目标事件10/5/10/10/11在收益前已不足12。目标状态、实际买卖、持有日、主导切换和统计事件分开；03归一RC是目标层预测贡献，不是实持/实现风险份额。', '', '来源：报价快照全表42码，其中与44收益列交集36码、其余6报价码不在44收益列不可纳入；44收益列有8码无当前报价，继承Base旧执行来源/桥接缺口另保留。28全窗预核仅来源子集；本轮13直接载体含三商品。能化前62日eligible失格、豆粕含2021-12-21中段失格均保留，observed/eligible不同。三商品共同63真实observed/当日eligible/求解条件，否则全部研究角色Base；原执行日价格/量准入另按原生时钟。未新准入宏观family、不填值。来源、权限与精确历史SHA见plan及source-history receipts；有界历史截断/未命中、旧首发/PIT/开盘容量/历史目标完整部署等价原缺口不倒填。', '', '真实错误：首次盲目标工具误读prepare_check的passed字段，KeyError发生于0trial/0comparison/0account，原probe-before-status-fix及probe日志保留；仅改读取status成功，不变经济定义。SLSQP中间步clip RuntimeWarning和pandas fillna FutureWarning保留，不能称零警告。02机制审计初版按initialize标签误记首期0次，正式复盘前保留原件、按真实首有效状态纠正为1次；36后续接受另计。另有若干只读历史路径/rg通配定位错误，不产生正式trial或账户；其工具输出与路径修正保持。收益前v1/v2及父最后02abs差/首有效初始化澄清保持，收益后未改provider/参数/控制。', '', '验证：公共未改版本28passed/1skipped复用；私有初始5passed；新增2项单位/状态失效点，最终7项套件passed（非新增7项），共3次pytest：5passed、1failed/6passed、7passed。中次失败仅合成尺度没有跨开预期费用门槛，随后调整测试fixture并保留原件/实际时点，provider和有效账户不变。实际控制字符/py_compile/pytest命令、返回码、stdout/stderr及唯一basetemp在本ART归档。417日前缀所有研究角色相等、每项主要与固定控制真实差、必要首次整手通过；不是科学资格通过。NAS五原生bundle每个异目录逐member SHA、manifest和609日账回读；支持全部原件另归档回读。中央closeout与最终时钟见receipts/closeout.json。', '', '隔离branch codex/aer-ten-20261002-02，worktree D:/git/quant-research-aer-ten-20261002-02；仅提交本轮reports/tools。全部临时/pytest/compile/readback目录在本run ART，不清理、不搬迁、不merge，交父验收保全。']
 (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:matrix[k] for k in ('comparisons','formal_role_paths','formal_unique_account_ids','actual_new_role_paths','actual_reused_role_paths')},ensure_ascii=False))

def readback():
 l=MySQLResearchLedger(LANE,workspace=ROOT);rows=[];ids=set();paths=0
 with session.session_scope(l) as timer,timer.stage('account_nas_readback'):
  for d in definitions():
   item=d['item_id'];f=ART/'candidates'/item;bundle=read_json(f/'evaluation-receipt.json')['bundle'];dest=ART/'independent-readback'/item;restored=l.store.restore_tree(bundle['sha256'],dest);members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(dest/n)==x['sha256'] for n,x in members.items());accounts=read_json(dest/'accounts.json');assert len(accounts)==12;store=RunStore(dest/'run');checked=[]
   for role,x in sorted(accounts.items()):
    tables,manifest=store.load_account(x['account_id'],x['identity'],required=True);assert len(tables['daily_equity'])==609 and manifest['audit']==x['audit'];mp=dest/'run/accounts'/x['account_id']/'manifest.json';assert file_hash(mp)==x['manifest_sha256'];ids.add(x['account_id']);checked.append({'role':role,'account_id':x['account_id'],'manifest_sha256':file_hash(mp),'sessions':609,'run_reused':x['reused'],'cache_origin':x['cache_origin']})
   paths+=len(accounts);rows.append({'item_id':item,'bundle':bundle,'restore':restored,'files_verified':len(members),'accounts':checked})
  progress=session.task_progress(l);assert progress['N']>=5 and progress['M']==progress['R'] and progress['ready'];matrix=read_json(REPORT/'receipts/economic-matrix.json');assert matrix['formal_role_paths']==paths and matrix['formal_unique_account_ids']==len(ids);write_json(REPORT/'acceptance-progress.json',progress);write_json(REPORT/'receipts/account-readback.json',{'run_id':RUN,'formal_comparisons':rows,'formal_role_paths':paths,'formal_unique_account_ids':len(ids),'all_native_members_hash_checked':True,'all_native_accounts_loaded':True,'scope':'All5 bundle restored distinct directories, every member/native manifest SHA and609 equity/audit loaded; no account recalculation'})
 print(json.dumps({'comparisons':len(rows),'role_paths':paths,'unique_ids':len(ids),'N':progress['N'],'M':progress['M'],'R':progress['R'],'ready':progress['ready']}))

def support():
 suffix=sys.argv[2] if len(sys.argv)>2 else '';assert suffix in ('','-close-repair01');label='support-archive'+suffix
 l=MySQLResearchLedger(LANE,workspace=ROOT);dest=ART/label;assert not dest.exists();paths=files()+[p for p in REPORT.rglob('*') if p.is_file()]+[p for p in ART.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
 for sub in ('restored-originals','representative'):
  paths += [p for p in (ART/sub).rglob('*') if p.is_file()]
 for sub in ART.iterdir():
  if sub.is_dir() and (sub.name.startswith('compile-') or sub.name.startswith('pytest-')):paths += [p for p in sub.rglob('*') if p.is_file()]
 for folder in (ART/'candidates').iterdir():paths += [p for p in folder.iterdir() if p.is_file()]
 paths=list(dict.fromkeys(paths));mapping=[]
 with session.session_scope(l) as timer,timer.stage('support_nas_readback'):
  for src in paths:
   rel=src.relative_to(ROOT);target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target);mapping.append({'path':str(src),'bundle_member':rel.as_posix(),'sha256':file_hash(src)})
  write_json(dest/'path-map.json',mapping);bundle=l.store.freeze_tree(dest);restored=l.store.restore_tree(bundle['sha256'],ART/'independent-readback'/('support'+suffix));members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(Path(restored['path'])/n)==x['sha256'] for n,x in members.items());deps={}
  def collect(v):
   if isinstance(v,dict):
    if isinstance(v.get('path'),str) and isinstance(v.get('sha256'),str):
     p=Path(v['path'])
     if p.is_file():assert file_hash(p)==v['sha256'],p;deps[(str(p),v['sha256'])]=v
    for x in v.values():collect(x)
   elif isinstance(v,list):
    for x in v:collect(x)
  for name in ('source-audit.json','history-readback.json','history-supplement.json','exact-legacy-readback.json'):collect(read_json(ART/name))
  for d in definitions():
   f=ART/'candidates'/d['item_id'];collect(read_json(f/'registered-plan.json'));collect(read_json(f/'providers-final.json'))
  staged=[l.store.stage_object(Path(v['path']),v['sha256']) for v in deps.values()];l.store.register_objects(staged);l.store.resolve_many(v['sha256'] for v in deps.values());write_json(REPORT/('receipts/'+label+'.json'),{'bundle':bundle,'readback':restored,'files':len(mapping),'frozen_dependencies_verified':list(deps.values()),'scope':'Own all code/plans/failures/source/exacthistory/probes/QA/logs/reviews preserved; historical missing provenance stays unknown'})
 print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(mapping),'dependencies':len(deps)}))

def close():
 prefix=sys.argv[2] if len(sys.argv)>2 else 'final-close';assert prefix in ('final-close','closeout-retry-01');active={'session.json','timing.jsonl','timing-links.jsonl',prefix+'.stdout.txt',prefix+'.stderr.txt',prefix+'.started.json'}
 l=MySQLResearchLedger(LANE,workspace=ROOT);p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];state=l.status()['state'];assert not state['lease'] and not pending(state);refs=[ref(x) for x in REPORT.rglob('*') if x.is_file()]+[ref(x) for x in files()]+[ref(x) for x in ART.iterdir() if x.is_file() and x.name not in active]+[ref(ART/'candidates'/d['item_id']/'evaluation-receipt.json') for d in definitions()];refs=list({(x['path'],x['sha256']):x for x in refs}.values());metadata={x.relative_to(ROOT).as_posix():{'status':'historical','purpose':'AER246第2/10轮已曝光研究：'+x.name,'retention_reason':'保留收益前方案/来源/全部实际账户/复盘/错误和资格边界'} for x in REPORT.rglob('*.md')};receipt=session.close_session(l,evidence_refs=refs,conclusion='AER246第2/10轮五不同经济候选四角色三情景全部完成、所有有账尝试100%复盘，N/M/R='+str(p['N'])+'/'+str(p['M'])+'/'+str(p['R'])+' ready='+str(p['ready'])+'；60角色路径、原门失败保持，无部署候选。支持与原生NAS异目录SHA回读、私有QA及真实日志完成，0lease/0pending。生产未改；交父验收合main保全，不开启下一轮。',document_metadata=metadata);write_json(REPORT/'receipts/closeout.json',receipt);state=l.status()['state'];assert not state['lease'] and not pending(state);write_json(REPORT/'receipts/final-central-status.json',{'lease':state['lease'],'pending_trials':pending(state),'task':RUN,'closed':True,'final_clock':receipt.get('final_clock')});print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},ensure_ascii=False))
if __name__=='__main__':{'summary':summary,'readback':readback,'support':support,'close':close}[sys.argv[1]]()