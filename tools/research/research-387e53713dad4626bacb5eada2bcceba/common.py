from pathlib import Path
import sys, importlib.util
ROOT=Path(__file__).resolve().parents[3]
RUN='research-387e53713dad4626bacb5eada2bcceba'
ART=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
CODE=ROOT/'tools/research'/RUN
LANE='adaptive_etf_rotation'
sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(CODE))
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
ref=session.reference
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
def provider(): return load('aer250_frozen',CODE/'provider.py')
