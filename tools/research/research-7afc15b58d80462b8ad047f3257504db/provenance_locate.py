from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json
s=CentralStore();name='quant-research:artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d/provider-manifest.json'
r=s.source_versions(name);write_json(OUT/'provenance-locate.json',{'name':name,'versions':r});print(r,flush=True)
