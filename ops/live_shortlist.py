"""List owner-nominatable strategies from current central deliveries. Read only."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.readback import prefetch_refs
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.live_selection import nomination_decision_v2, nomination_evidence
from quant_research.core.evaluation import metrics
from quant_research.core.lookahead_diagnostics import (c3_margin_and_stress_batch, evaluate_diagnostics_2020, summarize_c1_to_c10,
                                                       validate_window)
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import verify_attestation
from quant_research_backtest_service.qualification import _T43_ACCOUNT_FULL_SESSION_BAR, _TREND_FULL_SESSION_BAR
from quant_research_observatory.data import ObservatoryData
from quant_research_observatory.lookahead import CERTIFICATE_PATHS
from quant_research_observatory.live import fetch_live
from ops.backtest_service.verify import approved_release


ROOT = Path(__file__).resolve().parents[1]
SPIRAL_ERRATA = ROOT / 'reports/spiral-full-reaudit-20261208/errata.json'
LIVE_AUDIT_ERRATA = ROOT / 'reports/live-deployed-strategies-audit-20261208/errata.json'
ERRATA_FILES = (SPIRAL_ERRATA, LIVE_AUDIT_ERRATA, *(ROOT / path for path in CERTIFICATE_PATHS.values()))


def load_errata(paths=ERRATA_FILES):
    entries = []
    for path in paths:
        if path.is_file():
            doc = json.loads(path.read_bytes())
            entries.extend(doc['nomination_errata'] if 'nomination_errata' in doc else doc['entries'])
    return entries


def contamination_status(*sources):
    for source in sources:
        if not isinstance(source, dict):
            continue
        status = source.get('hard_lookahead_status')
        if status in ('hard_lookahead_contaminated', 'contaminated_sw2021_taxonomy') or source.get('hard_lookahead_contaminated') is True:
            return status or 'hard_lookahead_contaminated'
    return None


def apply_errata(rows, entries):
    """Bind historical result hashes and registered item IDs before merging versions."""
    exact = {(e['lane'], e['result_ref']['sha256']): contamination_status(e)
             for e in entries if e.get('binding') == 'exact_result' and contamination_status(e)}
    per_comparison = {(e['lane'], e['comparison_id'], e['result_ref']['sha256']): contamination_status(e)
                      for e in entries if e.get('binding') == 'exact_comparison' and contamination_status(e)}
    index = {(e['lane'], key): contamination_status(e) for e in entries
             if e.get('binding') not in ('exact_result', 'exact_comparison') and contamination_status(e)
             for key in ((e.get('result_ref') or {}).get('sha256'), e['item'], e['role']) if key}
    identified = {}
    for row in rows:
        status = contamination_status(row) or next((index[row['lane'], key] for key in
            (row.get('result_sha256'), row.get('item'), row.get('candidate_id'))
            if (row['lane'], key) in index), None)
        if status:
            identified[row['lane'],row['candidate_id']] = status
    result = []
    for row in rows:
        status = (identified.get((row['lane'],row['candidate_id'])) or exact.get((row['lane'], row.get('result_sha256')))
                  or per_comparison.get((row['lane'], row.get('comparison_id'), row.get('result_sha256'))))
        if status:
            row = {**row, 'qualified': False, 'hard_lookahead_contaminated': True, 'hard_lookahead_status': status,
                   'reasons': list(dict.fromkeys([*row.get('reasons', []), status]))}
        result.append(row)
    return result


def nomination_lists(rows, entries):
    rows = apply_errata(rows, entries)
    latest = merge_versions(rows)
    winners = [r for r in latest if r['performance_match']]
    blocked = [r for r in rows if contamination_status(r)]
    visible_refs = {(r['lane'], r.get('result_sha256')) for r in blocked}
    visible_roles = {(r['lane'], r['candidate_id'], r.get('run_id')) for r in blocked}
    visible_comparisons = {(r['lane'], r.get('comparison_id'), r.get('result_sha256')) for r in blocked}
    for entry in entries:
        if not contamination_status(entry):
            continue
        digest = (entry.get('result_ref') or {}).get('sha256')
        if entry.get('binding') == 'exact_comparison':
            visible = (entry['lane'], entry['comparison_id'], digest) in visible_comparisons
        elif digest:
            visible = (entry['lane'], digest) in visible_refs
        else:
            visible = (entry['lane'], digest) in visible_refs or (entry['lane'], entry['role'], entry.get('run_id')) in visible_roles
        if not visible:
            blocked.append({**entry, 'source': 'historical_erratum', 'qualified': False})
    return dict(evaluated_comparisons=len(latest), decision_counts=dict(Counter(r['lane'] for r in latest)),
                performance_matches=len(winners), contaminated=blocked, historical_errata=entries,
                eligible=[r for r in winners if r['qualified'] and not r.get('full_day_opening_source')
                          and not contamination_status(r)],
                requires_nomination_review=[r for r in winners if not r['qualified'] and not r.get('full_day_opening_source')],
                requires_corrected_opening=[r for r in winners if r.get('full_day_opening_source')])


# Frozen replay names for the same deployed policies. Never map a research
# benchmark or a different policy merely because it belongs to the same lane.
REPLAY_NAMES = {
    ('adaptive_etf_rotation', 'adaptive_etf_rotation_top1/current_rule_daily_prefix'): 'adaptive_etf_rotation_top1',
    ('trend_following', 'Source85_complete_fallback_plus_original_T42_12_2021'): 'trend_current_default_family_mix',
}


def live_strategies():
    schedule = json.loads((ROOT / 'ops/daily/schedule.json').read_bytes())
    checked = subprocess.run([schedule['python'], '-B', '-m', 'automation.ths_trader.scripts.auto_trade_daily_signals',
        '--check-config', '--scheduler-config', 'config/local/daily_signal_scheduler.yaml',
        '--config', 'signal_generator/config/easytrader.runtime.json'], cwd=schedule['engine_root'],
        capture_output=True, check=True, encoding='utf-8')
    scope = json.loads(checked.stdout)
    live = fetch_live()
    active = {r['strategy_id']: r['lane_id'] for r in live['strategies']
              if r['enabled'] and r['status'] not in ('unknown', 'shadow', 'disabled', 'historical_live')
              and r['strategy_id'] in scope['strategy_ids']}
    if scope['blockers'] or set(active) != set(scope['strategy_ids']):
        raise ValueError('Scheduled trading scope and running signal service do not agree')
    return active


def active_incumbent(lane, role, provider, active):
    if role != 'deployed':
        return None
    frozen = provider['strategy_id']
    strategy = REPLAY_NAMES.get((lane, frozen), frozen)
    return strategy if active.get(strategy) == lane else None


def incumbent_for(plan, active):
    binding = plan['delivery_contract']
    return active_incumbent(plan['lane'], binding['base_role'], binding['base_provider'], active)


def trial_incumbent(row, versions, active):
    mandate = versions[row['mandate_sha256']]
    if mandate['lane'] != row['lane'] or mandate['target'] != row['base_role']:
        raise ValueError('Comparison differs from its frozen trial mandate')
    return active_incumbent(mandate['lane'], mandate['target'], mandate['benchmarks'][mandate['target']], active)


def standard_window(start, end):
    return start == '2020-01-02' and bool(end and end >= '2026-01-01')


def limitations(qualification):
    if not isinstance(qualification, dict):
        return qualification
    findings = qualification.get('limitations', {})
    if isinstance(findings, dict):
        return {name: entry.get('status') for name, entry in findings.items() if isinstance(entry, dict)}
    return findings


def opening_issue(reader, row, book):
    """Identify the exact historical opening implementations, including unsigned accounts."""
    if row['lane'] != 'trend_following':
        return None
    context = book['comparison_context']
    if (context.get('engine') == 'PeriodTrend'
            and (context.get('sources') or {}).get('original_account') == _T43_ACCOUNT_FULL_SESSION_BAR):
        return _T43_ACCOUNT_FULL_SESSION_BAR
    if context.get('engine') == 'SignalTrend':
        result = reader._json((book.get('service_result') or {}).get('original_result_ref') or row['result_ref'])
        role = row.get('candidate_role') or 'candidate'
        accounts = result.get('accounts') or {}
        account = accounts.get(role) or accounts.get(role + ':normal') or {}
        files = (account.get('identity') or {}).get('computation_files') or {}
        if files.get('markets/trend_account.py') == _TREND_FULL_SESSION_BAR:
            return _TREND_FULL_SESSION_BAR
    return None


def signed_opening_issue(qualification):
    if isinstance(qualification, dict) and isinstance(qualification.get('limitations'), dict):
        finding = qualification['limitations'].get('opening_full_session_bar_lookahead') or {}
        if finding.get('status') == 'confirmed':
            return finding['proof_sha256'][0]
    return None


def comparison(lane, item, cid, incumbent, window, cash, pair, source, reference, *, evidence=None, batched_c3=None, **provenance):
    if not standard_window(window['start'], window['end']) or not isinstance(cash, (float, int)) or cash <= 0:
        raise ValueError('Expected the standard funded continuous account')
    a, b = pair['candidate'], pair['control']
    evidence = evidence or {}
    authenticated = evidence.get('formation_authenticated')
    findings = provenance.get('limitations') or {}
    if (evidence.get('formation_unauthenticated') is True or evidence.get('status') == 'formation_unauthenticated'
            or 'formation_unauthenticated' in (evidence.get('limitations') or {})
            or 'formation_unauthenticated' in findings):
        authenticated = False
    diagnostics = evidence.get('diagnostics_2020')
    span = dict(start=window['start'], end=window['end'], sessions=a['sessions'])
    if all(role.get('daily_returns') is not None for role in (a, b)) and (
            not diagnostics or all(diagnostics.get(k, v) == v for k, v in span.items())):
        prior = (diagnostics or {}).get('flags', {})
        inputs = {}
        for role in (a, b):
            daily = pd.Series(role['daily_returns'])
            validate_window(daily, **span)
            measured = metrics(daily)
            if any(not math.isclose(measured[k], role[k], rel_tol=1e-10, abs_tol=1e-12)
                   for k in ('total_return', 'max_drawdown')):
                raise ValueError('Daily ledger differs from the signed account metrics')
        if not isinstance(prior.get('C3'), dict) or prior['C3'].get('bootstrap_se') is None:
            if batched_c3 is not None:
                prior = {**prior, 'C3': batched_c3}
                diagnostics = summarize_c1_to_c10(prior, **span)
            else:
                inputs['C3'] = dict(candidate_returns=a['daily_returns'], incumbent_returns=b['daily_returns'],
                                **{k: v for k, v in (evidence.get('stress_checks') or {}).items()
                                   if k in ('cost_2x', 'delay_1d')})
        previous_mix = prior.get('C8')
        if (not (isinstance(previous_mix, dict) and previous_mix.get('derisk_equivalent') is not None)
                and evidence.get('parent_strategy') == incumbent and a.get('average_gross_risk_exposure') is not None
                and b.get('average_gross_risk_exposure') is not None):
            inputs['C8'] = dict(candidate_returns=a['daily_returns'], parent_returns=b['daily_returns'],
                                avg_exp_cand=a['average_gross_risk_exposure'],
                                avg_exp_parent=b['average_gross_risk_exposure'])
        if inputs:
            calculated = evaluate_diagnostics_2020(inputs, **span)['flags']
            combined = summarize_c1_to_c10({**prior, **{k: calculated[k] for k in inputs}}, **span)
            if diagnostics and diagnostics.get('full_window') is False and any(diagnostics.get(k) != v for k, v in span.items()):
                combined['full_window'] = False
            diagnostics = combined
    if diagnostics and diagnostics.get('end', window['end']) != window['end']:
        diagnostics = {**diagnostics, 'full_window': False}
    decision = nomination_decision_v2(a, b, formation_authenticated=authenticated,
        noise_margin=evidence.get('noise_margin'), stress_checks=evidence.get('stress_checks'),
        diagnostics_2020=diagnostics)
    status = contamination_status(evidence, findings, provenance)
    if status:
        provenance.update(hard_lookahead_contaminated=True, hard_lookahead_status=status)
        decision['qualified'] = False
        decision['reasons'].append(status)
    return dict(lane=lane, item=item, candidate_id=cid, incumbent=incumbent,
                start=window['start'], end=window['end'], initial_cash=cash,
                candidate_return=a['total_return'], incumbent_return=b['total_return'],
                candidate_drawdown=a['max_drawdown'], incumbent_drawdown=b['max_drawdown'],
                sessions=a['sessions'], performance_match=decision['legacy_performance_match'], **decision,
                formation_authenticated=authenticated, prior_results_visible=evidence.get('prior_results_visible'),
                parent_strategy=evidence.get('parent_strategy'), declared_universe=evidence.get('declared_universe'),
                source=source, result_sha256=reference['sha256'], **provenance)


def registered_books(reader, snapshot, active, counts, errors):
    pending = []
    mandates = {}
    readback = reader.readback
    records = []
    for r in snapshot['comparisons']:
        if not (r['status'] == 'completed' and r['cohort'] == 'continuous'
                and standard_window(r['start'], r['end']) and r['research_scope'] == 'quant_research'):
            continue
        if r['base_role'] != 'deployed' or r['lane'] not in active.values():
            counts['research_benchmark_or_no_live_slot'] += 1
        else:
            records.append(r)
    if readback:
        prefetch_refs(readback.warm_json, (r['plan_ref'] for r in records if r.get('plan_ref')))

    for r in records:
        try:
            if r.get('plan_ref'):
                plan = reader._json(r['plan_ref'])
                if plan['lane'] != r['lane']:
                    raise ValueError('Frozen plan belongs to another lane')
                incumbent = incumbent_for(plan, active)
            else:
                lane = r['lane']
                if lane not in mandates:
                    ledger = MySQLResearchLedger(lane, workspace=ROOT, store=reader.store)
                    mandates[lane] = {v['sha256']: v['mandate'] for v in ledger.status()['state']['versions']}
                incumbent = trial_incumbent(r, mandates[lane], active)
            if not incumbent:
                counts['different_incumbent'] += 1
                continue
            book = reader._result_projection(r)
            if book.get('metrics_error') or book.get('comparability') != 'same_cohort_base':
                raise ValueError('Same-cohort normal candidate and deployed accounts could not be verified')
            if book.get('status', r['status']) != 'completed':
                counts['incomplete_result'] += 1
                continue
            pair = {'candidate': book['metrics'], 'control': book['base_metrics']}
            service = book.get('service_result') or {}
            run = service.get('run_id')
            qualification = book.get('qualification')
            evidence = {**(qualification if isinstance(qualification, dict) else {}), **nomination_evidence(book)}
            status = contamination_status(r, book, service, (book.get('nomination_evidence') or {}))
            if status:
                evidence.update(hard_lookahead_contaminated=True, hard_lookahead_status=status)
            for field in ('prior_results_visible', 'parent_strategy', 'declared_universe'):
                evidence.setdefault(field, r.get(field))
            nav_refs = [(book.get(field) or {}).get('nav_ref') for field in ('candidate_account', 'base_account')]
            if any(source.get('formation_authenticated') is False or source.get('formation_unauthenticated') is True
                   for source in (r, book, qualification if isinstance(qualification, dict) else {})):
                evidence['formation_authenticated'] = False
            kwargs = dict(lane=r['lane'], item=r.get('item_id') or r['trial_id'],
                cid=r.get('economic_candidate_id') or r['candidate_id'], incumbent=incumbent,
                window=r, cash=r['initial_cash'], pair=pair, source='service' if run else 'central_account',
                reference=r['result_ref'], evidence=evidence,
                comparison_id=r['comparison_id'], run_id=run, artifact_ref=service.get('artifact_ref'),
                name=r.get('name'), environment=service.get('environment'), task=r['record_key'],
                full_day_opening_source=signed_opening_issue(book.get('qualification')) or opening_issue(reader, r, book),
                limitations=limitations(book.get('qualification') or {}))
            needs_nav = all(nav_refs) and not (evidence.get('diagnostics_2020') or {}).get('full_window')
            pending.append((kwargs, nav_refs if needs_nav else []))
        except Exception as exc:
            errors.append({'task': r['record_key'], 'item': r.get('item_id') or r.get('trial_id'),
                           'comparison_id': r['comparison_id'], 'error': str(exc)})
    return _complete_registered_comparisons(reader, pending, errors)


def _complete_registered_comparisons(reader, pending, errors):
    readback = reader.readback
    tables = (prefetch_refs(readback.table, (ref for _, refs in pending for ref in refs))
              if readback else {})
    groups = defaultdict(list)
    ready = []
    for kwargs, refs in pending:
        try:
            pair = kwargs['pair']
            for role, ref in zip(('candidate', 'control'), refs):
                ledger = (tables[ref['sha256']].result().to_pandas(use_threads=False) if readback
                          else pd.read_parquet(reader.resolve_ref(ref)))
                if {'trade_date', 'daily_return'} <= set(ledger):
                    ledger = ledger.set_index(pd.to_datetime(ledger.trade_date))
                    pair[role] = {**pair[role], 'daily_returns': ledger.daily_return}
                    if 'gross_risk_exposure' in ledger:
                        pair[role]['average_gross_risk_exposure'] = ledger.gross_risk_exposure.mean(skipna=False)
            diag = kwargs['evidence'].get('diagnostics_2020') or {}
            prior = diag.get('flags', {}).get('C3')
            if (refs and all('daily_returns' in v for v in pair.values())
                    and not (isinstance(prior, dict) and prior.get('bootstrap_se') is not None)):
                groups[refs[1]['sha256']].append((len(ready), pair, kwargs))
            ready.append(kwargs)
        except Exception as exc:
            errors.append({**{k: kwargs[k] for k in ('task', 'item', 'comparison_id')}, 'error': str(exc)})
    for group in groups.values():
        try:
            values = {i: p['candidate']['daily_returns'] for i, p, _ in group}
            stresses = {i: kw['evidence'].get('stress_checks') for i, _, kw in group}
            results = c3_margin_and_stress_batch(values, group[0][1]['control']['daily_returns'], stress_checks_map=stresses)
            for i, _, kwargs in group:
                kwargs['batched_c3'] = results[i]
        except ValueError:
            # Let comparison identify a bad calendar or stress cell at its original row.
            pass
    rows = []
    for kwargs in ready:
        try:
            rows.append(comparison(**kwargs))
        except Exception as exc:
            errors.append({**{k: kwargs[k] for k in ('task', 'item', 'comparison_id')}, 'error': str(exc)})
    return rows


def diagnostic_deliveries(store):
    # Supplemental service versions may be standalone task deliveries with no
    # entry in comparisons (notably the two observable-opening revisions).
    with store.connection() as con, con.cursor() as c:
        c.execute(f"""SELECT h.record_key,j.item,j.ref FROM {store.prefix}head h
            JOIN {store.prefix}record r USING(kind,record_key,revision)
            JOIN JSON_TABLE(r.body,'$.deliveries[*]' COLUMNS(item VARCHAR(191) PATH '$.item_id',
                status VARCHAR(20) PATH '$.status', ref JSON PATH '$.result_ref')) j
            WHERE h.kind='research_session' AND JSON_UNQUOTE(JSON_EXTRACT(r.body,'$.scope'))='historical_diagnostic'
            AND j.status='completed' ORDER BY h.record_key,j.item""")
        return [(k, item, json.loads(ref)) for k, item, ref in c.fetchall()]


class SignedBooks:
    def __init__(self, reader):
        self.reader = reader
        root = Path(os.environ['LOCALAPPDATA']) / 'QuantResearch/BacktestEngineering'
        self.instances = {}
        for pointer in sorted(root.glob('active-release*.txt')):
            release = Path(pointer.read_text(encoding='utf-8-sig').strip())
            settings = json.loads((release / 'installation.json').read_bytes())
            prefix = settings['store_prefix']
            store = CentralStore(prefix=prefix, archive_root=settings['archive_root'])
            self.instances[prefix] = release, MySQLJobs(store, settings['environment'])

    def read(self, receipt, lane, item):
        for prefix, (release, jobs) in self.instances.items():
            job = jobs.get(receipt['run_id'])
            if job is None:
                continue
            trial = receipt.get('trial_id') or receipt['trial']
            if job['state'] != 'succeeded' or job['trial_id'] != trial:
                raise ValueError('Service run differs from central delivery')
            envelope = job['attestation']
            claim = envelope['manifest']
            settings, plan = approved_release(release, claim['build_sha256'], job['plan_sha256'], trial,
                                              job['definition_sha256'], claimed_key=claim['key_id'])
            execution = plan['execution']
            if (settings['store_prefix'] != prefix or plan['lane'] != lane or execution.get('cohort') != 'continuous'
                    or claim['artifact_ref'] != receipt['artifact']):
                raise ValueError('Signed result differs from the registered scope or artifact')
            basis_item = execution.get('item')
            if basis_item is None:
                basis_item = trial.rsplit(':', 1)[-1]
            if item != basis_item and not (item == basis_item + '-opening'
                    and execution.get('t43_opening_policy') == 'trend_observed_open_v1'):
                raise ValueError('Service plan belongs to a different strategy/version')
            manifest = verify_attestation(envelope, {settings['key_id']: settings['public_key_hex']},
                environment=settings['environment'], trial_id=trial, definition_sha256=job['definition_sha256'],
                task_id=plan['task_id'], lane=lane, plan_revision=plan['plan_revision'], expected_accounts=plan['accounts'],
                resolve_many=jobs.store.resolve_many, build_sha256=settings['build_sha256'],
                run_id=receipt['run_id'], plan_sha256=job['plan_sha256'])
            return plan, manifest
        raise ValueError('No installed service owns the registered run')

    def comparison(self, plan, m, active, item, task, ref):
        e, evaluation = plan['execution'], m['evaluation']
        if plan['runner'] == 'aer_reconstruction':
            template = self.reader._json(e['market_plan_ref'])
            campaign = self.reader._json(template['execution']['plan_ref'])
            window = self.reader._json(e['formation_ref'])['window']
            incumbent = incumbent_for(campaign, active)
        elif plan['runner'] == 'fire_reserve_reconstruction':
            # This runner's deployed account is the registered I9A3 replay.
            incumbent = 'bank_fire_i9a3_exdiv_reentry_margin_veto'
            window = evaluation['window']
        else:
            campaign = self.reader._json(e['plan_ref'])
            incumbent = incumbent_for(campaign, active)
            window = None
        if incumbent is None or active.get(incumbent) != m['lane']:
            return None
        roles = {a['role'] for a in m['accounts'] if a['scenario'] == 'normal'}
        base = 'deployed' if plan['runner'] == 'aer_reconstruction' else 'base:candidate'
        if not {'candidate', base} <= roles:
            raise ValueError('Signed ordinary candidate/incumbent accounts are absent')
        keys = [key for key in (base, base + ':normal', base + '/normal') if key in evaluation['comparisons']]
        if len(keys) != 1:
            raise ValueError('Ambiguous signed ordinary comparator')
        key = keys[0]
        span = window or evaluation['cohorts'][key]
        cash = span.get('initial_cash') or evaluation['initial_cash']
        pair = evaluation['comparisons'][key]
        qual = evaluation.get('qualification')
        evidence = {**(qual if isinstance(qual, dict) else {}),
                    **nomination_evidence(evaluation, candidate_role='candidate', control_role=base)}
        status = contamination_status(m, evaluation, evidence)
        if status:
            evidence.update(hard_lookahead_contaminated=True, hard_lookahead_status=status)
        if plan['runner'] == 'aer_reconstruction':
            # The original AER cost cell is 4x. Only its delayed cell matches rule A.
            checks = dict(evidence.get('stress_checks') or {})
            checks.setdefault('delay_1d', evaluation['comparisons'].get(base + '/delay'))
            evidence['stress_checks'] = checks
        elif plan['runner'] in ('t43_reconstruction', 'trend_recent_reconstruction', 'fire_reserve_reconstruction'):
            checks = dict(evidence.get('stress_checks') or {})
            for label, scenario in (('cost_2x', 'cost'), ('delay_1d', 'delay')):
                for separator in ('_', '/'):
                    cell = base + separator + scenario
                    if cell in evaluation['comparisons'] and evaluation.get('cohorts', {}).get(cell, span) == span:
                        checks.setdefault(label, evaluation['comparisons'][cell])
            evidence['stress_checks'] = checks
        return comparison(m['lane'], item, m['definition_sha256'], incumbent, span, cash, pair, 'service', ref,
                          evidence=evidence,
                          comparison_id=e.get('comparison_id', m['trial_id']), run_id=m['run_id'], artifact_ref=m['artifact_ref'],
                          environment=m['environment'], task=task, full_day_opening_source=signed_opening_issue(evaluation.get('qualification')),
                          limitations=limitations(evaluation.get('qualification') or {}))


def merge_versions(rows):
    # A longer comparable history supersedes a shorter one for that exact
    # definition. Check this BEFORE filtering, so an older win cannot reappear.
    groups = defaultdict(list)
    for row in rows:
        groups[(row['lane'], row['candidate_id'], row['incumbent'], row['initial_cash'],
                row.get('full_day_opening_source'))].append(row)
    latest = []
    for group in groups.values():
        end = max(r['end'] for r in group)
        distinct = {}
        for r in group:
            if r['end'] != end:
                continue
            books = tuple(r[k] for k in ('sessions', 'candidate_return', 'incumbent_return',
                                         'candidate_drawdown', 'incumbent_drawdown'))
            books += (json.dumps([r.get(k) for k in ('reasons','noise_margin','diagnostic_badges','stress_status',
                                                      'prior_results_visible','parent_strategy','declared_universe')],
                                 sort_keys=True),)
            if books in distinct:
                distinct[books].setdefault('also_verified', []).append({'task': r['task'],
                    'comparison_id': r['comparison_id'], 'result_sha256': r['result_sha256'], 'run_id': r['run_id']})
            else:
                distinct[books] = dict(r)
        if len({r['performance_match'] for r in distinct.values()}) != 1:
            raise ValueError(f"Conflicting same-version decisions at the same cutoff for {group[0]['item']}")
        latest.extend(distinct.values())
    return sorted(latest, key=lambda r: (r['lane'], r['item'], r['candidate_id'], r['comparison_id']))


def build():
    active = live_strategies()
    reader = ObservatoryData(cache_frozen_reads=True)
    snapshot = reader.build_snapshot()
    counts = Counter()
    errors = list(snapshot['source']['errors'])
    rows = registered_books(reader, snapshot, active, counts, errors)
    by_run = {r['run_id']: r for r in rows if r['run_id']}
    service = SignedBooks(reader)
    for task, item, ref in diagnostic_deliveries(reader.store):
        lane = task.split('/')[0]
        if lane not in active.values():
            continue
        try:
            doc = reader._json(ref)
            cells = doc.get('cohorts', {})
            cell = (cells.get('continuous') if isinstance(cells, dict)
                    else next((c for c in cells if c['cohort'] == 'continuous'), None))
            if not cell:
                counts['diagnostic_without_continuous_cell'] += 1
                continue
            receipt = next((v for v in (cell, cell.get('run'), cell.get('receipt'), cell.get('independent_service'))
                            if isinstance(v, dict) and v.get('run_id')), None)
            if not receipt:
                raise ValueError('Missing service receipt')
            if receipt['run_id'] in by_run:
                previous = by_run[receipt['run_id']]
                if previous['lane'] != lane or previous['item'] != item or previous['artifact_ref'] != receipt['artifact']:
                    raise ValueError('Existing receipt identifies another strategy or artifact')
                counts['same_service_run'] += 1
                continue
            plan, manifest = service.read(receipt, lane, item)
            row = service.comparison(plan, manifest, active, item, task, ref)
            if row is None:
                counts['different_incumbent'] += 1
                continue
            rows.append(row)
            by_run[row['run_id']] = row
        except Exception as exc:
            errors.append({'task': task, 'item': item, 'error': str(exc)})
    return {'as_of': datetime.now(timezone.utc).isoformat(), 'source_revision': snapshot['source_revision'],
            'active': active, 'verified_comparisons': len(rows), 'counts': dict(counts), 'errors': errors,
            **nomination_lists(rows, load_errata())}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, help='Write the complete UTF-8 JSON shortlist')
    args = parser.parse_args()
    report = build()
    if report['errors']:
        print(json.dumps(report['errors'], ensure_ascii=False, indent=2), file=sys.stderr)
        raise SystemExit(2)
    raw = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    if args.out:
        with NamedTemporaryFile('w', dir=args.out.parent, delete=False, encoding='utf-8') as temp:
            temp.write(raw)
        Path(temp.name).replace(args.out)
    else:
        print(raw, end='')
