from pathlib import Path
import json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
ROOT=Path(__file__).resolve().parents[3];OUT=ROOT/'artifacts/research-sessions/research-b57aa1af112048ba8b0798143f370c4f'
s=CentralStore(); out={}
for sha in ['b01c68f1a47dd9b529ce5f6eaa522a6877fd2937cfe4c9261665a23f10f0f75d','a03c16fac215f2cbddcebc74f95ef396b68f7cab3d46ef5cbdceb61c13b2d9dc','4166bfbd27641e1bc6853fffd9f25ebca1fa76bc22c4a9d349fc8af7d4a921b4','2ff54587ae855d02b980ea228fe74044a0b61e842110edcd37c4911b770061ff']:
 p=s.resolve(sha);assert file_hash(p)==sha;t=p.read_text(encoding='utf-8');out[sha]={'path':str(p),'bytes':p.stat().st_size}
 if sha.startswith(('b01','a03')):
  lines=t.splitlines();print(sha,'\n'.join(line for line in lines if any(k in line.lower() for k in ['beta','turnover','cash','liability','debt','accrual']))[:16000])
write_json(OUT/'history-original-readback.json',out)
