from pathlib import Path
import json,shutil,sys
from quant_research.adapters.storage import RunStore,file_hash,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';A=R/'artifacts/research-sessions'/run;P=R/'reports'/run;C=R/'tools/research'/run
ITEMS=tuple(d['item_id'] for d in read_json(A/'active-designs-v3.json')['definitions'])

def code_files():return [p for p in C.iterdir() if p.is_file() and p.suffix in ('.py','.json','.txt')]

def readback():
 l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R);rows=[];ids=set();paths=0
 with session.session_scope(l) as timer,timer.stage('account_nas_readback'):
  for item in ITEMS:
   folder=A/'candidates'/item;bundle=read_json(folder/'evaluation-receipt.json')['bundle'];dest=A/'independent-readback'/item;restored=l.store.restore_tree(bundle['sha256'],dest);members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(dest/name)==x['sha256'] for name,x in members.items());accounts=read_json(dest/'accounts.json');expected=len(read_json(folder/'providers-final-v2.json'))*3;assert len(accounts)==expected;store=RunStore(dest/'run');checked=[]
   for role,x in sorted(accounts.items()):
    tables,manifest=store.load_account(x['account_id'],x['identity'],required=True);assert len(tables['daily_equity'])==609 and manifest['audit']==x['audit'];mp=dest/'run/accounts'/x['account_id']/'manifest.json';assert file_hash(mp)==x['manifest_sha256'];ids.add(x['account_id']);checked.append({'role':role,'account_id':x['account_id'],'manifest_sha256':file_hash(mp),'sessions':609,'run_reused':x['reused'],'cache_origin':x['cache_origin']})
   paths+=len(accounts);rows.append({'item_id':item,'bundle':bundle,'restore':restored,'files_verified':len(members),'accounts':checked})
  prog=session.task_progress(l);assert prog['N']>=5 and prog['M']==prog['R'] and prog['ready'];write_json(P/'acceptance-progress.json',prog);matrix=read_json(P/'receipts/economic-matrix.json');assert matrix['formal_role_paths']==paths and matrix['formal_unique_account_ids']==len(ids)
  write_json(P/'receipts/account-readback.json',{'run_id':run,'formal_comparisons':rows,'formal_role_paths':paths,'formal_unique_account_ids':len(ids),'all_native_members_hash_checked':True,'all_native_accounts_loaded':True,'scope':'Every formal bundle restored to a distinct directory; all object/member/native manifest SHA and each609-day equity audited. No account recalculation.'})
 print(json.dumps({'comparisons':len(rows),'role_paths':paths,'unique_ids':len(ids),'N':prog['N'],'M':prog['M'],'R':prog['R'],'ready':prog['ready']}))

def support():
 l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R);dest=A/'support-archive';assert not dest.exists();paths=code_files()+[p for p in P.rglob('*') if p.is_file()]+[p for p in A.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]
 for sub in ('restored-originals','representative','strong-readback'):
  paths += [p for p in (A/sub).rglob('*') if p.is_file()]
 for sub in A.iterdir():
  if sub.is_dir() and (sub.name.startswith('compile-') or sub.name.startswith('pytest-')):paths += [p for p in sub.rglob('*') if p.is_file()]
 for folder in (A/'candidates').iterdir():paths += [p for p in folder.iterdir() if p.is_file()]
 paths=list(dict.fromkeys(paths));mapping=[]
 with session.session_scope(l) as timer,timer.stage('support_nas_readback'):
  for source in paths:
   rel=source.relative_to(R);target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target);mapping.append({'path':str(source),'bundle_member':rel.as_posix(),'sha256':file_hash(source)})
  write_json(dest/'path-map.json',mapping);bundle=l.store.freeze_tree(dest);restored=l.store.restore_tree(bundle['sha256'],A/'independent-readback/support');members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(Path(restored['path'])/name)==x['sha256'] for name,x in members.items())
  deps={}
  def collect(v):
   if isinstance(v,dict):
    if isinstance(v.get('path'),str) and isinstance(v.get('sha256'),str):
     p=Path(v['path'])
     if p.is_file():assert file_hash(p)==v['sha256'],(p,v['sha256']);deps[(str(p),v['sha256'])]=v
    for x in v.values():collect(x)
   elif isinstance(v,list):
    for x in v:collect(x)
  for name in ('source-audit.json','history-readback.json','history-readback-v2.json','history-readback-04.json'):collect(read_json(A/name))
  for item in ITEMS:
   folder=A/'candidates'/item;collect(read_json(folder/'registered-plan-v2.json'));collect(read_json(folder/'providers-final-v2.json'))
  staged=[l.store.stage_object(Path(v['path']),v['sha256']) for v in deps.values()];l.store.register_objects(staged);l.store.resolve_many(v['sha256'] for v in deps.values())
  write_json(P/'receipts/support-archive.json',{'bundle':bundle,'readback':restored,'files':len(mapping),'frozen_dependencies_verified':list(deps.values()),'scope':'Own code/plans/all failures/zero-account exits/raw logs/source/exact historical and strong references/QA/native probes/reviews preserved. Initial base-review prior-NAS registration gap stays historical; new support archive does not certify its missing old publication provenance.'})
 print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(mapping),'dependencies':len(deps)}))

def close():
 l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R);progress=session.task_progress(l);assert progress['N']>=5 and progress['M']==progress['R'] and progress['ready'];refs=[session.reference(p) for p in P.rglob('*') if p.is_file()]+[session.reference(p) for p in code_files()]+[session.reference(p) for p in A.iterdir() if p.is_file() and p.name not in ('session.json','timing.jsonl')]+[session.reference(A/'candidates'/item/'evaluation-receipt.json') for item in ITEMS];refs=list({(r['path'],r['sha256']):r for r in refs}.values())
 metadata={p.relative_to(R).as_posix():{'status':'historical','purpose':'AER245已曝光窗口：'+p.name,'retention_reason':'保留收益前草案/父纠正/全部原生比较/复盘/错误与更正、来源及科学资格边界，生产保持。'} for p in P.rglob('*.md')}
 matrix=read_json(P/'receipts/economic-matrix.json');conclusion='AER245为本批第1/10轮，五个实质经济候选完成同609日/50000元/真实Base原生比较；原01零账户strict依赖失败及关联同公式修复保留，原04分配得分静态零账户退出不计N。五比较含04R/05各一个额外必要控制，'+str(matrix['formal_role_paths'])+'角色路径；实际N/M/R='+str(progress['N'])+'/'+str(progress['M'])+'/'+str(progress['R'])+'，ready='+str(progress['ready'])+'，全部有账尝试正式六项复盘。详细三情景风险收益、对精确父/固定各半/纯金额的增量与失败在五项原review及追加说明中。原科学门/风险/现金整手/费用不变，无部署资格候选；609日已曝光，历史目标/完整当前部署等价、first-publication PIT/精确opening depth/未来确认未修复。所有原生和支持证据NAS异目录SHA回读，未开启下一轮，交父验收。'
 receipt=session.close_session(l,evidence_refs=refs,conclusion=conclusion,document_metadata=metadata);write_json(P/'receipts/closeout.json',receipt);print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},ensure_ascii=False))
if __name__=='__main__':{'readback':readback,'support':support,'close':close}[sys.argv[1]]()