"""Source148: full NAS market restoration and actual Base/power input preparation."""
from bisect import bisect_right
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import subprocess

import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes import aer_actual

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-power-market-preflight-v1'
PREP = ROOT/'artifacts/aer-power-market-preparation-v1'
TRIAL = 'AER-POWER-MARKET-PREFLIGHT-148'
DIRECTION = 'nbs-power-inputs-actual-market-preparation'
BEFORE = 'c77d3ee160d453255c3ed73317a65b327c5e18bce4776237413df90a88f85729'
PARENT = '4f6ddcded265dc6cb1ef6f16fdb0a89c5dbf374d'
SECONDS = 600
CAP = 320*1024**2
CODE = [Path(__file__), ROOT/'docs/adaptive-etf-power-market-preflight.md', ROOT/'src/quant_research/lanes/aer_actual.py']
TYPES = ['火电', '水电', '核电', '风电', '太阳能发电']
NEXT = ('Actual44carrier/1222day provider preparation and full565market restoration now complete with source147 power inputs. '
        'Before any A212 formula, perform fresh central searches and exact hydro/thermal substitution and weather/water aliases review. '
        'Keep history55 PMI/operating-leverage and A200/A211 counterexamples. Thermal is not pure coal burn and hydropower growth is not measured inflow. '
        'Retain425current-version gaps, no global novelty/first-vintage/deployment claim, all old budgets, failures, exposed samples and max2future confirmations of at least252unoccurred trading days.')


def ref(p): return {'path': str(p), 'sha256': file_hash(p)}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def source_hashes():
    return {p: file_hash(ROOT/p) for p in git('ls-files', 'src').splitlines()}


def start():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); state = before['state']; h = l.handoff(compact=True); old = deepcopy(l.mandate(state))
    assert before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 212
    assert git('rev-parse', 'HEAD') == PARENT and not OUT.exists() and not PREP.exists()
    assert state['used']['trials'] == old['budget']['trials'] == 147
    assert state['used']['attempts'] == old['budget']['attempts'] == 146
    assert old['plan_allocation'] == {'engineering': 126, 'research': 21}
    assert h['budget_remaining']['data_calls'] == 0 and h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes'] >= CAP
    assert not git('diff', '--', 'src', 'tools/aer_development_evaluation.py')
    sources = {label: state['trials'][name]['outcome']['evidence_refs'][0] for label, name in [
        ('market131', 'AER-ENERGY-OUTPUT-DAILY-131'), ('source147', 'AER-POWER-PRODUCTS-SOURCE-147')]}
    assert sources['market131']['sha256'] == '1e952bec51f35979e9d525262dbda4c8bf77d3c49fbebd428108345ee64ea0b3'
    assert sources['source147']['sha256'] == 'e44e45218f66dc938b93730b3d26daeedfd41d6ea7b03481d3c6149a6d87446a'
    manifests = {k: read_json(s.resolve(v['sha256']))['files'] for k, v in sources.items()}
    selection = {'market131': {n: r for n, r in manifests['market131'].items() if n.startswith('market127/') or n in
        ['market-validation.json', 'input-qualification.json', 'clock-inventory.json', 'daily-input.json']}, 'source147': manifests['source147']}
    assert len([n for n in selection['market131'] if n.startswith('market127/')]) == 565
    market = read_json(s.resolve(selection['market131']['market-validation.json']['sha256']))
    q = read_json(s.resolve(selection['source147']['input-qualification.json']['sha256']))
    assert q['monthly_values'] == 340 and q['all_conditional_inputs_complete'] and not q['market_preparation_in_this_run']
    assert q['source_ready_for_development'] and not q['immutable_first_vintage_certified'] and not q['deployment_allowed']
    assert market['source_preflight']['execution_inputs_ready'] and market['base_target_cells_equal'] == 53768
    previous = read_json(ROOT/'reports/aer-power-products-review.json')
    assert previous['source_ref'] == sources['source147']; s.resolve(previous['review_ref']['sha256'])
    memory = state['trials']['AER-POWER-PRODUCTS-SOURCE-147']['memory_application']
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation']['engineering'] += 1; mandate['requirements_ref'] = ref(CODE[1])
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    write_json(PREP/'mandate.json', mandate)
    pf = {'sources': sources, 'source147_audit_ref': previous['review_ref'], 'selection': selection,
          'source147_qualification': q, 'market': market, 'original_base_provider': old['benchmarks']['deployed'],
          'git_parent': PARENT, 'code_refs': {p.name: ref(p) for p in CODE}, 'tracked_source_hashes': source_hashes(),
          'evaluator_ref': ref(ROOT/'tools/aer_development_evaluation.py'),
          'previous_goal_turn': 'Progress:147 filled five actual June monthly values and all1222conditional power inputs; now real market restore before economic design.'}
    write_json(PREP/'preflight.json', pf)
    for p in CODE: shutil.copyfile(p, PREP/p.name)
    prep = s.freeze_tree(PREP)
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'resources': {'seconds': float(SECONDS), 'data_calls': 0, 'storage_bytes': CAP},
        'expected': 'Full565market NAS restore plus real provider prepare; all53768Base targets and source147 actual1222daily inputs reconcile before any new formula.',
        'falsifier': 'Any missing market member, target/quote/mask/permission mismatch, source hash error, or power date/value/clock/prefix mismatch prevents readiness.',
        'diagnostic_question': 'Do the actual Base provider and newly qualified power fields jointly cover every original carrier/date without weakening Base?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [*sources.values(), previous['review_ref'], prep, mandate['requirements_ref']],
        'source_contract': {'shared_market_members': 565, 'carriers': 44, 'actual_dates': 1222, 'network_calls': 0,
            'copy_complete_source147': True, 'candidate_designed': False, 'new_accounts': 0,
            'config_change': 'Only existing market127 absolute root relocated; all other values and hashes unchanged.',
            'power_checks': 'Actual provider dates versus68monthly rows, latest own-publication <=23:59Shanghai,12reportprefix, prior-calendar-year and allfive fields; preserve425conservative gaps.',
            'code_refs': pf['code_refs']}}
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
              'reason': 'Source147 completes actual power fields but requires fullmarket prepare. Addone engineering plan/attempt, zero requests; other ceilings, prior work and scientific gates unchanged.'})
    changed = l.status()['state']
    for k in ['used', 'trials', 'directions', 'exposures', 'rounds', 'confirmations']: assert changed[k] == state[k]
    assert changed['versions'][:-1] == state['versions']
    l.direction({'direction_id': DIRECTION, 'mechanism': '发电分项与真实Base全部行情依赖的联合输入核验',
        'difference': 'Source-only actual preparation after147; no independent economic hypothesis claimed.',
        'scope': {'assets': old['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': plan['falsifier'], 'priority_reason': plan['expected'],
        'memory_query': '水电', 'memory_application': memory, 'history_refs': plan['data_refs']})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'], 'next_action': 'Restore complete565market and source147, then actual provider and date/value/clock reconciliation.'})
    l.plan(plan); token = l.claim(TRIAL, owner='primary-agent-power-market', lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'plan.json', plan)
    write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    shutil.copytree(PREP, OUT/'provenance')
    print(json.dumps({'trial': TRIAL, 'source_files': {k: len(v) for k, v in selection.items()}, 'network_calls': 0}), flush=True)


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    pf = read_json(PREP/'preflight.json'); plan = read_json(OUT/'plan.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and not (OUT/'inputs').exists()
    assert source_hashes() == pf['tracked_source_hashes']
    for p in CODE: assert file_hash(p) == pf['code_refs'][p.name]['sha256']
    proofs = []
    for label, selected in pf['selection'].items():
        for name, obj in selected.items():
            raw = s.resolve(obj['sha256']).read_bytes(); assert len(raw) == obj['byte_size']
            path = OUT/'inputs'/label/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
            assert file_hash(path) == obj['sha256']
            proofs.append({'source': label, 'member': name, 'ref': obj, 'destination': path.relative_to(OUT).as_posix()})
    write_json(OUT/'input-proofs.json', {'references': proofs, 'all_NAS_hashes_equal': True})
    oldroot = str(ROOT/'artifacts/aer-energy-output-daily-v1/market127'); newroot = str(OUT/'inputs/market131/market127')
    replacements = []
    def relocate(value, key=''):
        if isinstance(value, dict): return {k: relocate(v, key+'.'+k) for k, v in value.items()}
        if isinstance(value, list): return [relocate(v, key+f'[{i}]') for i, v in enumerate(value)]
        if isinstance(value, str) and value.startswith(oldroot):
            new = newroot+value[len(oldroot):]; replacements.append({'key': key, 'old': value, 'new': new}); return new
        return value
    config = relocate(pf['market']['actual_relocated_config']); assert config['snapshot_root'].startswith(newroot)
    mandate = l.mandate(l.status()['state'])
    prepared = aer_actual.prepare({'config': config, 'workspace': str(ROOT), 'execution': mandate['execution'],
                                   'constraints': mandate['constraints'], 'window': plan['window']})
    dates = prepared['sessions']; targets = prepared['targets']; codes = list(targets.columns)
    assert len(dates) == 1222 and len(codes) == 44 and prepared['source_preflight']['execution_inputs_ready']
    assert prepared['adapter'].snapshot.identity == pf['market']['snapshot_identity']
    target_sha = 'ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225'
    names = [n for n, r in pf['selection']['market131'].items() if r['sha256'] == target_sha]; assert len(names) == 1
    expected = pd.read_parquet(OUT/'inputs/market131'/names[0]).set_index('formation_date')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1), expected.sort_index(axis=1), check_names=False, check_exact=True)
    assert int(targets.size) == 53768
    marketroot = Path(newroot)
    library = pd.read_parquet(marketroot/'return-library44.parquet').set_index('trade_date')
    observed = pd.read_parquet(marketroot/'observed-components44.parquet').set_index('trade_date')
    library.index = pd.to_datetime(library.index); observed.index = pd.to_datetime(observed.index)
    assert library.index.equals(dates) and observed.index.equals(dates) and set(library) == set(observed) == set(codes)
    assert np.isfinite(library.iloc[1:].to_numpy()).all()
    quotes = []
    for field, frame in prepared['adapter'].quotes.items():
        assert frame.index.equals(dates) and set(frame) == set(codes) and np.isfinite(frame.to_numpy()).all()
        assert (frame.to_numpy() >= 0).all() if field == 'volume' else (frame.to_numpy() > 0).all()
        quotes.append({'field': field, 'shape': list(frame.shape), 'finite_cells': int(frame.size), 'zero_cells': int((frame == 0).to_numpy().sum())})
    reconstructed = prepared['adapter'].quotes['volume'].reindex(columns=codes).gt(0) & library.reindex(columns=codes).notna()
    pd.testing.assert_frame_equal(reconstructed, observed.reindex(columns=codes), check_names=False, check_exact=True)
    permissions = config['permission_receipts']; assert len(permissions) == 9 and all(r['status'] == 'verified' and r['points'] <= 8000 for r in permissions)
    targets.rename_axis('formation_date').reset_index().to_parquet(OUT/'prepared-base-targets.parquet', index=False)
    write_json(OUT/'market-validation.json', {'actual_relocated_config': config, 'source_preflight': prepared['source_preflight'],
        'snapshot_identity': prepared['adapter'].snapshot.identity, 'original_base_provider': pf['original_base_provider'],
        'shared_market_files_verified_and_copied': 565, 'carriers': 44, 'formation_dates': 1222,
        'base_target_cells_equal': 53768, 'component_mask_cells_equal': 53768, 'all_nonzero_base_targets_preserved': True,
        'raw_quote_checks': quotes, 'permission_receipts': permissions, 'new_accounts': 0})
    write_json(OUT/'market-relocation.json', {'source_root': oldroot, 'destination_root': newroot, 'replacements': replacements,
        'rule': plan['source_contract']['config_change'], 'snapshot_identity_unchanged': True})
    source = OUT/'inputs/source147'; daily = pd.read_parquet(source/'daily-power-input.parquet')
    monthly = read_json(source/'monthly-power-input.json')['records']; assert len(monthly) == 68
    prefixes = read_json(source/'daily-power-prefixes.json')['records']
    actual_dates = dates.strftime('%Y-%m-%d').tolist()
    assert daily.formation_date.tolist() == actual_dates == [r['formation_date'] for r in prefixes]
    assert daily.conditional_complete.all() and int((~daily.conservative_latest_complete).sum()) == 425
    periods = [r['period'] for r in monthly]; lookup = {r['period']: r for r in monthly}; assert len(lookup) == 68
    clocks = [pd.Timestamp(r['available_at']) for r in monthly]; assert clocks == sorted(clocks)
    core = read_json(OUT/'inputs/market131/daily-input.json')['records']
    assert [r['formation_date'] for r in core] == actual_dates
    checks = []
    for i, day in enumerate(actual_dates):
        row = daily.iloc[i]; cutoff = pd.Timestamp(day+'T23:59:00+08:00')
        assert pd.Timestamp(row.formation_cutoff) == cutoff
        index = bisect_right(clocks, cutoff)-1; assert index >= 11
        latest = monthly[index]; prior_period = str(int(latest['period'][:4])-1)+latest['period'][4:]; prior = lookup[prior_period]
        assert row.latest_period == latest['period'] == core[i]['conditional_latest_period']
        assert pd.Timestamp(row.available_at) == clocks[index] <= cutoff and row.source_sha256 == latest['source_ref']['sha256']
        assert row.prior_year_period == prior_period and prefixes[i]['periods'] == periods[index-11:index+1]
        assert prefixes[i]['periods'] == [r['period'] for r in core[i]['twelve_report_prefix']]
        for field in TYPES:
            assert row[field] == float(latest['growth_percent'][field])
            assert row[field+'_prior_year'] == float(prior['growth_percent'][field])
        checks.append({'formation_date': day, 'latest_period': latest['period'], 'prior_year_period': prior_period,
                       'prefix_periods': prefixes[i]['periods'], 'latest_and_prior_values_equal': 10})
    write_json(OUT/'actual-power-input-review.json', {'records': checks, 'actual_provider_dates': 1222,
        'monthly_values': 340, 'latest_value_checks': 6110, 'prior_value_checks': 6110, 'prefix_keys_equal': 14664,
        'conservative_latest_missing_days': 425, 'no_stale_fill': True, 'source147_bytes_unchanged': True})
    qualification = {'source_ready_for_development': True, 'actual_provider_prepare_completed': True,
        'market_members_copied': 565, 'carriers': 44, 'actual_formation_dates': 1222, 'base_target_cells_equal': 53768,
        'monthly_power_values': 340, 'conservative_latest_missing_days': 425, 'immutable_first_vintage_certified': False,
        'deployment_allowed': False, 'candidate_designed': False, 'new_accounts': 0,
        'input_refs': {n: ref(source/n) for n in ['daily-power-input.parquet', 'daily-power-prefixes.json', 'monthly-power-input.json']},
        'limits': 'Conditional retained own-publication data only; no pure coal burn, measured water inflow or causal weather. Full history exposed; first vintage, opening depth and production identity uncertified.'}
    write_json(OUT/'input-qualification.json', qualification)
    write_json(OUT/'review.json', {'status': 'inconclusive', 'execution_completed': True, **qualification,
        'observed': 'Full565market members and complete source147 restored from NAS. Actual provider reproduced53768Base targets and53768observed cells; nine permissions <=8000. All1222power dates/latest/prior/prefix keys and12220latest/prior values agree.',
        'explanation': 'The source147 fields now join the actual full Base execution inputs. This closes the preparation requirement before economic design; it does not test a strategy.',
        'memory_application': plan['memory_application'],
        'failure_boundary': qualification['limits']+' Preserve source130/146 old scope failures and147 inspection corrections. No new candidate targets, accounts or returns.',
        'reopen_condition': 'Reopen only for a specific consumed-field/clock/market integrity error or new source identity; do not repeat completed restoration as research.',
        'next_action': NEXT, 'candidate_returns': None, 'candidate_full_return': None})
    print(json.dumps({'actual_market_members': 565, 'base_target_cells_equal': 53768, 'actual_power_dates': 1222, 'conditional_ready': True}), flush=True)


def finish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    r = read_json(OUT/'review.json'); e = read_json(OUT/'execution.json'); pf = read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and r['source_ready_for_development'] and not r['candidate_designed']
    assert source_hashes() == pf['tracked_source_hashes']
    for p in CODE: assert file_hash(p) == pf['code_refs'][p.name]['sha256']
    assert file_hash(ROOT/'tools/aer_development_evaluation.py') == pf['evaluator_ref']['sha256']
    l.heartbeat(e['token'], lease_seconds=1800); bundle = s.freeze_tree(OUT)
    usage = {'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),
             'data_calls': 0, 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.finish(e['token'], outcome={'finding': r, 'evidence_refs': [bundle]}, usage=usage,
             reflection={k: r[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    l.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': r['explanation'],
        'failure_boundary': r['failure_boundary'], 'reopen_condition': r['reopen_condition'], 'next_action': NEXT})
    report = {'result': r, 'evidence_ref': bundle, 'preparation_ref': ref(PREP/'artifact_bundle.json'), 'usage': usage, 'handoff': l.handoff(compact=True)}
    p = ROOT/'reports/aer-power-market-preflight.json'; write_json(p, report); obj = s.stage_object(p); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': report['handoff']['ledger_sha256']}), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['start', 'run', 'finish'])
    {'start': start, 'run': run, 'finish': finish}[p.parse_args().action]()
