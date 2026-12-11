from pathlib import Path
import json,shutil
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-82363f2af56c47d2acab6975598d0ac5';A=ROOT/'artifacts/research-sessions'/RUN;O=A/'restored-originals';s=CentralStore()
paths=[ROOT/'docs/adaptive-etf-tracking-cost-development.md',ROOT/'reports/aer-cohorts-v1/base-review.md',ROOT/'reports/aer-cohorts-v1/source-and-funding-review.md',ROOT/'docs/adaptive-etf-announced-cash-development.md']
runs={'AER244':'research-dbb40c97f2bd47c9bcc902bb4f8ed928','AER240':'research-e49bca5b589040df93b7605390b0ad6f','AER220':'research-64b679907d8e4af49b0eaa4af5e28a16','AER237':'research-dc6221b552e145bcb3b42565746fb284'}
for key,run in runs.items():
 for i in range(1,6) if key=='AER244' else (4,) if key=='AER240' else (2,) if key=='AER220' else (5,):
  for name in ('plan.md','review.md','result-reference.json'):paths.append(ROOT/'reports'/run/'candidates'/('%s-%02d'%(key,i))/name)
paths.extend([ROOT/'reports'/runs['AER244']/'README.md',ROOT/'reports'/runs['AER244']/'ERRATUM.md'])
rows=[]
for p in paths:
 sha=file_hash(p)
 try:origin=s.resolve(sha);mode='existing_NAS_exact_SHA'
 except Exception as exc:
  versions=s.source_versions('quant-research:'+p.relative_to(ROOT).as_posix())
  # Git checkout CRLF is a different byte identity; preserve it and explicitly recover registered source version.
  rows.append({'item':p.parent.name,'name':p.name,'git_ref':session.reference(p),'sha256':sha,'registered':False,'error':str(exc),'source_versions':versions})
  print('unregistered',p.relative_to(ROOT),sha, json.dumps(versions,ensure_ascii=False)[:1300]);continue
 dest=O/'history'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(origin,dest);assert file_hash(dest)==sha
 rows.append({'item':p.parent.name,'name':p.name,'git_ref':session.reference(p),'restored_path':str(dest),'sha256':sha,'registered':True,'mode':mode})
searches=[]
for p in sorted(A.glob('search-?.json')):
 v=read_json(p);searches.append({'query':p.stem,'raw_ref':session.reference(p),'coverage':v['legacy']['coverage'],'results_truncated':v['legacy']['results_truncated'],'eligible_scope_complete':v['legacy']['external_scan']['eligible_scope_complete']})
write_json(A/'history-readback.json',{'previous_completed':'research-dbb40c97f2bd47c9bcc902bb4f8ed928','central_searches':searches,'originals':rows,'all_nas_verified':all(r['registered'] for r in rows),'frozen_AER240_provider':session.reference(ROOT/'tools/research'/runs['AER240']/'provider.py'),'frozen_AER244_provider':session.reference(ROOT/'tools/research'/runs['AER244']/'provider.py'),'limitation':'Bounded search, not novelty proof. Unregistered Git bytes or historic missing originals reported explicitly.'})
print(json.dumps({'registered':sum(r['registered'] for r in rows),'originals':len(rows),'history_ref':session.reference(A/'history-readback.json')},ensure_ascii=False))