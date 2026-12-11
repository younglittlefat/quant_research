from pathlib import Path
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
ROOT=Path(__file__).resolve().parents[3];OUT=ROOT/'artifacts/research-sessions/research-0c4ab69b1e1c4eb988c76472f858487f'
refs=[];s=CentralStore()
for rel in ['reports/research-38381bda386d486ba71bc6c91848bf38/candidates/FIRE65-05/review.md','reports/research-810cc2b08fa9420cae4ecaa419e3599f/candidates/FIRE50-03/review-role-corrected.md']:
    p=ROOT/rel;sha=file_hash(p);origin=s.object_path(sha);assert file_hash(origin)==sha
    dst=OUT/'history-readback'/p.parent.name/p.name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(origin.read_bytes());assert file_hash(dst)==sha
    print(rel,sha,flush=True);print(dst.read_text(encoding='utf8'),flush=True);refs.append({'path':str(p),'sha256':sha,'readback':str(dst)})
write_json(OUT/'quarter-history-originals.json',{'references':refs,'interpretation':'Previous quarter mechanisms use shareholder actually-paid cash and timing/diversification. New02 uses issuer cashflow cumulative quarter difference and intra-year negative internalFCF; no novelty proof from empty TTM/cumulative searches.'})
