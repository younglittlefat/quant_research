from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';ART=ROOT/'artifacts/research-sessions'/RUN;CODE=ROOT/'tools/research'/RUN
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
refs=[]
for tag,run,name in [('i29','20260608_adaptive_etf_rotation_iter29_state_price_portfolio_model_batch','strategy_contracts.json'),('i38','20260612_adaptive_etf_rotation_iter38_loss_dispersion_source_convexity_batch','strategy_contracts.json')]:
 data=l.store.legacy_document(run,name);out=ART/'history-originals'/(tag+'-central-extraction.json');write_json(out,data);refs.append(session.reference(out))
 body=data.get('body');text=json.dumps(body,ensure_ascii=False)
 terms=['autocorr','serial','tail','loss_cluster','loss concentration']
 if isinstance(body,list):
  for row in body:
   st=json.dumps(row,ensure_ascii=False)
   if any(t in st.lower() for t in terms):print(tag,st[:16000])
 else:
  for t in terms:
   pos=text.lower().find(t)
   if pos>=0:print(tag,t,text[max(0,pos-900):pos+3000])
write_json(ART/'legacy-extraction-readback.json',{'refs':refs,'scope':'Central legacy original JSON field extraction; original document hash retained, extraction JSON has its own SHA and is not claimed byte-identical to original serializer. The earlier NAS lookup of i38 JSON was unavailable because that SHA is a legacy inline body, not a registered blob; original CSV blob resolved.'})
