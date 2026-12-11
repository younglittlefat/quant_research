from common import *
from quant_research.continuity.session import stage_session
from quant_research.adapters.storage import read_json,write_json
import argparse
p=argparse.ArgumentParser();p.add_argument('action',choices=('start','finish'));p.add_argument('value');a=p.parse_args()
r=stage_session(ledger(),phase=a.value) if a.action=='start' else stage_session(ledger(),span_id=read_json(OUT/('phase-'+a.value+'.json'))['span_id'])
write_json(OUT/('phase-'+a.value+('-ended' if a.action=='finish' else '')+'.json'),r);print(r,flush=True)
