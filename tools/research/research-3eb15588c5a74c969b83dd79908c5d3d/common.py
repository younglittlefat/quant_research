from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.execution import prepare
from quant_research.continuity.contracts import runtime_identity

ROOT=Path(__file__).resolve().parents[3]
RUN='research-3eb15588c5a74c969b83dd79908c5d3d'
LANE='equity_market_neutral'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
SETUP=Path('D:/quant-research-cleanup/20260920/round6-emn-setup-2515972b13c29ff7')
WINDOW={'start':'2024-03-26','end':'2026-04-21'}

def ledger(): return MySQLResearchLedger(LANE,workspace=ROOT)

def base():
    m=read_json(OUT/'mandate.json')
    request={'lane':LANE,'window':WINDOW,'execution':m['execution'],'constraints':m['constraints'],
             'mandate':m,'runtime':runtime_identity()}
    return prepare(m['benchmarks']['research_base'],request,ROOT)

def task_paths():
    l=ledger(); b,_,_=session.load_session(l)
    return l,b,OUT
