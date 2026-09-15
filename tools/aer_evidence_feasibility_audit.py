"""Read old source gates and size the existing development noise; no new alpha."""
from pathlib import Path
import io
import json
import math
import time

import numpy as np
import pandas as pd
from scipy.stats import norm

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-evidence-feasibility-v1'
HISTORY = ROOT/'artifacts/aer-history-v5'
DEV = ROOT/'artifacts/aer-day-night-development-v1'
LEGACY = '20260723_adaptive_etf_rotation_iter152_option_surface_formal_v8'
TRIAL = 'AER-EVIDENCE-FEASIBILITY-34'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def old_csv(name):
    doc = read_json(HISTORY/(LEGACY+'-'+name+'.json'))
    if 'body' in doc:
        return pd.read_csv(io.StringIO(doc['body']))
    path = Path(doc['path'])
    assert file_hash(path) == doc['sha256']
    return pd.read_csv(path)


def power_envelope():
    """Reproduce frozen SE from native accounts; extrapolation is conditional."""
    refs = read_json(DEV/'accounts.json'); run = RunStore(DEV/'run')
    expected = read_json(DEV/'result.json')['gates']
    accounts = {key: run.load_account(r['account_id'], r['identity'], required=True)[0]
                for key, r in refs.items()}
    rows = []
    z = float(norm.ppf(1-.05/4)); z_power = float(norm.ppf(.8))
    maximum_se = .01/(z+z_power)
    for other in ['deployed', 'total_trend']:
        for variant in ['normal', 'cost']:
            key = other+':'+variant
            a = accounts['information:'+variant]['daily_equity'].set_index('trade_date')
            b = accounts[key]['daily_equity'].set_index('trade_date')
            assert a.index.equals(b.index)
            excess = a.daily_return-b.daily_return
            n = len(excess)//20
            blocks = excess.iloc[:n*20].to_numpy().reshape(n, 20).mean(axis=1)*252
            se = float(blocks.std(ddof=1)/np.sqrt(n))
            saved = expected[key]['evidence']['power_planning']
            assert math.isclose(se, saved['annualized_standard_error'], abs_tol=1e-13)
            mde = (z+z_power)*se
            assert math.isclose(mde, saved['mde_at_80pct_power'], abs_tol=1e-13)
            required_blocks = math.ceil(n*(se/maximum_se)**2)
            # Arithmetic planning scenario only; never append or fabricate observations.
            extra_year_n = n+252//20
            rows.append({'comparison': key, 'observed_sessions': len(excess), 'blocks': n,
                'annualized_standard_error': se, 'mde_80pct': mde,
                'power_for_1pp': float(norm.cdf(.01/se-z)),
                'conditional_extra_252session_power': float(norm.cdf(.01/(se*math.sqrt(n/extra_year_n))-z)),
                'conditional_required_independent_blocks': required_blocks,
                'conditional_total_session_equivalent': required_blocks*20,
                'conditional_year_equivalent': required_blocks*20/252,
                'scope': 'A198 frozen development only. Equal-variance independent-block extrapolation is an arithmetic sensitivity, not a predicted time-to-success or proof that any other strategy is impossible.'})
    return {'alpha_per_comparison': .05/4, 'effect': .01, 'target_power': .8,
            'maximum_annualized_standard_error': maximum_se, 'rows': rows,
            'accounts_recomputed': 0, 'verified_cached_accounts': len(refs)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; mandate = ledger.mandate(state)
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    assert mandate['criteria']['minimum_meaningful_effect'] == .01
    assert mandate['criteria']['target_power'] == .8
    source_note = {'checked_at': '2026-09-11', 'kind': 'official_document_review_only',
        'opt_basic': {'minimum_points': 5000, 'url': 'https://tushare.pro/document/2?doc_id=158',
                      'limitation': 'Current adjusted exercise price and multiplier are documented; this is not historical adjustment-vintage proof.'},
        'opt_daily': {'minimum_points': 2000, 'url': 'https://tushare.pro/document/2?doc_id=159',
                      'row_limit': 15000, 'limitation': 'Daily OHLC/settle/volume/OI do not establish complete valid option surfaces or opening depth.'},
        'etf_auction': {'separate_permission': True, 'history_start': '2025-01',
                        'url': 'https://tushare.pro/document/2?doc_id=493',
                        'limitation': 'A separate permission is outside an assertion of availability by 8000 points alone, and the documented history does not cover the 2021-2023 development sample.'},
        'actual_option_requests': 0, 'new_option_data_ready': False,
        'reason_no_request': 'Exact old hypotheses are closed or source-blocked. No demonstrated new consumed-data difference or materially new economic hypothesis justifies re-querying or designing an option strategy.'}
    write_json(HISTORY/'official-permission-review.json', source_note)
    history_bundle = CentralStore().freeze_tree(HISTORY)
    direction = 'source-contract-and-development-information-boundary'
    ledger.direction({'direction_id': direction,
        'mechanism': '既有来源逐项资格与开发识别能力的工程复核',
        'difference': 'No candidate or source acquisition: preserve I152 aggregate/item gate conflicts and reproduce the A198 development SE from verified native accounts.',
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 20,
                  'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available',
        'first_falsifier': 'Exact archived item gates resolve differently or saved A198 native accounts do not reproduce the reported standard errors.',
        'priority_reason': 'Avoid treating broad source labels, zero active variance, or one more short window as qualification.',
        'memory_query': 'power',
        'memory_application': 'Read I99 and I152 exact definitions and final decisions, plus retained I193/I194/I195 and A197/A198 sample failures. No formula/window/threshold rescue.'})
    ledger.decide({'mode': 'focused', 'direction_id': direction,
        'reason': 'Audit evidence feasibility without designing a new option candidate or seeing new returns.',
        'next_action': 'Verify old source gates and native A198 SE; archive the limited arithmetic planning result.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': direction, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2023-12-29'},
        'expected': 'I152 has10 item-level source blocks despite15 aggregate passes; all A198 contrasts remain underpowered at1pp.',
        'falsifier': 'Exact source tables or independent cached-account verification disagree with the frozen reports.',
        'resources': {'seconds': 120., 'data_calls': 0, 'storage_bytes': 8388608},
        'memory_application': 'These outcomes were already observed. This is an engineering audit, not a preregistered economic test or new negative strategy evidence.',
        'diagnostic_question': 'What does the existing evidence permit, and can an additional short sample plausibly repair the measured A198 identification gap under unchanged assumptions?',
        'diagnostic_code_ref': ref(Path(__file__)),
        'data_refs': [history_bundle, ref(DEV/'accounts.json'), ref(DEV/'result.json')]})
    token = ledger.claim(TRIAL, owner='primary-agent-evidence-feasibility', lease_seconds=300)['token']
    started = time.perf_counter(); OUT.mkdir()
    try:
        support = old_csv('source_support_matrix'); gate = old_csv('item_source_gate')
        closed = old_csv('closeout_matrix')
        assert len(support) == len(gate) == len(closed) == 15
        assert support.source_gate_passed.all() and gate.source_supported.sum() == 5
        assert not closed.success_pass.any()
        blocked = gate.loc[~gate.source_supported, 'item_id'].tolist()
        contracts = read_json(HISTORY/(LEGACY+'-research_item_contracts.json'))['body']['items']
        assert {i['item_id'] for i in contracts if not i['formal_source_ready']} == set(blocked)
        info = power_envelope(); write_json(OUT/'power-envelope.json', info)
        result = {'status': 'blocked_qualification', 'new_economic_candidate': False,
            'legacy_source_conflict': {'aggregate_passes': 15, 'item_passes': 5, 'item_blocked': blocked,
                'rnd_formation_coverage': float(gate.rnd_formation_coverage.iloc[0]),
                'required_rnd_coverage': .75, 'replacement_passes': 0,
                'rule': 'Exact item source gate and contract control eligibility; broad source support is insufficient. Preserve both historical records.'},
            'source_document_review': source_note, 'development_noise': info,
            'candidate_full_return': None, 'deployment_qualified': False,
            'future_confirmation': {'minimum_sessions': mandate['statistics']['min_sessions'],
                'registered_candidates': state['confirmations'],
                'rule': 'Only a qualified frozen candidate may register a future unobserved confirmation window. Extra historical data and resampling cannot create that window.'},
            'new_market_calls': 0,
            'next_action': 'Continue only a materially distinct source-ready proposition with a defensible information budget, or an evidenced source change. Do not rerun closed options, tune A198, or interpret another252 sessions as a sufficient statistical repair.'}
        write_json(OUT/'result.json', result); write_json(OUT/'history-ref.json', history_bundle)
        bundle = CentralStore().freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed': 'I152 has10 actual source blocks and0 replacement passes; A198 native SE reproduces and a short equal-noise extension remains underpowered.',
                'explanation': 'Source coverage and usable identifying information are separate requirements. Conditional square-root sample arithmetic is not a time forecast or universal impossibility claim.',
                'memory_application': 'Preserve old aggregate/item contradictions and all negative/source/sample boundaries. No new economic quota, fees, account replays or candidate returns.',
                'next_action': result['next_action']})
        ledger.converge({'direction_id': direction, 'verdict': 'inconclusive',
            'reason': 'The retained source and statistical evidence cannot certify a replacement.',
            'failure_boundary': 'Exact I152 source gates and existing A198 development noise only; not a claim that all8000-point strategies fail.',
            'reopen_condition': 'A materially different ready-data mechanism, or verified independent source/data change. Never lower existing thresholds to manufacture a pass.',
            'next_action': result['next_action']})
        write_json(ROOT/'reports/aer-evidence-feasibility-v1.json',
                   {'result': result, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)})
        print(json.dumps({'result': result, 'evidence_ref': bundle}, ensure_ascii=True))
    except Exception as exc:
        ledger.fail(token, kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()
