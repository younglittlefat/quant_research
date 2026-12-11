"""Prepare private book-only helpers after reading all their actual fields."""
from common import *
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
prior=ROOT/'tools/research/research-8f71cf0e948e4323b0b41952c98a1ba6';here=Path(__file__).parent;refs=[]
for name in ['book_checks.py','book_diagnostics.py','reserve_semantics.py']:
 raw=(prior/name).read_text(encoding='utf-8');updated=raw.replace('FIRE77-','FIRE78-')
 if name=='reserve_semantics.py':
  updated=updated.replace("print(item,{role:{k:v for k,v in z.items() if k not in ('account_id','all_native_flag_cash_rows')} for role,z in rows.items()},flush=True)","print(item,{role:{k:z[k] for k in ('native_flag_days','literal_80000_cash_days','minimum_cash_cny')} for role,z in rows.items()},flush=True)")
 (here/name).write_text(updated,encoding='utf-8');refs.append({'name':name,'source_ref':reference(prior/name),'new_ref':reference(here/name),'scope':'fields positions.position_after / orders.fillquantity / actualdelayednativeparticipation / reserve_breach; noinheritedcount ornumber;accountread-only;FIRE78names corrected'})
write_json(OUT/'review-helper-adaptation.json',{'refs':refs,'sourceonly':True,'accounts_read':False,'economic_conclusions_reused':False})
print('bookonlyhelpersprepared',flush=True)
