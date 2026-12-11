from pathlib import Path
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';TID='AER226-BOND_EQUITY_RISK_SHARE-FIXED_BOND-DEVELOPMENT'
report=ROOT/'reports'/RUN/'candidates/AER226-06';art=ROOT/'artifacts/research-sessions'/RUN
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
rr=session.reference(report/'review-initial-failure.md'); er=session.reference(report/'economic-review-initial-failure.json')
summary={'ref':rr,'scope':'Only seven original native accounts; missing matched cost/delay and failed matched normal implementation.'}
l.reflect({'trial_id':TID,'observed':'Seven original accounts exist; fixed bond held 545 days but no new-rule buy, so old new_trade declaration failed. Two matched stress accounts absent.','explanation':'Frozen implementation claim invalid for static strong control; no complete or qualified matched comparison. Economic partial review preserves all original books.','next_action':'Use a separately frozen repair with holding declaration for static control and preserve old comparison as incomplete.','memory_application':'AER223-07 fixed bond benchmark and AER221-02 inverse-volatility family; initial failure is a participation-declaration error, not a return-based rejection.','failure_boundary':'Old trial stays blocked and cannot count as complete; repair cannot erase original comparison, PIT/capacity/future confirmation remain unknown.','learning_refs':[er,rr], 'asset_attribution':summary,'regime_attribution':summary,'bad_windows':summary,'concentration':summary,'information_clock':'T-close causal formation; T+1/T+2 execution, no PIT first-vintage or exact opening depth proof.','control_findings':summary})
p=session.task_progress(l)
from quant_research.adapters.storage import write_json
write_json(art/'progress.json',p)
print({k:p[k] for k in ('N','M','R','ready')})
