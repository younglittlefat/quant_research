from pathlib import Path
import json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash,write_json
ROOT=Path(__file__).resolve().parents[3];OUT=ROOT/'artifacts/research-sessions/research-b57aa1af112048ba8b0798143f370c4f'
s=CentralStore();result={'preserved_failure_script':'history_readback.py','failed_sha':'a03c16fac215f2cbddcebc74f95ef396b68f7cab3d46ef5cbdceb61c13b2d9dc','error':'central_storage: object is not registered','scope':'historical contract unread; no current source/account failure','readbacks':[]}
for sha in ['b01c68f1a47dd9b529ce5f6eaa522a6877fd2937cfe4c9261665a23f10f0f75d','4166bfbd27641e1bc6853fffd9f25ebca1fa76bc22c4a9d349fc8af7d4a921b4','2ff54587ae855d02b980ea228fe74044a0b61e842110edcd37c4911b770061ff']:
 p=s.resolve(sha);assert file_hash(p)==sha;t=p.read_text(encoding='utf-8');result['readbacks'].append({'sha256':sha,'path':str(p),'bytes':len(t.encode('utf-8'))})
write_json(OUT/'history-original-readback-recovery.json',result);print('3 exact history originals verified; missing legacy contract remains unknown')
