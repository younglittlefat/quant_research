"""Preserve the parent's final read-only acceptance bytes before native closeout."""
from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002')
src=parent/'receipts/round-09/human-interpretation-check.json'
r=read_json(src);assert r['run_id']==RUN and r['status']=='passed' and r['NAS_readback']
dest=REPORT/'receipts/parent-final-review.json';assert not dest.exists();dest.write_bytes(src.read_bytes());assert file_hash(dest)==file_hash(src)
human=parent/'round-09-economic-interpretation.md';copy=REPORT/'parent-final-economic-review.md';assert not copy.exists();copy.write_bytes(human.read_bytes());assert file_hash(copy)==file_hash(human)
write_json(REPORT/'receipts/parent-final-feedback.json',{'run_id':RUN,'status':'passed','source_receipt_ref':reference(src),'preserved_receipt_ref':reference(dest),'source_human_ref':reference(human),'preserved_human_ref':reference(copy),'scope':'Parent only independently inspected original books/sources/role summaries; no parent backtests. Original report byte copy preserves original relative references; source path is authoritative origin. GO for native archive/closeout/stable sealing/child commit and stop writing.'})
print('Parent final acceptance retained with exact SHA',file_hash(dest),flush=True)
print(human.read_text(encoding='utf-8'),flush=True)
