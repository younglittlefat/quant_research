from pathlib import Path
import json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.adapters.storage import write_json
import sys
sys.path.insert(0,str(Path.cwd()/'tools'))
import research_efficiency_round2 as previous
ROOT=Path.cwd().resolve();RUN='research-47c857de41fc4649acc0af245b2c6426'; ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
scope='AER222 one exposed-window development round: two history-question improvements (treasury drawdown exit after AER221-03 switching cost; cross-equity confirmation after AER221-04 amount-weight failure), two independent economic questions (gold crash hedge and short-term equity reversal), one flexible mechanism (volatility breakout filter). At least five distinct implemented nine-account descriptive comparisons, each immediately followed by full economic review; true deployed Base and prespecified necessary control, 50000 CNY, original power/risk/provenance/capacity/future gates, event_blocks_v2, no return-based retuning. Stop only at N>=5,R=M and NAS SHA/native readback or retain actual blocker.'
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
session.prepare_session(l,resume=True,round_scope=scope)
with session.session_scope(l) as timer,timer.stage('representative_validation'):
 receipt=previous.representative(Path('D:/git/quant-research'),ART/'representative')
 session.record_validation(l,receipt)
 write_json(REPORT/'receipts/representative.json',receipt)
 print(json.dumps(receipt))
