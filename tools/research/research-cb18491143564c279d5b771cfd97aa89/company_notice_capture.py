"""Read-only explanatory evidence after returns; never changes frozen accounts."""
from common import *
from quant_research.adapters.storage import write_json,file_hash
from quant_research.adapters.central import CentralStore
from urllib.request import urlopen,Request
from datetime import datetime,timezone
folder=OUT/'company-notices';folder.mkdir(exist_ok=True);s=CentralStore();refs=[]
for name,url in [('601989-20250830-2025-062.pdf','https://static.cninfo.com.cn/finalpage/2025-08-30/1224625027.PDF'),('601989-20250904-2025-065.pdf','https://static.cninfo.com.cn/finalpage/2025-09-04/1224636675.PDF')]:
    p=folder/name
    if not p.exists():
        with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as response:data=response.read()
        assert data.startswith(b'%PDF-');p.write_bytes(data)
    sha=file_hash(p);s.stage_object(p,expected=sha);refs.append({'url':url,'path':str(p),'sha256':sha,'purpose':'Post-return source interpretation only; not a new frozen signal/source input or account correction.'})
write_json(folder/'capture.json',{'observed_at_utc':datetime.now(timezone.utc).isoformat(),'official_issuer_documents':refs,'reading':'Both official issuer PDFs were opened via browser web tool before capture. Notice062 states 2025-09-05 absorption mergerdelisting and0.1339 exchange into600150; notice065 states2025-09-04 exchange recorddate. This is evidence against interpreting no-close native mark0 as actual complete loss. Actual conversion/rounding/positionmapping absent in frozen books, no counterfactual valuation or recompute.','published_notices_not_firstvintage_signal':True})
print('Two issuer merger notices exact PDF/NAS hashes archived for zero-mark interpretation',flush=True)
