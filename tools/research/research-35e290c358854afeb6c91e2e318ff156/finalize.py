from common import *
import sys,json,shutil
from quant_research.adapters.storage import RunStore,Snapshot

def definitions():return read_json(ART/'frozen-designs.json')['definitions']
def own_files():return [p for p in CODE.iterdir() if p.is_file()]
def pending(s):return {k:t['status'] for k,t in s['trials'].items() if t['status'] in ('planned','retryable','running')}

def summary():
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('economic_summary'):
  progress=session.task_progress(l);assert progress['N']>=5 and progress['M']==progress['R'] and progress['ready'];rows=[];ids=set();new=reused=0
  for d in definitions():
   f=ART/'candidates'/d['item_id'];rp=REPORT/'candidates'/d['item_id'];v=read_json(f/'evaluation/development-review.json');r=read_json(f/'evaluation/result.json');acc=read_json(f/'evaluation/accounts.json')
   for a in acc.values():ids.add(a['account_id']);reused+=int(a['reused']);new+=int(not a['reused'])
   rows.append({'item_id':d['item_id'],'name':d['name'],'judgment':read_json(rp/('current-judgment-addendum.json' if (rp/'current-judgment-addendum.json').exists() else 'current-judgment-adopted.json' if (rp/'current-judgment-adopted.json').exists() else 'current-judgment.json')),'review_ref':ref(rp/'review.md'),'bundle':read_json(f/'evaluation-receipt.json')['bundle'],'accounts':{k:{z:a[z] for z in ('account_id','manifest_sha256','reused','cache_origin')} for k,a in acc.items()},'metrics':v['roles'],'comparisons':v['comparisons'],'scientific_gates':r['gates'],'full_candidate_replay_allowed':r['full_candidate_replay_allowed'],'complete':r['descriptive_comparison_complete']})
  matrix={'run_id':RUN,'round_number':251,'batch_round':'7/10','comparisons':len(rows),'formal_role_paths':sum(len(x['accounts']) for x in rows),'formal_unique_account_ids':len(ids),'actual_new_role_paths':new,'actual_reused_role_paths':reused,'rows':rows};write_json(REPORT/'receipts/economic-matrix.json',matrix);write_json(REPORT/'acceptance-progress.json',progress)
  lines=['# 自适应ETF AER251：第7/10轮交付','',f"五项不同经济问题完成三情景，N/M/R={progress['N']}/{progress['M']}/{progress['R']}，ready={progress['ready']}，六项复盘率{progress['economic_review_rate']}。正式{matrix['formal_role_paths']}角色路径、{len(ids)}唯一ID，实际new/reused={new}/{reused}。另一个A196-02七步历史代表诊断单列，不是候选或Base。",'', '609已曝光官方会话2021-07-01—2023-12-29；50000空仓/100份整手/最低5元/真实每日Base/原Basepolicy。普通5bpsT+1、成本20bpsT+1（3比例佣金或最低5元+17滑点）、延迟5bpsT+2，20bps不重复加费。44列真实风险封顶与合同准入保持。收益与波动为年化百分数、回撤为负百分数、差为pp。','', '|候选|情景|收益|波动|回撤|对Base差|对主matched差|对TEN差|','|---|---|---:|---:|---:|---:|---:|---:|']
  for row in rows:
   for scenario in ('normal','cost','delay'):
    z=row['metrics']['information:'+scenario]['metrics'];g=row['comparisons'];lines.append(f"|{row['item_id']}|{scenario}|{z['annual_return']*100:.3f}%|{z['annual_volatility']*100:.3f}%|{z['max_drawdown']*100:.3f}%|{g['deployed:'+scenario]['annual_return_gap']*100:+.3f}|{g['matched:'+scenario]['annual_return_gap']*100:+.3f}|{g['ten:'+scenario]['annual_return_gap']*100:+.3f}|")
  for row in rows:
   item=row['item_id'];entry='candidates/'+item+'/';lines+=['',item+' '+row['name']+'：'+row['judgment']['decision']+' 见[正式六项复盘]('+entry+'review.md)'+('、[父校准经济附注]('+entry+'economic-addendum.md)' if (REPORT/entry/'economic-addendum.md').exists() else '')+('、[采用估计附注]('+entry+'adopted-objective-addendum.md)' if (REPORT/entry/'adopted-objective-addendum.md').exists() else '')+'、[机制原账审计]('+entry+'mechanism-audit.json)、[零仓分母]('+entry+'zero-holding-summary.json)。']
  lines+=['','收益前父完整审读五项草案，纠正DOM定义、历史归因、份额区间/拆分与宏观15:00端点后冻结；首项正式复盘经父实际审读后继续后四项。调整为三个已有家族问题和两个独立风险问题，均按历史variant而非声称学术新机制。所有控制已曝光不计新N。','', '01明确限制本cohort真实Base内地权益五只510300/510500/512100中证1000/510880/515000；压缩同时改变风格/行业、风险cap及现金，不能把费用差称纯执行因果。matched逐元素等于真实每日Base。02最大预测分散率对精确同源滚动ERC/逆波/固定20/60/20/单腿；ERC实际目标重放见原件。04 LP最小63日最大单日组合损失对同池GMV/固定/单腿，是不同于分散率的尾部问题。每天fresh统计只证输入就绪，实际采用解只在selection_updated，raw_estimation_date和adopted_estimation_metadata绑定采用日；非更新日fresh最优指标不解释旧raw。','', '03原总份额单位万份，log增长扣已知且已发生分拆倍率，绝不在已调整flow_fraction二次扣；前后底层日期严格相邻官方会话，同区间ETF总收益配对，前63训练/后20评分。交集83末端两腿再次fresh检查。残差不等外生需求/市场意外/因果。实际两腿选择、各自买入/持有、篮子/主导变化与独立目标/有效事件分别核。05美国实际利率/通胀补偿按每ETF区间左右各自15:00可知端点取差，保存公布/基础日期；不使用当日23:59新数据解释15:00前收益。优化降低拟合因子方差，不保证全部风险最小或预测；完整44风险cap及价格GMV/各半/单腿必要控制保留，能化不是纯原油/全通胀保险。','', '原四门仅Base/matched普通及成本：12目标/有效、42活动、1pp80%功效、年化+1pp/Sharpe+.1/风险不增保持。目标状态、形成日、20会话目标事件、真实成交、活动收益日及功效单位不同。T+2有效事件/功效原未执行；20bps合并T+2后续原要求未执行。首发PIT/精确开盘容量/未来预登记252新日缺口保留，完整描述账户不自动替代。','', '来源44收益/42报价/36交集/28旧预核是不同审计分母；ActualDailyETF合并Base报价，预核子集不是合同许可池。原revision/SHA复用，新增只核必要单位/区间/时点。source-only份额83有效515形成日、15点因子63秩3有效546日，只是来源能力，不是共同ready或独立事件。Base609日gross全部1，无事后现金sweep空间。静态控制共用本项warmup/fallback，所以TEN用本项原账。','', '原source_audit v1把RangeIndex误当日期，产生1970缺失误判；v2用trade_date核真实609/44，原10交集仅42quotes与Base稀疏前缀而非合同交集。bootstrap原record层级错误源与v2纠正回执保留、v2核前驱中央completed5/5/5和0lease/pending；首次未单独保存原CLI日志，工具输出与未知精确阶段时长不冒称原SHA磁盘日志。首目标前static角色map缺项，原冻结map/analyze保留，v2追加关联及两腿实买/实持检查；经济定义未改。8项核心边界和2项共同端点/角色映射测试通过，唯一未存在basetemp与旧SHA留存，扫描/编译见QA；FutureWarning日志保留。公共经济引擎、合同、环境未改，4083ac7基点继承28passed/1skipped基线。','', '原账正目标零仓与无正目标分开，actualNAV/T+1rawopen/整手floor/原政策订单及最近3真实成交日期核全历史；初始5万元Tclose一手可行不保证以后成交。support只按实际本轮manifest计source/member/path-map，同名artifact_bundle.json排除后原SHA单独回读；活日志等写完再快照，结案时钟未知部分不倒填。所有既有来源、冻结字节、失败原件、账户/复盘与QA NAS异目录完整核。03聊天总94误称起始已更正；正式原文始终按receipt为85起始+9中途。仅本run reports/tools提交，交父验收合main及D盘整体保全，不merge/搬迁/删除/开第8轮。']
  lines+=['','05新规则段TEN正持仓0日、源新买0笔而净贡献−25.7846元，来自初始切换退出而非中途fallback：2021-09-30原持400份、市值45972元（114.93）；2021-10-08按9/30信号卖400份，原成交价114.923、费用22.9846元，价格差−2.80加费用−22.9846。持仓日统计取收盘退出后状态，不表示无退出成交或贡献。该说明按既有普通原账，未新增账户；05原复盘与机制原件保持。']
  lines+=['','证据导航：[冻结研究计划](plan.md)、[经济矩阵与原四门](receipts/economic-matrix.json)、[账户NAS完整回读](receipts/account-readback.json)、[来源与代码归档](receipts/support-archive.json)、[质量与失败原件](receipts/final-quality-and-failure-inventory.json)、[结案与真实时钟](receipts/closeout.json)、[结案后原SHA回读](receipts/final-receipts-readback.json)、[归档计数](receipts/archive-completion.json)。结案后回执使用各自新SHA，冻结计划、原review和附注保持原字节。']
  (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n');print(json.dumps({k:matrix[k] for k in ('comparisons','formal_role_paths','formal_unique_account_ids','actual_new_role_paths','actual_reused_role_paths')}))

def readback():
 l=MySQLResearchLedger(LANE,workspace=ROOT);rows=[];ids=set();paths=0
 with session.session_scope(l) as timer,timer.stage('account_nas_readback'):
  for d in definitions():
   item=d['item_id'];f=ART/'candidates'/item;bundle=read_json(f/'evaluation-receipt.json')['bundle'];dest=ART/'independent-readback'/item;restored=l.store.restore_tree(bundle['sha256'],dest);members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(dest/n)==x['sha256'] for n,x in members.items());acc=read_json(dest/'accounts.json');assert len(acc)==len(read_json(f/'providers-final.json'))*3;store=RunStore(dest/'run');checked=[]
   for k,a in acc.items():
    tables,manifest=store.load_account(a['account_id'],a['identity'],required=True);assert len(tables['daily_equity'])==609 and manifest['audit']==a['audit'];mp=dest/'run/accounts'/a['account_id']/'manifest.json';assert file_hash(mp)==a['manifest_sha256'];ids.add(a['account_id']);checked.append({'role':k,'account_id':a['account_id'],'manifest_sha256':file_hash(mp),'sessions':609,'reused':a['reused']})
   paths+=len(acc);rows.append({'item_id':item,'bundle':bundle,'restore':restored,'files_verified':len(members),'accounts':checked})
  p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];matrix=read_json(REPORT/'receipts/economic-matrix.json');assert matrix['formal_role_paths']==paths and matrix['formal_unique_account_ids']==len(ids);write_json(REPORT/'acceptance-progress.json',p);write_json(REPORT/'receipts/account-readback.json',{'rows':rows,'formal_role_paths':paths,'formal_unique_account_ids':len(ids),'all_native_members_hash_checked':True,'all_native_accounts_loaded':True});print(json.dumps({'role_paths':paths,'unique_ids':len(ids),'N':p['N'],'M':p['M'],'R':p['R'],'ready':p['ready']}))

def support():
 l=MySQLResearchLedger(LANE,workspace=ROOT);dest=ART/'support-archive';assert not dest.exists();active={'session.json','timing.jsonl','timing-links.jsonl','support.started.json','support.command.json','support.stdout.txt','support.stderr.txt'}
 paths=own_files()+[p for p in REPORT.rglob('*') if p.is_file()]+[p for p in ART.iterdir() if p.is_file() and p.name not in active]
 for sub in ('restored-originals','history-originals','representative'):paths += [p for p in (ART/sub).rglob('*') if p.is_file()]
 for sub in ART.iterdir():
  if sub.is_dir() and (sub.name.startswith('compile-') or sub.name.startswith('pytest-')):paths += [p for p in sub.rglob('*') if p.is_file()]
 for sub in (ART/'candidates').iterdir():paths += [p for p in sub.rglob('*') if p.is_file() and 'evaluation' not in p.relative_to(sub).parts]
 paths=list(dict.fromkeys(paths));mapping=[];excluded=[]
 with session.session_scope(l) as timer,timer.stage('support_nas_readback'):
  for src in paths:
   rel=src.relative_to(ROOT);target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target);mapping.append({'path':str(src),'bundle_member':rel.as_posix(),'sha256':file_hash(src)})
   if src.name=='artifact_bundle.json':excluded.append({'original_ref':ref(src),'excluded_bundle_path':rel.as_posix()})
  write_json(dest/'path-map.json',mapping);bundle=l.store.freeze_tree(dest);restored=l.store.restore_tree(bundle['sha256'],ART/'independent-readback/support');members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(Path(restored['path'])/n)==a['sha256'] for n,a in members.items());assert len(members)==len(mapping)-len(excluded)+1
  for i,z in enumerate(excluded):
   r=z['original_ref'];obj=l.store.stage_object(Path(r['path']),r['sha256']);l.store.register_objects([obj]);out=ART/'independent-readback/excluded-manifests'/str(i)/'artifact_bundle.json';out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(l.store.resolve(r['sha256']),out);assert file_hash(out)==r['sha256'];z['independent_readback_ref']=ref(out)
  deps={}
  def collect(x):
   if isinstance(x,dict):
    if isinstance(x.get('path'),str) and isinstance(x.get('sha256'),str):deps[(x['path'],x['sha256'])]=x
    for z in x.values():collect(z)
   elif isinstance(x,list):
    for z in x:collect(z)
  for n in ('source-audit.json','history-readback.json','history-readback-v2.json','new-source-field-audit-v2.json','exact-interval-source-audit.json','selected-source-capability-v2.json','current-source-bindings.json'):collect(read_json(ART/n))
  for d in definitions():
   f=ART/'candidates'/d['item_id'];collect(read_json(f/'registered-plan.json'));collect(read_json(f/'providers-final.json'));collect(read_json(f/'evaluation/accounts.json'))
   if (f/'exact-original-parent-replay.json').exists():collect(read_json(f/'exact-original-parent-replay.json'))
   if (f/'base-gold-zero-source.json').exists():collect(read_json(f/'base-gold-zero-source.json'))
  verified=[]
  for i,r in enumerate(deps.values()):
   p=Path(r['path']);method='originalcurrentbytes'
   if not p.is_file() or file_hash(p)!=r['sha256']:p=Path(l.store.resolve(r['sha256']));method='NASoriginalSHA'
   obj=l.store.stage_object(p,r['sha256']);l.store.register_objects([obj]);out=ART/'independent-readback/source-dependencies'/str(i)/p.name;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(l.store.resolve(r['sha256']),out);assert file_hash(out)==r['sha256'];verified.append({'original_ref':r,'readback_ref':ref(out),'source_method':method})
  write_json(REPORT/'receipts/support-archive.json',{'bundle':bundle,'restore':restored,'support_source_file_count':len(mapping),'path_map_count':len(mapping),'actual_manifest_member_count':len(members),'excluded_same_name_manifest_count':len(excluded),'separately_verified_excluded_manifests':excluded,'dependencies_verified':verified,'excluded_current_active_streams':sorted(active),'all_support_member_sha_verified':True,'all_failed_originals_retained':True});print(json.dumps({'bundle_sha256':bundle['sha256'],'sources':len(mapping),'pathmap':len(mapping),'members':len(members),'excluded_manifests':len(excluded),'dependencies':len(verified)}))

def close():
 l=MySQLResearchLedger(LANE,workspace=ROOT);p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];s=l.status()['state'];assert not s['lease'] and not pending(s);assert read_json(REPORT/'receipts/support-archive.json')['all_support_member_sha_verified'];active={'session.json','timing.jsonl','timing-links.jsonl','final-close.started.json','final-close.command.json','final-close.stdout.txt','final-close.stderr.txt'};refs=[ref(x) for x in REPORT.rglob('*') if x.is_file()]+[ref(x) for x in own_files()]+[ref(x) for x in ART.iterdir() if x.is_file() and x.name not in active]+[ref(ART/'candidates'/d['item_id']/'evaluation-receipt.json') for d in definitions()];refs=list({(x['path'],x['sha256']):x for x in refs}.values());metadata={x.relative_to(ROOT).as_posix():{'status':'historical','purpose':'AER251第7/10轮曝光研究：'+x.name,'retention_reason':'保留冻结来源、原账、失败、复盘与资格边界'} for x in REPORT.rglob('*.md')};receipt=session.close_session(l,evidence_refs=refs,conclusion=f"AER251第7/10轮五个不同经济候选全部同cohort三情景、原账100%正式六项复盘，N/M/R={p['N']}/{p['M']}/{p['R']} ready={p['ready']}；原50000/风险/活动/功效/Sharpe/压力/PIT/容量/未来确认保持，不部署。代码/源/所有原账/失败/正式review NAS异目录原SHA核验，0lease/0pending；仅交父验收合main保全，不开下一轮。",document_metadata=metadata);write_json(REPORT/'receipts/closeout.json',receipt);s=l.status()['state'];assert not s['lease'] and not pending(s);write_json(REPORT/'receipts/final-central-status.json',{'lease':s['lease'],'pending_trials':pending(s),'task':RUN,'closed':True,'final_clock':receipt.get('final_clock')});print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},ensure_ascii=False))
if __name__=='__main__':{'summary':summary,'readback':readback,'support':support,'close':close}[sys.argv[1]]()
