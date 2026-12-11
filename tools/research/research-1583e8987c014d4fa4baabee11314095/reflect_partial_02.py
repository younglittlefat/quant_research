"""Append required six-part reflection for the preserved blocked duration attempt."""
from pathlib import Path
import json
import sys
ROOT=Path.cwd().resolve(); RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN; REPORT=ROOT/'reports'/RUN/'candidates/AER235-02'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
TID='AER235-DURATION_COST_HURDLE-DEVELOPMENT'
a=read_json(REPORT/'analysis-initial-failure.json')
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
er=session.reference(REPORT/'economic-review-initial-failure.json')
rr=session.reference(REPORT/'review-initial-failure.md')
s=session.reference(REPORT/'partial-native-summary.json')
summary={'ref':s,'scope':'Four original native accounts; no matched roles, only one candidate normal role failed new_trade claim.'}
l.reflect({'trial_id':TID,'observed':a['controls_and_qualification'],'explanation':a['decision'],
 'next_action':'Run explicit same-candidate participation-declaration repair; preserve old trial and four accounts.',
 'memory_application':'AER232-02 loss-defense parent: original frozen code replays the 26,796 matched target cells. One-direction cost-hurdle path has no independent switch evidence.',
 'failure_boundary':'Four accounts only; no matched parent and no stress candidate, no complete outcome; repaired holding cannot certify a two-way switch.',
 'learning_refs':[er,rr,s], 'asset_attribution':summary,'regime_attribution':summary,
 'bad_windows':summary,'concentration':summary,
 'information_clock':'T-close causal formation, T+1/T+2 execution; first-vintage PIT and opening depth uncertified.',
 'control_findings':summary})
p=session.task_progress(l);write_json(ART/'progress.json',p)
print(json.dumps({k:p[k] for k in ('N','M','R','ready')},ensure_ascii=False))
