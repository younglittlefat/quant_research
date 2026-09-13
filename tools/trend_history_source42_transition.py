"""Bind completed source42 raw evidence before the next funded-interface phase."""
from copy import deepcopy
from pathlib import Path
import shutil

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'


def main():
    folder = OUT / 'input-preparation-final/source42-transition-v1'
    require(not folder.exists(), 'source42 transition already exists')
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    trial = state['trials']['TREND-HISTORY-SOURCE-FOLLOWUP-42']
    require(state['lease'] is None and trial['status'] == 'completed' and not trial['reflection'].get('pending'), 'source42 must be completed')
    pointer_ref = ref(OUT / 'index-financial-sources-latest.json')
    pointer = read_json(verify_ref(pointer_ref, ROOT))
    require(Path(pointer['root']).parent.name == trial['trial_id'], 'source42 pointer differs')
    summary_ref = ref(Path(pointer['root']) / 'summary.json')
    finding = read_json(verify_ref(summary_ref, ROOT))
    require(finding['complete_leaves'] == 40 and not finding['unresolved_leaves'] and finding['remaining_requests'] == 0, 'source42 coverage differs')
    folder.mkdir()
    shutil.copyfile(__file__, folder / Path(__file__).name)
    write_json(folder / 'transition.json', dict(source_trial_id=trial['trial_id'], summary_ref=summary_ref, pointer_ref=pointer_ref,
        source_bundle=pointer['bundle'], actual_usage=trial['attempts'][-1]['settled_usage'], candidate_returns_computed=0,
        boundary='Bind completed raw queries as source preparation, preserving all prior failures and China yield permission blocks. This changes no formula, account gate, budget, usage or strategy judgment.', code_ref=ref(folder / Path(__file__).name)))
    bundle = ledger.store.freeze_tree(folder)
    mandate = deepcopy(ledger.mandate(state))
    mandate['historical_index_financial_source_capture_ref'] = summary_ref
    mandate['historical_index_financial_source_transition_ref'] = ref(folder / 'transition.json')
    receipt = ledger.revise(dict(mandate=mandate, authorization_ref=mandate['requirements_ref'],
        reason='Bind the completed40-query followup as raw preparation evidence before the original funded-interface phases. Preserve every prior source failure, China permission boundary, budget/usage value, formula, criteria, account admission and sample.'))
    path = OUT / 'source42-mandate-transition-receipt.json'
    require(not path.exists(), 'source42 transition receipt exists')
    write_json(path, receipt)
    after = ledger.status()['state']
    require(after['used'] == state['used'] and ledger.mandate(after)['budget'] == ledger.mandate(state)['budget'], 'source42 binding changed resource accounting')
    print(dict(actual_usage=trial['attempts'][-1]['settled_usage'], transition_bundle=bundle, receipt_ref=ref(path)), flush=True)


if __name__ == '__main__':
    main()
