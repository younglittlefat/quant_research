from common import *
import json
from quant_research.adapters.storage import read_json
r=read_json(OUT/'source-inventory.json')
print('\n'.join(r['source_columns']))
print('FIRSTPOOLS',[(x['formation'],x['base_pool']) for x in r['rows']])
