from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from datetime import datetime,timezone
f=REPORT/'candidates/FIRE73-04';oldp=f/'judgment.json';n=read_json(oldp)
assert '601238/002221/000996等亏' in n['findings']
n['findings']=n['findings'].replace('601238/002221/000996等亏','600732/002865/603185等亏')
newp=f/'judgment-facts-v2.json';assert not newp.exists();write_json(newp,n)
write_json(f/'explanation-correction.json',{'at_utc':datetime.now(timezone.utc).isoformat(),'old_ref':reference(oldp),'corrected_ref':reference(newp),'scope':'Before first human review/central registration, bottom security examples corrected from actual attribution; original erroneous prose preserved. Account metrics unchanged; no replay.'})
index=read_json(OUT/'company-action-originals/index.json')
for item in ('FIRE73-04','FIRE73-05'):
    write_json(OUT/'analysis'/item/'company-action-date-correction.json',{'at_utc':datetime.now(timezone.utc).isoformat(),'original_note_ref':reference(OUT/'analysis'/item/'company-action-note.json'),'002013_issuer_2023_020_body_date':'2023-02-07','pdf_web_directory_date':'2023-02-06','old_filename_retained':True,'precision':'Issuer2023-031 of March2 is acceptance of application, not March17 final termination decision. Native zero starts March17; not deriving final decision date from application. Issuer2023-020 requires effective dissent votes Oct26 2022 and continuous holding for cash option; this condition cannot be assumed for candidate05 new purchase after Dec29 2022 formation. Otherwise mandatory stock conversion according to issuer, but actual successor allocation remains absent.','originals':index['originals']})
print('04 security examples corrected with original retained; issuer正文 date and cash-option limits appended',flush=True)
