from pathlib import Path
import importlib.util,sys
ROOT=Path(__file__).resolve().parents[3];RUN='research-988dee38fadc4c3ea13ef931ea2c4c11';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN;LANE='adaptive_etf_rotation'
sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(CODE))
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
ref=session.reference
OLD240=ROOT/'tools/research/research-e49bca5b589040df93b7605390b0ad6f/provider.py'
OLD245=ROOT/'tools/research/research-82363f2af56c47d2acab6975598d0ac5/provider-bound.py'
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
def provider():
 load('aer240_frozen',OLD240);load('aer245_frozen',OLD245);return load('aer246_frozen',CODE/'provider.py')
