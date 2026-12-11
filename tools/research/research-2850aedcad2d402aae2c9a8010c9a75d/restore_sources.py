from common import *
import shutil,json
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT);store=CentralStore()
with session.session_scope(l) as timer,timer.stage("restore_verified_source_snapshots"):
 old=Path("D:/quant-research-cleanup/20261002/aer-ten-rounds/quant-research-aer-ten-20261002-07")/"artifacts/research-sessions/research-35e290c358854afeb6c91e2e318ff156"
 names=["source-audit.json","full-source-inventory.json","current-nonprice-sources.json","selected-source-capability-v2.json","current-snapshot-manifest.json","restored-originals/return-library44.parquet","restored-originals/observed-components44.parquet","restored-originals/snapshot-etf-quotes.parquet","restored-originals/etf-basic.parquet","base-window-structure.json","actual-source-audit.json"]
 rows=[]
 for name in names:
  p=old/name
  if not p.exists():continue
  sha=file_hash(p);dest=ART/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(store.resolve(sha),dest);assert file_hash(dest)==sha;rows.append({"original":str(p),"ref":ref(dest)})
 audit=read_json(ART/"current-nonprice-sources.json")
 for k,v in audit["entries"].items():
  sha=v["ref"]["sha256"];dest=ART/"restored-originals"/(k+".parquet");shutil.copyfile(store.resolve(sha),dest);assert file_hash(dest)==sha;rows.append({"source":k,"original_ref":v["ref"],"ref":ref(dest)})
 write_json(ART/"source-restoration.json",{"rows":rows,"nas_sha_verified":True,"candidate_targets_or_returns_computed":False})
 print(json.dumps({"sources":len(rows),"ref":ref(ART/"source-restoration.json")},ensure_ascii=False))
