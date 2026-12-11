from common import *
import argparse
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import stage_session
p=argparse.ArgumentParser();p.add_argument('action',choices=('start','end'));p.add_argument('name');x=p.parse_args()
path=OUT/('phase-'+x.name+'.json')
r=stage_session(ledger(),phase=x.name)if x.action=='start'else stage_session(ledger(),span_id=read_json(path)['span_id'])
write_json(path if x.action=='start'else OUT/('phase-'+x.name+'-ended.json'),r)
print('FIRE76 phase',x.action,x.name,flush=True)
