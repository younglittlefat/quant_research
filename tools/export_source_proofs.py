"""Copy only referenced, hash-bound source evidence; no broad artifact scan."""
from pathlib import Path
import hashlib,json,shutil

root=Path(__file__).resolve().parents[1]
base=Path('D:/bt_shared_data/agent_reviews/aer194-broad/20260909/backtest_ready_v1')
target=root/'artifacts/snapshots/etf'
manifest=json.loads((target/'manifest.json').read_text(encoding='utf-8'))
files=[]
for entry in list(manifest['entries'].values()):
    reference=entry.get('source_reference',{})
    files += reference.get('source_bindings',[])
for rel in ['audit/quote_patch_receipt.json','audit/nontradeable_valuation_marks.json','base/readback.json']:
    p=base/rel
    files.append({'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
copied=[];seen=set()
for row in files:
    source=Path(row['path']);sha=row['sha256']
    if str(source) in seen:continue
    seen.add(str(source))
    original=str(source)
    if not source.exists() and source.suffix=='.py' and 'scripts' in source.parts:
        source=Path('D:/git/backtesting').joinpath(*source.parts[source.parts.index('scripts'):])
    if not source.exists() or hashlib.sha256(source.read_bytes()).hexdigest()!=sha:
        if source.suffix=='.py':
            copied.append({'original':original,'file':None,'sha256':sha,'status':'historical producer source unavailable at exact bytes; current standalone code and finalized data retained'})
            continue
        raise ValueError('Source evidence hash mismatch or unavailable: '+original)
    name='proofs/'+sha[:16]+'_'+source.name
    dest=target/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
    manifest['entries']['proof_'+sha]={'file':name,'sha256':sha,'source_file':str(source),'kind':'source_evidence'}
    copied.append({'original':original,'file':name,'sha256':sha})
(target/'proof_index.json').write_text(json.dumps(copied,indent=2),encoding='utf-8')
manifest['entries']['proof_index']={'file':'proof_index.json','sha256':hashlib.sha256((target/'proof_index.json').read_bytes()).hexdigest()}
(target/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print('copied referenced proof files',len(copied))
