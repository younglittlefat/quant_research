from pathlib import Path
from quant_research.adapters.storage import read_json, write_json, RunStore, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.execution import prepare
from quant_research.continuity.contracts import runtime_identity
ROOT=Path(__file__).resolve().parents[3]
RUN='research-a15990824c1c409788a4a6307d573541'
LANE='equity_market_neutral'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
SETUP=Path('D:/quant-research-cleanup/20260920/round6-emn-setup-2515972b13c29ff7')
WINDOW={'start':'2024-03-26','end':'2026-04-21'}
def ledger(): return MySQLResearchLedger(LANE,workspace=ROOT)
def freeze(path,body):
    path=Path(path)
    return RunStore(path.parent).freeze(path.name,body)
def base():
    m=read_json(OUT/'mandate.json')
    request={'lane':LANE,'window':WINDOW,'execution':m['execution'],'constraints':m['constraints'],'mandate':m,'runtime':runtime_identity()}
    return prepare(m['benchmarks']['research_base'],request,ROOT)
