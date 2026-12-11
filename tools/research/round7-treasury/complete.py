"""Finish the explicitly selected Round7 theoretical Treasury reference."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.treasury_reference import TheoreticalTreasuryReference, STRATEGY_ID, LIQUIDITY_MODE
from quant_research.runner import account_identity, computation_identity, execute_account, frame_identity

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'artifacts/round7-treasury'
REPORT = ROOT/'reports/round7-treasury'
R6 = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
R7 = Path('D:/bt_shared_data/quant_research/round7-fire-archive-readback/final-artifacts-5d04c688ab9fd6b7')
SNAPSHOT = R6/'reference-snapshot-v2'
RUN = 'research-45483c7bfbbf429a84db1d2fe63ee8b1'
OLD_ID = '511010_initial_buy_hold'
BASE = 'bank_fire_i9a3_exdiv_reentry_margin_veto'
CONTEXT = None


def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)


def begin():
    store = CentralStore(); l = ledger()
    body, _, _ = session.load_session(l)
    assert body['status'] == 'active' and body['run_id'] == RUN
    old = OUT/'entry'
    for name in ('AGENTS.md', 'docs/research-efficiency-round7-requirements.md', 'docs/README.md'):
        p = old/name; p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists(): assert file_hash(p) == file_hash(ROOT/name)
        else: shutil.copyfile(ROOT/name, p)
    archive = store.freeze_tree(old)
    auth = REPORT/'authorization.md'
    store.register_objects([store.stage_object(auth)])
    session.prepare_session(l, resume=True, run_id=RUN)
    span = session.stage_session(l, phase='round7_treasury_completion')
    # Search results are intentionally bounded. This is an authorized change to
    # a known reference, not a claim of a novel trading strategy.
    originals = [R6/'treasury-matrix/plan.json', R6/'treasury-matrix/results.json',
                 R7/'reference-matrix/plan.json', R7/'reference-matrix/result.json',
                 ROOT/'reports/round7-fire/candidates/511010_initial_buy_hold/references.md']
    for p in originals:
        assert file_hash(store.resolve(file_hash(p))) == file_hash(p)
    write_json(REPORT/'receipts/entry.json', {'run_id': RUN, 'started_at': body['started_at'],
        'timing_path': body['timing_path'], 'span': span, 'old_document_archive': archive,
        'authorization_ref': session.reference(auth), 'history_refs': [session.reference(p) for p in originals],
        'classification': 'authorized_reference_policy_variant',
        'history_search': 'storage search lane=bank_fire_cashflow query=round7-fire and 511010; bounded/truncated, not proof of novelty',
        'production_scheduler_sha256': file_hash('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')})
    print('Original task resumed; old documents and original Treasury evidence preserved.', flush=True)


def adapter(cohort, definition_sha):
    return TheoreticalTreasuryReference(CONTEXT, start=cohort['actual_start'], end=cohort['actual_end'],
                                        definition_sha256=definition_sha)


def initialize():
    global CONTEXT
    CONTEXT = Context(SNAPSHOT)


def freeze():
    initialize(); store = RunStore(OUT)
    old_plan = read_json(R7/'reference-matrix/plan.json')
    cohorts = read_json(R6/'base-matrix/plan.json')['cohorts']
    by_cohort = {}
    for c in cohorts:
        a = adapter(c, '0'*64); targets, _ = a.base_targets()
        p = OUT/'definition/targets'/(c['cohort_id']+'.parquet')
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists(): targets.to_parquet(p, index=False)
        assert frame_identity(pd.read_parquet(p)) == frame_identity(targets)
        by_cohort[c['cohort_id']] = {'targets_ref': session.reference(p), 'targets_identity': frame_identity(targets)}
    definition = {'strategy_id': STRATEGY_ID, 'targets_by_cohort': by_cohort,
        'liquidity_mode': LIQUIDITY_MODE, 'executable': False,
        'policy': 'theoretical_initial_buy_hold_dividends_cash_v1',
        'authorization_ref': session.reference(REPORT/'authorization.md'),
        'code_ref': session.reference(ROOT/'src/quant_research/lanes/treasury_reference.py'),
        'ordinary': 'Maximum affordable100share lots at first session open;fees deducted;cash dividends not reinvested.',
        'withdrawal': 'Original8%reserve,4%annual spending with2%growth;ETF forced sales without ADV cap.',
        'delay': 'Original T+1/T+2 information lag, not shifted buy date for the predetermined static reference.',
        'capacity': 'No ADV capacity cap for this reference only;all actual strategies retain1%ADV20.'}
    store.freeze('definition/definition.json', definition)
    dref = session.reference(OUT/'definition/definition.json')
    old_success = {r['account']['account_id'] for r in read_json(R6/'treasury-matrix/results.json') if r['status'] == 'completed'}
    cells = [c for c in old_plan['cells'] if c['strategy_id'] != OLD_ID]
    assert len(cells) == 1716
    new_cells = []
    for c in cohorts:
        a = adapter(c, dref['sha256']); t, d = a.base_targets(); a.preflight(t, d)
        for name, settings in old_plan['scenarios'].items():
            identity = account_identity(a, t, d, **settings, computation_files=computation_identity(a))
            aid = canonical_hash(identity)
            assert aid not in old_success
            new_cells.append({'cell_id': STRATEGY_ID+'/'+c['cohort_id']+'/'+name,
                'strategy_id': STRATEGY_ID, 'cohort_id': c['cohort_id'], 'scenario': name, 'account_id': aid})
    strategies = [s for s in old_plan['strategies'] if s['strategy_id'] != OLD_ID]
    strategies.append({'strategy_id': STRATEGY_ID, 'role': 'treasury_reference', 'definition_ref': dref})
    plan = {**old_plan, 'strategies': strategies, 'cells': cells+new_cells,
        'input_refs': [*old_plan['input_refs'], session.reference(R7/'reference-matrix/plan.json'),
                       session.reference(REPORT/'authorization.md')],
        'scope': 'User-selected theoreticalTreasury replaces only reference role;1716 original identities preserved;156 new Treasury identities.',
        'registered_at_utc': datetime.now(timezone.utc).isoformat()}
    store.freeze('reference-matrix/plan.json', plan)
    store.freeze('plan.json', {'strategy_id': STRATEGY_ID, 'definition_ref': dref, 'cohorts': cohorts,
        'scenarios': old_plan['scenarios'], 'cells': new_cells, 'initial_cash': 1_000_000,
        'snapshot': str(SNAPSHOT), 'computation_files': computation_identity(a),
        'old_success_ids': sorted(old_success), 'planned': 156, 'reused_reference_accounts': 1716,
        'source_qualification': 'exposed historical descriptive theoretical opportunity-cost reference;no executable promotion'})
    central = CentralStore(); bundle = central.freeze_tree(OUT/'definition')
    for p in (OUT/'plan.json', OUT/'reference-matrix/plan.json'):
        central.register_objects([central.stage_object(p)])
    l = ledger(); state = l.status()['state']; mandate = dict(l.mandate(state))
    mandate['reference_matrix_ref'] = session.reference(OUT/'reference-matrix/plan.json')
    mandate['treasury_reference_policy'] = {'strategy_id': STRATEGY_ID, 'definition_ref': dref,
        'liquidity_mode': LIQUIDITY_MODE, 'executable': False,
        'authorization_ref': session.reference(REPORT/'authorization.md')}
    revision = l.revise({'mandate': mandate,
        'reason': '用户已选择理论期初全买；仅更换国债参考身份并补全部156格，保留1716真实容量旧账户和所有历史失败。',
        'authorization_ref': session.reference(REPORT/'authorization.md')})
    session.prepare_session(l, resume=True, run_id=RUN)
    write_json(REPORT/'receipts/freeze.json', {'planned': 156, 'reused': 1716, 'old_treasury_success_not_credited': 96,
        'definition_bundle': bundle, 'plan_ref': session.reference(OUT/'plan.json'),
        'reference_plan_ref': mandate['reference_matrix_ref'], 'mandate_sha256': revision['sha256']})
    print('Frozen new156 + reused1716, mandate continued.', flush=True)


def run_one(job):
    cohort, name, settings, plan = job
    cid = cohort['cohort_id']; path = OUT/'cells'/cid/(name+'.json')
    cache = RunStore(OUT)
    if path.exists():
        row = read_json(path)
        if row['status'] == 'completed':
            manifest = read_json(OUT/'accounts'/row['account_id']/'manifest.json')
            cache.verify_account_files(row['account_id'], manifest['identity'])
        return row
    started = time.monotonic(); a = adapter(cohort, plan['definition_ref']['sha256'])
    targets, details = a.base_targets(); a.preflight(targets, details)
    assert computation_identity(a) == plan['computation_files'], 'implementation changed after freeze'
    identity = account_identity(a, targets, details, **settings, computation_files=plan['computation_files'])
    aid = canonical_hash(identity)
    assert aid == next(c['account_id'] for c in plan['cells'] if c['cohort_id'] == cid and c['scenario'] == name)
    values, account = execute_account(a, cache, cache, aid, identity, targets, details, **settings)
    daily = values['daily_equity']
    row = {'strategy_id': STRATEGY_ID, 'cohort_id': cid, 'scenario': name, 'status': 'completed',
        'account_id': aid, 'manifest_ref': session.reference(OUT/'accounts'/aid/'manifest.json'),
        'metrics': metrics(daily.daily_return), 'cost_cny': float(daily.cost_cny.sum()),
        'terminal_nav_cny': float(daily.nav_cny.iloc[-1]), 'total_wealth_cny': float(daily.total_wealth_cny.iloc[-1]),
        'withdrawn_cny': float(daily.withdrawal_cny.sum()), 'unmet_withdrawal_cny': float(daily.unmet_withdrawal_cny.sum()),
        'reserve_breaches': int(daily.reserve_breach.sum()), 'forced_sales': int(daily.forced_sale_count.sum()),
        'reused': account['reused'], 'seconds': time.monotonic()-started}
    write_json(path, row)
    return row


def representative():
    initialize(); plan = read_json(OUT/'plan.json')
    # A formerly capacity-blocked real cohort proves the exact change before
    # full batch execution. The independently audited account is retained.
    failed = next(r for r in read_json(R6/'treasury-matrix/results.json') if r['status'] != 'completed' and r['scenario'] == 'normal')
    cohort = next(c for c in plan['cohorts'] if c['cohort_id'] == failed['cohort']['cohort_id'])
    with session.session_scope(ledger()):
        row = run_one((cohort, 'normal', plan['scenarios']['normal'], plan))
        aid = row['account_id']; tables, manifest = RunStore(OUT).load_account(aid, required=True)
        a = adapter(cohort, plan['definition_ref']['sha256']); targets, details = a.base_targets()
        fresh, audit = a.replay(targets, details, account_id=aid, **plan['scenarios']['normal'])
        for name, frame in fresh.items(): pd.testing.assert_frame_equal(frame, tables[name], check_exact=True)
        d = tables['daily_equity']; order = tables['orders'].iloc[0]
        assert order.fill_quantity * order.execution_price > order.adv20_cny*.01
        assert (tables['orders'].fill_quantity > 0).sum() == 1
        assert len(d) == len(a.evaluation_sessions) and d.cash_cny.min() >= 0
        proof = OUT/'representative'; proof.mkdir(exist_ok=True)
        report = proof/'report.md'
        report.write_text('理论期初买持实机代表验收：旧容量失败cohort已完成。独立重复原生回放所有表逐字值相同；首日实际全额整手订单超过原1%ADV，只有一笔买入，现金非负。新口径仅为理论参考，无替代资格。\n', encoding='utf-8')
        write_json(proof/'comparison.json', {'status': 'passed', 'cohort': cohort, 'account_id': aid,
            'old_failure': failed, 'tables_identical': sorted(tables), 'metrics': metrics(d.daily_return)})
        for p in (OUT/'accounts'/aid).iterdir():
            if p.is_file():
                dest = proof/'accounts'/aid/p.name; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(p, dest)
        central = CentralStore(); bundle = central.freeze_tree(proof)
        dest = Path('D:/bt_shared_data/quant_research/round7-treasury-readback')/('representative-'+bundle['sha256'][:16])
        if not dest.exists(): central.restore_tree(bundle['sha256'], dest)
        RunStore(dest).load_account(aid, required=True)
        write_json(OUT/'representative-archive.json', {'bundle': bundle, 'readback': str(dest)})
        evidence = {'prepare': OUT/'plan.json', 'replay': OUT/'accounts'/aid/'manifest.json',
            'audit': OUT/'accounts'/aid/'manifest.json', 'comparison': proof/'comparison.json',
            'report': report, 'archive': OUT/'representative-archive.json', 'readback': dest/'report.md'}
        receipt = {'flow_identity': session.flow_identity(), 'adapter_engine': type(a).__name__, 'initial_cash': a.initial_cash,
            'steps': {k: {'status': 'passed', 'evidence_refs': [session.reference(p)]} for k, p in evidence.items()},
            'account_refs': [{'root': str(OUT), 'account_id': aid, 'identity': manifest['identity'],
                              'manifest_sha256': file_hash(OUT/'accounts'/aid/'manifest.json')}]}
        write_json(OUT/'representative.json', receipt)
        session.record_validation(ledger(), session.reference(OUT/'representative.json'))
    print('Representative seven-step replay/audit/comparison/report/archive/readback passed.', flush=True)


def run():
    plan = read_json(OUT/'plan.json')
    session.validate_representative(session.reference(OUT/'representative.json'), ROOT)
    jobs = [(c, name, settings, plan) for c in plan['cohorts'] for name, settings in plan['scenarios'].items()]
    rows = []; started = time.monotonic()
    with session.session_scope(ledger()):
        with ProcessPoolExecutor(max_workers=2, initializer=initialize) as pool:
            for f in as_completed([pool.submit(run_one, job) for job in jobs]):
                rows.append(f.result())
                if len(rows) % 12 == 0:
                    print(json.dumps({'completed': len(rows), 'planned': 156, 'seconds': time.monotonic()-started}), flush=True)
    write_json(OUT/'results.json', sorted(rows, key=lambda r: (r['cohort_id'], r['scenario'])))
    print('All156 theoretical Treasury accounts complete.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('phase', choices=['begin', 'freeze', 'representative', 'run'])
    globals()[parser.parse_args().phase]()
