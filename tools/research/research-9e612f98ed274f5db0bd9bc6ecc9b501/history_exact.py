from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,file_hash,read_json
from quant_research.continuity.session import reference
s=CentralStore();rows=[]
paths=[ROOT/'reports/research-0c4ab69b1e1c4eb988c76472f858487f/plan-v2.md',ROOT/'reports/research-38381bda386d486ba71bc6c91848bf38/plan-v3.md',ROOT/'reports/research-4d4f36dbb67c48f2b42c3bfbf5176a46/plan.md',ROOT/'reports/research-4f336a16ee924bf885421c11ba8b3b7d/plan.md',ROOT/'reports/research-7ec7c15ba1d446e998a0b04316d757be/candidates/AER219-02/plan.md']
for p in paths:
 sha=file_hash(p);raw=s.resolve(sha);assert file_hash(raw)==sha;dest=OUT/'history/exact'/sha/p.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw.read_bytes());rows.append({'path':str(p),'sha256':sha,'readback':str(dest)})
for name,sha in [('FIRE50-01','c02e218a406c6651e5394ce524545d6268bbc1f39d1707b9d1c64bf8df49f6c2'),('FIRE62-04','623a1cad389ee2eba2e9463abdfdfd1ac69c675d4005301fa95a17b4280d3d4e')]:
 raw=s.resolve(sha);assert file_hash(raw)==sha;dest=OUT/'history/exact'/sha/(name+'.md');dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw.read_bytes());rows.append({'name':name,'sha256':sha,'readback':str(dest)})
write_json(OUT/'history-exact-originals.json',{'references':rows,'F40_12':'intangible_fragility nativefield/formula familyknown; originallegacyfirstpublicationcoverageunknown; notdirectexactparentupgrade','D10_D11':'crosslaneAER219-02 exactplan reports thisfamily; firstD11 originalnotrecovered; noveltyunknown','nohit_not_novelty':True})
print(rows,flush=True)
