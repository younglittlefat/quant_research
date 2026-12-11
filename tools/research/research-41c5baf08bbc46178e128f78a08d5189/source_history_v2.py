from common import *
import json,shutil,subprocess
import numpy as np,pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot
s=CentralStore(); l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('precise_history_and_admitted_sources'):
 m=read_json(ART/'contract.json');snap=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']); O=ART/'restored-originals';sources={}
 for name in ('shares','shibor','valuation','margin','fx','treasury','pmi_initial'):
  if name not in snap.manifest['entries']:sources[name]={'present':False};continue
  x=snap.table(name);entry=snap.manifest['entries'][name];dest=O/(name+'.parquet');shutil.copyfile(snap.root/entry['file'],dest);assert file_hash(dest)==entry['sha256']
  sources[name]={'present':True,'ref':ref(dest),'rows':len(x),'columns':list(x),'codes':sorted(x.ts_code.unique()) if 'ts_code' in x else [],'missing':{c:int(x[c].isna().sum()) for c in x},'date_range':{c:[str(x[c].min()),str(x[c].max())] for c in x if 'date' in c or c=='available_at'},'metadata':entry.get('source_reference',{})}
 write_json(ART/'current-nonprice-sources.json',{'snapshot_identity':snap.identity,'snapshot_manifest_ref':ref(ART/'current-snapshot-manifest.json'),'entries':sources,'limits':snap.manifest.get('limitations'),'candidate_targets_or_returns_computed':False})
 searches=[]
 for n,query in enumerate(['A196-03','A196-01','A196-06','valuation'],2):
  p=ART/('search-exact-%02d.json'%n);x=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane',LANE,'--query',query,'--limit','2'],capture_output=True);p.write_bytes(x.stdout);(ART/('search-exact-%02d.stderr'%n)).write_bytes(x.stderr);assert x.returncode==0,x.stderr.decode('utf8','replace'); searches.append({'query':query,'ref':ref(p)})
 paths=[]
 for run in ('research-cb04ee0ae48d4e2ea13f89a3bfd4b04a','research-e87a2cf51dde4757a8f79d6aca273019'):
  paths.extend((ROOT/'reports'/run).glob('candidates/*/review.md'));paths.extend((ROOT/'reports'/run).glob('candidates/*/*addendum*.md'));paths += [ROOT/'reports'/run/'README.md',ROOT/'reports'/run/'plan.md',ROOT/'tools/research'/run/'provider.py']
 paths += [ROOT/'tools/research/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/provider-extra.py',ROOT/'tools/research/research-e87a2cf51dde4757a8f79d6aca273019/provider-v3.py',ROOT/'reports/aer-ten-rounds-20261002/README.md',ROOT/'docs/adaptive-etf-funding-development.md',ROOT/'docs/adaptive-etf-efficiency-new-round.md']
 resolved=s.resolve_many(file_hash(p) for p in paths);originals=[]
 for p in paths:
  sha=file_hash(p);dest=O/'history'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[sha],dest);assert file_hash(dest)==sha;originals.append({'name':str(p.relative_to(ROOT)),'git_ref':ref(p),'restored_ref':ref(dest)})
 write_json(ART/'history-readback.json',{'previous_completed':'research-e87a2cf51dde4757a8f79d6aca273019','originals':originals,'central_searches':searches,'all_nas_verified':True,'limitation':'bounded lexical search;whole-history novelty unknown;first broad query stopped after output due archive time, original retained'})
 write_json(REPORT/'receipts/source-history.json',{'source_ref':ref(ART/'source-audit.json'),'nonprice_ref':ref(ART/'current-nonprice-sources.json'),'history_ref':ref(ART/'history-readback.json'),'originals':originals})
 print(json.dumps({'snapshot_tables':list(snap.manifest['entries']),'nonprice':{k:{z:v[z] for z in ('present','rows','columns','codes') if z in v} for k,v in sources.items()},'originals':len(originals)},ensure_ascii=False))
