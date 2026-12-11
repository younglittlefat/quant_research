"""Read back AER229 original books and support bytes, then centrally close."""
from pathlib import Path
import json,shutil,sys
from quant_research.adapters.storage import RunStore,file_hash,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN="research-a106f68803e04539a94e9e67f2021f95"
ART=ROOT/"artifacts/research-sessions"/RUN;REPORT=ROOT/"reports"/RUN
CODE=ROOT/"tools/research"/RUN;LANE="adaptive_etf_rotation"
ITEMS=[f"AER229-{i:02d}" for i in range(1,6)]
CONCLUSION=("AER229 delivered five centrally complete distinct candidates and five economic reviews "
"on the exposed 609-session 50000 CNY cohort. Each had nine ordinary/cost/delay native roles. "
"No qualified replacement, certified research Base or production change. Original effect, power, "
"PIT first-vintage, exact opening capacity and independent future confirmation gates remain. "
"All five original economic accounts and supporting frozen evidence have independent NAS readback.")
def _members(ledger,bundle,destination):
 members=read_json(ledger.store.resolve(bundle["sha256"]))["files"]
 if not destination.exists():ledger.store.restore_tree(bundle["sha256"],destination)
 assert all(file_hash(destination/name)==info["sha256"] for name,info in members.items())
 return members
def readback():
 l=MySQLResearchLedger(LANE,workspace=ROOT);rows=[];ids=set()
 with session.session_scope(l) as timer,timer.stage("account_nas_readback"):
  for item in ITEMS:
   folder=ART/"candidates"/item;bundle=read_json(folder/"evaluation-receipt.json")["bundle"]
   dest=ART/"independent-readback"/item;members=_members(l,bundle,dest)
   accounts=read_json(dest/"accounts.json");store=RunStore(dest/"run");checked=[]
   for role,account in sorted(accounts.items()):
    tables,manifest=store.load_account(account["account_id"],account["identity"],required=True)
    assert manifest["audit"]==account["audit"] and len(tables["daily_equity"])==609
    ids.add(account["account_id"])
    checked.append({"role":role,"account_id":account["account_id"],
     "manifest_sha256":file_hash(dest/"run/accounts"/account["account_id"]/"manifest.json"),
     "tables":len(tables),"sessions":609})
   assert len(checked)==9,item
   rows.append({"item_id":item,"bundle":bundle,"readback_path":str(dest),
    "files_verified":len(members),"accounts":checked,"status":"full_descriptive_attempt"})
  progress=session.task_progress(l)
  assert (progress["N"],progress["M"],progress["R"],progress["ready"])==(5,5,5,True)
  write_json(REPORT/"acceptance-progress.json",progress)
  write_json(REPORT/"receipts/account-readback.json",{"run_id":RUN,"attempts":rows,
   "role_paths":sum(len(x["accounts"]) for x in rows),"unique_account_ids":len(ids),
   "method":"All five full evaluation bundles restored from NAS to distinct directories; all members SHA checked, each native account manifest and 609-session table independently reloaded; no economic replay."})
 print({"N":progress["N"],"M":progress["M"],"R":progress["R"],
  "role_paths":sum(len(x["accounts"]) for x in rows),"unique_ids":len(ids)})
def support():
 l=MySQLResearchLedger(LANE,workspace=ROOT);target=ART/"support-archive"
 assert not target.exists()
 paths=list(CODE.glob("*.py"))+list(CODE.glob("*.json"))+[p for p in REPORT.rglob("*") if p.is_file()]
 paths += [p for p in ART.iterdir() if p.is_file() and p.name not in ("session.json","timing.jsonl") and not p.name.startswith("search-")]
 paths += [p for p in (ART/"history-originals").rglob("*") if p.is_file()]
 paths += [p for p in (ART/"representative").rglob("*") if p.is_file()]
 for folder in sorted((ART/"candidates").iterdir()):
  paths += [p for p in folder.iterdir() if p.is_file()]
 paths=list(dict.fromkeys(paths));mapping=[]
 with session.session_scope(l) as timer,timer.stage("support_nas_readback"):
  for source in paths:
   name=source.relative_to(ROOT);dest=target/name;dest.parent.mkdir(parents=True,exist_ok=True)
   shutil.copyfile(source,dest)
   mapping.append({"original_path":str(source),"bundle_member":name.as_posix(),"sha256":file_hash(source)})
  search_refs=[session.reference(p) for p in sorted(ART.glob("search-*.json"))]
  l.store.register_objects([l.store.stage_object(Path(r["path"]),r["sha256"]) for r in search_refs])
  l.store.resolve_many(r["sha256"] for r in search_refs)
  write_json(target/"path-map.json",mapping)
  bundle=l.store.freeze_tree(target)
  restored=l.store.restore_tree(bundle["sha256"],ART/"independent-readback/support")
  members=read_json(l.store.resolve(bundle["sha256"]))["files"]
  assert all(file_hash(ART/"independent-readback/support"/name)==info["sha256"] for name,info in members.items())
  dependencies={}
  def visit(value):
   if isinstance(value,dict):
    if isinstance(value.get("path"),str) and isinstance(value.get("sha256"),str):
     p=Path(value["path"])
     if p.is_file():
      assert file_hash(p)==value["sha256"]
      dependencies[(str(p),value["sha256"])]=value
    for child in value.values():visit(child)
   elif isinstance(value,list):
    for child in value:visit(child)
  visit(read_json(ART/"source-check.json"))
  for item in ITEMS:
   folder=ART/"candidates"/item
   visit(read_json(folder/"registered-plan.json"))
   visit(read_json(folder/"providers-final.json"))
  objects=[l.store.stage_object(Path(ref["path"]),ref["sha256"]) for ref in dependencies.values()]
  l.store.register_objects(objects)
  l.store.resolve_many(ref["sha256"] for ref in dependencies.values())
  identity_source=Path("D:/git/quant-research/artifacts/aer-ten-rounds-20260930/sources/159980-target-identity-2023q2.pdf")
  identity_sha="f46ab38ef6020d608035a104d2d4d3e7db748a9df737598e6c7ac113b8e9a217"
  assert file_hash(identity_source)==identity_sha and file_hash(l.store.resolve(identity_sha))==identity_sha
  write_json(REPORT/"receipts/support-archive.json",{"bundle":bundle,"readback":restored,
   "files":len(mapping),"history_search_objects":search_refs,"interpretive_identity_source":{"path":str(identity_source),"sha256":identity_sha},"frozen_dependencies_verified":list(dependencies.values()),
   "scope":"Actual private code, frozen plans/source/history, representative artifacts, per-candidate human reports and receipts. Native accounts separately archived and read back."})
 print({"bundle_sha256":bundle["sha256"],"files":len(mapping),"dependencies":len(dependencies)})
def close():
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 refs=[session.reference(p) for p in REPORT.rglob("*") if p.is_file()]
 refs += [session.reference(p) for p in CODE.glob("*.py")]
 refs += [session.reference(p) for p in CODE.glob("*.json")]
 refs += [session.reference(ART/name) for name in ("active-designs.json","frozen-designs.json",
  "source-check.json","source-units-window.json","source-eligibility.json",
  "history-readback.json","source-inventory.json","contract.json","round-scope.json")]
 metadata={p.relative_to(ROOT).as_posix():{"status":"historical",
  "purpose":"AER229 original prespecified plan, result and six-part economic review: "+p.name,
  "retention_reason":"Preserve original exposed-window economic evidence and scientific failure without production or contract changes."}
  for p in REPORT.rglob("*.md")}
 receipt=session.close_session(l,evidence_refs=refs,conclusion=CONCLUSION,document_metadata=metadata)
 write_json(REPORT/"receipts/closeout.json",receipt)
 print({key:receipt.get(key) for key in ("run_id","task_status","publication_revision","archive","final_timing")})
if __name__=="__main__":{"readback":readback,"support":support,"close":close}[sys.argv[1]]()