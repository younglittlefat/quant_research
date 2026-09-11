"""Resume the same AER mandate and freeze a data-only universe before selection."""
from copy import deepcopy
from pathlib import Path
import json
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.core.experiment import canonical_hash
from quant_research.lanes.aer_actual import prepare
from quant_research.lanes.aer_source_preflight import quote_preflight

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('D:/git/quant-research')
OUT = ROOT/'artifacts/aer-data-readiness-v2'
TRIAL = 'AER-DATA-READINESS-25'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()
    state = before['state']
    assert state['lease'] is None and state['used']['trials'] == 24
    assert TRIAL not in state['trials'] and not OUT.exists()
    OUT.mkdir(parents=True)
    write_json(OUT/'handoff-before.json', ledger.handoff())
    old = deepcopy(ledger.mandate(state))
    mandate = deepcopy(old)
    for key, amount in {'trials': 24, 'attempts': 30, 'seconds': 28800.,
                        'data_calls': 200, 'storage_bytes': 2147483648}.items():
        mandate['budget'][key] += amount
    mandate['plan_allocation'] = {'engineering': 28, 'research': 20}
    mandate['objective'] = '持续寻找足以替代每日部署的自适应ETF；先验证8000积分内数据可完整回测，再设计策略；保留失败与未来确认边界'
    mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')
    mandate['constraints']['design_data_gate'] = 'Already verified and replayable inputs before strategy design; backfillable is not design-ready.'
    # Only path and current implementation identities change here; Base targets,
    # snapshots, clocks, thresholds and confirmation statistics stay frozen.
    for provider in list(mandate['benchmarks'].values())+[mandate['qualification']]:
        provider['entrypoint'] = ref(ROOT/'src/quant_research/lanes/aer_actual.py')
        provider['config']['snapshot_root'] = str(SOURCE/'artifacts/snapshots-v3/etf')
    write_json(OUT/'mandate.json', mandate)
    write_json(OUT/'revision-receipt.json', ledger.revise({
        'mandate': mandate,
        'reason': '2026-09-11 explicit standing user authorization to continue in a worktree; add bounded resources to the SAME lineage, without resetting any old usage or scientific threshold.',
        'authorization_ref': mandate['requirements_ref']}))
    after = ledger.status()['state']
    for key in ['used', 'exposures', 'confirmations', 'trials', 'last_round']:
        assert after[key] == state[key], key
    assert mandate['statistics'] == old['statistics'] and mandate['criteria'] == old['criteria']
    direction = 'data-ready-universe-20260911'
    ledger.direction({'direction_id': direction,
        'mechanism': '设计前全字段来源可回测性核对（工程盘点，无候选公式）',
        'difference': 'Audit every permitted carrier before choosing a mechanism; incomplete data cannot enter the design-ready universe.',
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 1,
                  'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available',
        'first_falsifier': 'Any admitted carrier has an unexplained missing field/date, or removing unavailable carriers changes a nonzero Base target.',
        'priority_reason': 'User explicitly requires executable data before strategy design.',
        'memory_query': 'source',
        'memory_application': 'Preserve SOURCE-18/19 failures and six verified suspension dates; preserve A01/A02/A12 insufficient power and all 24 old plans.'})
    ledger.decide({'mode': 'focused', 'direction_id': direction,
        'reason': 'Prepare data before economic selection.',
        'next_action': 'Freeze coverage and the exact usable universe, with no candidate return calculation.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': direction, 'stage': 'source_check',
        'kind': 'diagnostic', 'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Some non-Base carriers are incomplete; all actual nonzero Base targets have complete frozen quotes.',
        'falsifier': 'A candidate-design input is incomplete or an actual Base target must be discarded.',
        'resources': {'seconds': 300., 'data_calls': 0, 'storage_bytes': 16777216},
        'memory_application': 'No speculative formula, no permission inference from points alone, no universal forward fill.',
        'diagnostic_question': 'Which carriers and fields are already complete, and can the same Base be retained?',
        'diagnostic_code_ref': ref(Path(__file__)),
        'data_refs': [ref(SOURCE/'artifacts/snapshots-v3/etf/manifest.json'),
                      ref(SOURCE/'reports/aer-cohorts-v1/source-and-funding-review.md')]})
    token = ledger.claim(TRIAL, owner='primary-agent-aer197', lease_seconds=600)['token']
    started = time.perf_counter()
    try:
        provider = mandate['benchmarks']['deployed']
        request = {'config': provider['config'], 'workspace': str(ROOT),
                   'execution': mandate['execution'], 'constraints': mandate['constraints'],
                   'window': {'start': '2021-07-01', 'end': '2026-07-16'}}
        prepared = prepare(request)
        full = prepared['source_preflight']
        blocked = sorted({r['code'] for r in full['missing']})
        ready = sorted(set(mandate['constraints']['assets'])-set(blocked))
        active = prepared['targets'].columns[prepared['targets'].ne(0).any()].tolist()
        assert not set(active) & set(blocked)
        quotes = {k: v[ready] for k, v in prepared['adapter'].quotes.items()}
        selected = quote_preflight(quotes, sources=prepared['adapter'].sources)
        assert selected['execution_inputs_ready']
        snapshot = Snapshot(SOURCE/'artifacts/snapshots-v3/etf')
        table_refs = [ref(snapshot.root/e['file']) for e in snapshot.manifest['entries'].values()]
        for source_ref in table_refs:
            assert file_hash(CentralStore().resolve(source_ref['sha256'])) == source_ref['sha256']
        narrowed = deepcopy(provider)
        narrowed['config']['execution_codes'] = ready
        write_json(OUT/'base-provider.json', narrowed)
        write_json(OUT/'full-coverage.json', full)
        write_json(OUT/'ready-coverage.json', selected)
        write_json(OUT/'source-manifest.json', {'snapshot_identity': snapshot.identity,
            'tables': table_refs, 'limitations': snapshot.manifest.get('limitations')})
        result = {'status': 'quote_inputs_ready_pending_account_and_feature_validation',
            'schema': 1, 'window': request['window'], 'sessions': len(prepared['sessions']),
            'permitted_carriers': len(mandate['constraints']['assets']),
            'complete_quote_carriers': ready, 'excluded_before_design': blocked,
            'base_active_carriers': active, 'base_nonzero_targets_preserved': True,
            'unexplained_cells_in_selected_quotes': 0,
            'candidate_design_allowed': False,
            'remaining': ['Verify source permissions and signal fields on actual archived bytes.',
                          'Replay and reconcile Base with the reduced zero-only columns before design.'],
            'deployment_qualified': False,
            'code_sha256': canonical_hash(runtime_identity()),
            'candidate_returns': None}
        write_json(OUT/'result.json', result)
        bundle = CentralStore().freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed': f'{len(ready)} complete quote carriers; {len(blocked)} excluded before design; all {len(active)} active Base carriers retained.',
                'explanation': 'Source completeness defines a restricted research universe before any new economic formula. Quote completeness alone is not a permission or feature-data certificate.',
                'memory_application': 'No suspension prices invented; no current-vintage data declared first-publication data; old failures and budgets retained.',
                'next_action': 'Validate source receipts and signal inputs and reconcile actual Base accounts before selecting a strategy.'})
        write_json(ROOT/'reports/aer-data-readiness-v2.json', {'result': result, 'evidence_ref': bundle,
            'handoff': ledger.handoff(compact=True)})
        print(json.dumps(result, ensure_ascii=True))
    except Exception as exc:
        ledger.fail(token, kind='data', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()
