from pathlib import Path
import json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.adapters.storage import write_json
import sys
sys.path.insert(0,str(Path.cwd()/'tools'))
import research_efficiency_round2 as previous
ROOT=Path.cwd().resolve();RUN='research-d0cdf2d5405b44b0bc19731a2ddba6c7'; ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
scope='AER228 representative native account delivery validation'
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
session.prepare_session(l,resume=True)
with session.session_scope(l) as timer,timer.stage('representative_validation'):
 receipt=previous.representative(Path('D:/git/quant-research'),ART/'representative')
 session.record_validation(l,receipt)
 write_json(REPORT/'receipts/representative.json',receipt)
 print(json.dumps(receipt))
