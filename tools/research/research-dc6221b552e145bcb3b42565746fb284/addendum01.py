"""Append the AER237-01 original-account and historical-control interpretation."""
from pathlib import Path
from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-dc6221b552e145bcb3b42565746fb284'
TID = 'AER237-SECTOR_LEADER-DEVELOPMENT'
current = ROOT / 'reports' / RUN / 'candidates' / 'AER237-01'
prior = ROOT / 'reports' / 'research-f639779ade4b4ff2b87f42f33ff0b9b3' / 'candidates' / 'AER236-03'
refs = [session.reference(current / 'addendum.md'), session.reference(current / 'mechanism-audit.json'),
        session.reference(prior / 'review.md'), session.reference(prior / 'result-reference.json')]
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
state = ledger.status()['state']
existing = state['trials'][TID]['reflection']
if any(row.get('learning_refs', []) == refs for row in state['trials'][TID].get('reflections', [])):
    print('already reflected')
else:
    payload = {**existing, 'trial_id': TID,
        'observed': 'Three native scenarios executed the sector leader switch: six sector codes all bought/held, but all three net returns trail the exact AER236-03 parent; normal volatility and fees rise.',
        'explanation': 'The selected-top-two action is implemented, yet normal/cost/delay annual returns trail the exact parent by 1.281/1.711/0.062pp. Normal volatility rises 6.652% to 7.329% and fees 1849.45 to 2242.45 CNY. Historical fixed six-sector basket is weaker but not the formal paired control. The concentrated-winners claim is weakened and not promoted.',
        'memory_application': existing['memory_application'] + ' Addendum: executed concentrated winners fail the exact parent across three scenarios; historical fixed basket cannot substitute for the paired control.',
        'next_action': 'Preserve frozen accounts and review; only an independent prespecified same-formula validation passing original power, risk, PIT, capacity and future-confirmation gates can reopen.',
        'failure_boundary': 'Concentration increases risk/fees and loses to the exact parent here; exposed cohort and insufficient 1pp/80% power preclude promotion.',
        'learning_refs': refs}
    with session.session_scope(ledger) as timer, timer.stage('economic_review_addendum'):
        ledger.reflect(payload)
    write_json(current / 'addendum-reflection.json', {'trial_id': TID, 'refs': refs, 'explanation': payload['explanation']})
    print('reflected', session.reference(current / 'addendum.md'))
