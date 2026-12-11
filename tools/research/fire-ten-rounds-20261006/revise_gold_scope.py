"""Record a gold-only candidate scope revision before new targets or returns."""
from copy import deepcopy
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / 'reports/fire-ten-rounds-20261006'
CHILD = Path('D:/git/quant-research-fire-ten-20261006-01')
RUN = 'research-57d530878e7d46c8849c0d64e6d5929c'
LANE = 'bank_fire_cashflow'


def main():
    receipt = REPORT / 'receipts/gold-scope-revision.json'
    assert not receipt.exists()
    authorization = REPORT / 'gold-scope-decision.md'
    proposal = CHILD / 'reports' / RUN / 'gold-scope-amendment-proposal.json'
    audit = CHILD / 'artifacts/research-sessions' / RUN / 'gold-carrier-audit.json'
    proposal_body, source = read_json(proposal), read_json(audit)
    assert source['no_candidate_targets'] and source['no_candidate_accounts']
    store = CentralStore()
    body, session_revision = store.get('research_session', LANE + '/' + RUN)
    assert body['status'] == 'active' and not body['comparisons']
    ledger = MySQLResearchLedger(LANE, workspace=ROOT, store=store)
    before_status = ledger.status()
    before = ledger.mandate(before_status['state'])
    delta = proposal_body['only_proposed_economic_diff']
    assert set(delta) == {'constraints.assets'}
    assert before['constraints']['assets'] == delta['constraints.assets']['before']
    assert delta['constraints.assets']['after'] == before['constraints']['assets'] + ['518880.SH']
    after = deepcopy(before)
    after['constraints']['assets'].append('518880.SH')
    assert after != before
    before_path = REPORT / 'receipts/mandate-before-gold.json'
    after_path = REPORT / 'receipts/mandate-after-gold.json'
    write_json(before_path, {'mandate': before, 'ledger_sequence': before_status['sequence'],
                             'ledger_sha256': before_status['sha256'],
                             'session_revision': session_revision})
    write_json(after_path, after)
    refs = [reference(p) for p in (authorization, proposal, audit, before_path, after_path, Path(__file__))]
    store.archive_evidence(refs, ROOT)
    store.resolve_many(r['sha256'] for r in refs)
    result = ledger.revise({'mandate': after,
                            'reason': 'FIRE new ten-round research: add only 518880.SH to candidate assets after source admission and parent review; all execution, statistical and qualification rules unchanged.',
                            'authorization_ref': reference(authorization)})
    current = ledger.status()
    assert ledger.mandate(current['state']) == after
    record = {'status': 'revised', 'run_id': RUN, 'economic_diff': delta,
              'authorization_ref': reference(authorization), 'proposal_ref': reference(proposal),
              'source_audit_ref': reference(audit), 'before_ref': reference(before_path),
              'after_ref': reference(after_path), 'revision_sequence': result['sequence'],
              'revision_sha256': result['sha256'], 'central_readback': True,
              'candidate_targets_before_revision': 0, 'candidate_accounts_before_revision': 0,
              'reference_handling': 'Already inherited old-scope 1872 references; child must continue the same task and pass native full-matrix verification without replay. Candidate scope extension does not recertify or recompute them.'}
    write_json(receipt, record)
    store.archive_evidence([reference(receipt)], ROOT)
    store.resolve(reference(receipt)['sha256'])
    print('Gold-only scope revision archived and read back:', result['sequence'], flush=True)


if __name__ == '__main__':
    main()
