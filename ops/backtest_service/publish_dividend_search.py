"""Freeze a dividend study in the research catalog or register its signed historical observations."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from zipfile import ZipFile
from tempfile import TemporaryDirectory

from quant_research.adapters.central import CentralStore
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research.continuity.session import load_session, record_deliveries
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.core.visibility import prior_results_visible
from quant_research.lanes.dividend_income import LANE
from quant_research_backtest_service.admission import publish_once
from quant_research_backtest_service.dividend_search import SCHEMA
from quant_research_backtest_service.jobs import ACTIVE
from quant_research_backtest_service.worker import runtime_build_sha256
from quant_research_backtest_service.protocol import digest, member_name, parse_json, require, token
from quant_research_signal_runtime.dividend_search_review import (
    active_reference_books, attribution_sources, frozen_active_comparison, frozen_research_criteria, markdown, review,
    registered_study_plan, signed_evidence,
)
from quant_research_signal_runtime.dividend_service_results import current_signed


WORKSPACE = Path(__file__).resolve().parents[2]
CRITERIA = 'criteria-at-freeze.md'
RESULT_FILES = ('submission.json', 'envelope.json', 'verification.json', 'review.json', 'review.md')
TITLES = ('假设与历史差异', '盈亏与派现来源', '风险与年度表现', '交易成本与仓位', '机制对照与研究资格', '结论及下一项检验')


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def ref(path, raw):
    return {'path': str(path), 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def read_ref(store, record):
    raw = store.resolve(record['sha256']).read_bytes()
    require(ref(record['path'], raw) == record, 'dividend_archive_reference_differs')
    return raw


def key(session, study, suffix):
    require(token(study) and member_name(study), 'invalid_dividend_study_id')
    return f'{session}/{study}/{suffix}'


def existing_freeze(store, path):
    try:
        return store.get('operational_review', path)[0]
    except EvidenceError as exc:
        if exc.reason != 'central record not registered: operational_review/' + path:
            raise
        return None


def persist(store, files):
    objects = []
    for path, raw in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file():
            if os.name == 'nt':
                # The Windows SMB share supports no-replace rename without requiring hard links.
                with TemporaryDirectory(dir=path.parent) as staging:
                    pending = Path(staging) / path.name
                    pending.write_bytes(raw)
                    try:
                        pending.rename(path)
                    except FileExistsError:
                        pass
            else:
                publish_once(path, raw)
        # stage_object hashes the source against the supplied identity before archiving its bytes.
        objects.append(store.stage_object(path, sha256(raw).hexdigest()))
    store.register_objects(objects)
    sizes = {obj['sha256']: obj['byte_size'] for obj in objects}
    store.resolve_many(sizes, expected_sizes=sizes)


def git_bytes(args, path):
    require(member_name(path), 'expected_repo_relative_git_path')
    return subprocess.check_output(['git', '-C', str(args.workspace), 'cat-file', 'blob', args.commit + ':' + path])


def installed_publications(lane, freeze_ts):
    root = Path(os.environ['LOCALAPPDATA']) / 'QuantResearch/BacktestEngineering'
    visible, prefixes = {}, set()
    for pointer in sorted(root.glob('active-release*.txt')):
        release = Path(pointer.read_text(encoding='utf-8-sig').strip())
        settings = json.loads((release / 'installation.json').read_bytes())
        prefix = settings['store_prefix']
        if prefix in prefixes:
            continue
        prefixes.add(prefix)
        jobs = CentralStore(prefix=prefix, archive_root=settings['archive_root'])
        for row in prior_results_visible(jobs, lane=lane, freeze_ts=freeze_ts):
            visible[row['run_id']] = row
    require(prefixes, 'no_installed_publication_stores')
    return sorted(visible.values(), key=lambda row: (row['published_at'], row['run_id']))


def freeze(args, store, session, revision):
    require(re.fullmatch('[0-9a-f]{40}', args.commit) and subprocess.check_output(
        ['git', '-C', str(args.workspace), 'cat-file', '-t', args.commit]).strip() == b'commit', 'expected_git_commit')
    raw = {name: git_bytes(args, args.round_path + '/' + name) for name in ('definition.json', 'freeze.md')}
    definition = parse_json(raw['definition.json'])
    study = definition['study_id']
    path = key(args.session, study, 'freeze')
    require(definition['schema'] == SCHEMA and definition['freeze_sha256'] == sha256(raw['freeze.md']).hexdigest(),
            'definition_freeze_differs')
    old = existing_freeze(store, path)
    refs = {name: ref(args.folder / name, data) for name, data in raw.items()}
    if args.criteria_from:
        earlier, _ = store.get('operational_review', key(args.session, args.criteria_from, 'freeze'))
        require(earlier['framework_session'] == args.session and earlier['study'] == args.criteria_from and
                earlier['status'] == 'frozen_before_accounts' and args.criteria_from != study, 'invalid_criteria_source')
        refs[CRITERIA] = earlier['inputs'][CRITERIA]
        raw[CRITERIA] = read_ref(store, refs[CRITERIA])
    else:
        raw[CRITERIA] = git_bytes(args, args.criteria_path)
        refs[CRITERIA] = ref(args.folder / CRITERIA, raw[CRITERIA])
    body = dict(schema='dividend_historical_search_freeze_v1', study=study, lane=LANE, framework_session=args.session,
                framework_session_revision=old['framework_session_revision'] if old else revision,
                freeze_git=args.commit, inputs=refs, prior_base=session['dividend_service_result'], status='frozen_before_accounts')
    comparison = frozen_active_comparison(raw['freeze.md'], definition)
    criteria = frozen_research_criteria(raw['freeze.md'], comparison)
    if comparison:
        body['active_reference'] = comparison
    if criteria:
        body['research_criteria'] = criteria
    if old:
        for field in ('freeze_ts', 'prior_results_visible'):
            if field in old:
                body[field] = old[field]
        require(old == body, 'conflicting_dividend_freeze')
    else:
        require(not any((args.folder / name).exists() for name in RESULT_FILES), 'late_dividend_freeze')
        body['freeze_ts'] = datetime.now(timezone.utc).isoformat()
        body['prior_results_visible'] = installed_publications(LANE, body['freeze_ts'])
    prior = read_ref(store, body['prior_base'])
    if comparison:
        if 'reference_key' in comparison:
            storage = parse_json(prior)['engineering_storage']
            archive = CentralStore(prefix=storage['prefix'], archive_root=storage['archive_root'])
            verified = active_reference_books(archive, comparison, central=store)
            if criteria:
                _, provenance = verified
                require(provenance['role'] == 'DSV03', 'dividend_review_wrong_research_reference')
        else:
            store.resolve(comparison['reference_sha256'])
    files = {args.folder / name: data for name, data in raw.items()}
    for file, data in files.items():
        require(not file.exists() or file.read_bytes() == data, 'existing_dividend_freeze_file_differs')
    if args.apply:
        persist(store, files)
        store.seed('operational_review', path, body)
        require(store.get('operational_review', path)[0] == body, 'freeze_registration_differs')
    return {'study': study, 'freeze_revision': canonical_hash(body), 'definition_sha256': refs['definition.json']['sha256']}


def candidate_deliveries(full, analyses, folder, refs, frozen_revision, original_store):
    require(analyses.keys() == full['candidates'].keys(), 'candidate_review_inventory_differs')
    files, entries = {}, []
    for role, gate in full['candidates'].items():
        a = analyses[role]
        require(set(a) == {'classification', *ANALYSIS_FIELDS} and a['classification'] in
                ('new', 'inherited', 'variant', 'reopening', 'duplicate', 'unknown') and
                all(isinstance(a[k], str) and a[k].strip() for k in ANALYSIS_FIELDS), 'candidate_analysis_missing')
        output = folder / 'economic-reviews' / role
        decision = ''
        if 'research_criteria' in full:
            state = {True: '通过', False: '未通过', None: '受限'}[gate['research_gate']['passed']]
            decision = ('研究判据：' + full['research_criteria'] + '；本轮研究判定：' + state +
                        '。原 13 项历史结论仅供参照。账户属于工程历史观察，不代表生产采用。\n\n')
        report = '# ' + role + ' 经济复盘\n\n' + decision + '\n\n'.join(
            '## ' + title + '\n\n' + a[k].strip() for k, title in zip(ANALYSIS_FIELDS, TITLES)) + '\n'
        files[output / 'review.md'] = report.encode()
        accounts = full['accounts'][role]
        cells = [cell for periods in accounts.values() for cell in periods.values()]
        unavailable = sum(cell['status'] == 'unavailable' for cell in cells)
        row = dict(schema='dividend_search_signed_historical_candidate_v1', environment='engineering',
                   research_scope='observed_history', study_id=full['study_id'], service_trial_id=full['trial_id'],
                   service_run_id=full['run_id'], candidate=role, mechanism_control=gate['mechanism_control'],
                   classification=a['classification'], result=gate, verified_candidate_accounts=len(cells)-unavailable,
                   unavailable_candidate_accounts=unavailable, ledger_evidence=full['artifact_ref'],
                   engineering_archive=str(original_store.archive_root), engineering_prefix=original_store.prefix,
                   verified_report=refs['review.json'], signed_envelope=refs['envelope.json'],
                   frozen_definition=refs['definition.json'], operator_release_sha256=full['release_sha256'],
                   freeze_record_revision=frozen_revision, ordinary_continuous=accounts['normal']['continuous'],
                   human_economic_review=ref(output / 'review.md', report.encode()))
        if 'active_reference' in full:
            row['active_reference'] = full['active_reference']
        if 'research_criteria' in full:
            row['research_criteria'] = full['research_criteria']
            row['research_gate'] = gate['research_gate']
        result_path = output / 'result.json'
        files[result_path] = encode(row)
        entries.append(dict(item_id=f"{full['study_id']}/{role}/signed-historical", classification=a['classification'],
                            status='blocked' if unavailable else 'completed', result_ref=ref(result_path, files[result_path])))
    return files, entries


def frozen_inputs(args, store, session):
    folder = args.folder
    definition_raw = (folder / 'definition.json').read_bytes()
    definition = parse_json(definition_raw)
    study = definition['study_id']
    frozen, frozen_revision = store.get('operational_review', key(args.session, study, 'freeze'))
    require(frozen['framework_session'] == args.session and frozen['lane'] == LANE and frozen['study'] == study and
            frozen['status'] == 'frozen_before_accounts' and frozen['prior_base'] == session['dividend_service_result'] and
            Path(frozen['inputs']['definition.json']['path']).parent == folder, 'unexpected_search_freeze')
    inputs = {name: read_ref(store, obj) for name, obj in frozen['inputs'].items()}
    require(inputs['definition.json'] == definition_raw and inputs['freeze.md'] == (folder/'freeze.md').read_bytes() and
            (not (folder/CRITERIA).exists() or (folder/CRITERIA).read_bytes() == inputs[CRITERIA]), 'frozen_spec_changed')
    comparison = frozen_active_comparison(inputs['freeze.md'], definition)
    require(comparison == frozen.get('active_reference'), 'frozen_active_reference_differs')
    require(frozen_research_criteria(inputs['freeze.md'], comparison) == frozen.get('research_criteria'),
            'frozen_research_criteria_differs')
    return frozen, frozen_revision, inputs


def review_identity():
    """Invalidate retained reviews on a change to the review implementation or its dependencies."""
    require(Path(review.__code__.co_filename).resolve().is_relative_to(WORKSPACE / 'src'),
            'mixed_dividend_review_runtime')
    from quant_research_observatory import benchmarks, benchmark_evidence
    client_sources = [Path(__file__), Path(benchmarks.__file__), Path(benchmark_evidence.__file__)]
    require(all(path.resolve().is_relative_to(WORKSPACE) for path in client_sources), 'mixed_dividend_review_runtime')
    return canonical_hash([runtime_build_sha256(), *[sha256(path.read_bytes()).hexdigest() for path in client_sources]])


def original_base(store, frozen):
    prior = parse_json(read_ref(store, frozen['prior_base']))
    root = Path(frozen['prior_base']['path']).parents[2]
    original = current_signed(root)
    require(original.release['run_id'] == prior['run_id'], 'signed_base_differs')
    return original, root


def checked_report(args, store, frozen, frozen_revision, original, root, inputs, *, retain=False, refresh=False):
    study = frozen['study']
    trial = study + ':batch'
    identity = frozen['inputs']['definition.json']['sha256']
    submitted, checked, envelope = (parse_json(inputs[name]) for name in ('submission.json', 'verification.json', 'envelope.json'))
    run = submitted['run_id']
    transport_digest = identity
    if submitted['definition_sha256'] != identity:
        with ZipFile(original.store.resolve(args.release_sha256)) as bundle:
            registered, _ = registered_study_plan(bundle, trial, identity)
        transport_digest = registered['definition_sha256']
    require(submitted['trial_id'] == trial and submitted['definition_sha256'] == transport_digest and
            checked['scope'] == 'engineering' and checked['run_id'] == run and checked['trial_id'] == trial,
            'submission_or_verification_differs')
    binding = dict(freeze_revision=frozen_revision, release_sha256=args.release_sha256,
                   signed_base=original.release, review_runtime=review_identity(),
                   evidence={name: sha256(inputs[name]).hexdigest() for name in RESULT_FILES[:3]})
    path = key(args.session, study, 'independent-review/' + canonical_hash(binding))
    cached = existing_freeze(store, path)
    if cached is not None and not refresh:
        require(cached['binding'] == binding, 'review_receipt_binding_differs')
        retained_json = read_ref(store, cached['reports']['review.json'])
        full = parse_json(retained_json)
        manifest, definition, freeze_text, market = signed_evidence(
            original.store, envelope, args.release_sha256, trial, identity, run)
        comparison = frozen_active_comparison(freeze_text, definition)
        provenance = active_reference_books(original.store, comparison, market, central=store)[1] if comparison else {}
        attribution = attribution_sources(root, original.release['sources']['packet'], provenance.get('market_lineage'))[2]
        require(all(full['active_reference'][k] == v for k, v in provenance.items()) and
                full['attribution_sources'] == attribution and full['artifact_ref'] == manifest['artifact_ref'],
                'review_receipt_source_differs')
        mode = 'reused'
    else:
        full = review(envelope, args.release_sha256, trial, identity, run, original, root)
        mode = 'recalculated'
    content = {'review.json': (json.dumps(full, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode(),
               'review.md': markdown(full).encode()}
    if mode == 'reused':
        content['review.json'] = retained_json
        require(read_ref(store, cached['reports']['review.md']) == content['review.md'], 'review_receipt_markdown_differs')
    # Check the exact bytes used for publication even if another process changes a working copy.
    for name in content:
        file = args.folder / name
        stored = inputs.get(name)
        if stored is None and file.exists():
            stored = file.read_bytes()
        if stored is not None:
            if name == 'review.json' and mode == 'recalculated':
                require(parse_json(stored) == full, 'independent_review_output_conflict')
                content[name] = stored
            else:
                require(stored == content[name], 'independent_review_output_conflict')
            require(file.read_bytes() == stored, 'independent_review_output_conflict')
    refs = {name: ref(args.folder / name, raw) for name, raw in content.items()}
    receipt = dict(schema='dividend_independent_review_v1', binding=binding, reports=refs)
    require(cached is None or cached == receipt, 'review_receipt_differs')
    n = sum(len(periods) for scenarios in full['accounts'].values() for periods in scenarios.values())
    require(full['artifact_ref'] == checked['artifact'] and full['build_sha256'] == checked['build_sha256'] and
            n == checked['verified_accounts'] and full['base_books_matched'] == 32, 'readback_differs')
    evaluation = envelope['manifest']['evaluation']
    for name, expected in (('qualification', evaluation.get('qualification')),
                           ('stress_reference', evaluation.get('stress_reference', {'status': 'not_recorded'})),
                           ('qualification_source', 'signed_manifest' if evaluation.get('qualification') is not None
                            else 'absent_from_older_manifest')):
        require(name not in checked or checked[name] == expected, 'verification_summary_differs')
    if retain:
        require(binding['review_runtime'] == review_identity(), 'review_runtime_changed_during_collection')
        outputs = {**{name: inputs[name] for name in ('verification.json', 'envelope.json')}, **content}
        persist(store, {args.folder / name: data for name, data in outputs.items()})
        store.seed('operational_review', path, receipt)
        require(store.get('operational_review', path)[0] == receipt, 'review_receipt_registration_differs')
    return full, mode


def service_json(instance, *arguments, build):
    require(re.fullmatch('[a-z0-9][a-z0-9-]*', instance), 'invalid_service_instance')
    env = dict(os.environ, QR_BACKTEST_INSTANCE=instance, QR_BACKTEST_EXPECT_SUBMIT_BUILD=build)
    env.pop('QR_BACKTEST_RELEASE_NAME', None)
    return subprocess.check_output([shutil.which('pwsh') or 'powershell', '-NoProfile', '-File', str(Path(__file__).with_name('client.ps1')),
                                    *arguments], env=env)


def collect(args, store, session, revision, *, refresh=False):
    # The independent report requires the full research environment, before any job is submitted.
    from quant_research_signal_runtime.dividend_report import explain_account  # noqa: F401

    frozen, frozen_revision, inputs = frozen_inputs(args, store, session)
    original, root = original_base(store, frozen)
    study, identity = frozen['study'], frozen['inputs']['definition.json']['sha256']
    trial = study + ':batch'
    with ZipFile(original.store.resolve(args.release_sha256)) as bundle:
        plan, source = registered_study_plan(bundle, trial, identity)
        release = parse_json(bundle.read('release-manifest.json'))
    require(plan['trial_id'] == trial and source['freeze_ref']['sha256'] == frozen['inputs']['freeze.md']['sha256']
            and plan['build_sha256'] == release['build_sha256'] and release['environment'] == 'engineering',
            'collection_plan_differs')
    if not args.apply:
        return dict(study=study, trial=trial, planned_accounts=len(plan['accounts']))
    folder = args.folder
    transport_digest = plan['definition_sha256']

    def obtain(name, validate, *command):
        file = folder / name
        raw = file.read_bytes() if file.exists() else service_json(args.instance, *command, build=release['build_sha256'])
        value = parse_json(raw)
        validate(value)
        if name == 'submission.json' and not file.exists():
            # Keep the original job locator across disconnects; publish proofs only after independent verification.
            persist(store, {file: raw})
        inputs[name] = raw
        return value

    def check_job(job):
        require(re.fullmatch('[a-f0-9]{32}', job['run_id']) and job['trial_id'] == trial and
                job['definition_sha256'] == transport_digest, 'collection_submission_differs')

    job = obtain('submission.json', check_job, 'submit', '--trial-id', trial, '--definition-sha256', transport_digest,
                 '--idempotency-key', 'dividend-' + study + '-' + transport_digest[:16])
    run = job['run_id']
    if not all((folder / name).is_file() for name in ('verification.json', 'envelope.json')):
        while True:
            state = parse_json(service_json(args.instance, 'status', run, build=release['build_sha256']))
            require(state['run_id'] == run and state['trial_id'] == trial and state['definition_sha256'] == transport_digest,
                    'collection_status_differs')
            if state['state'] == 'succeeded':
                break
            require(state['state'] in ACTIVE, f"collection_service_state_{state['state']}:{state.get('failure')}")
            time.sleep(5)

    def check_proof(proof):
        require(proof['build_sha256'] == release['build_sha256'] and proof['verified_accounts'] == len(plan['accounts'])
                and proof['run_id'] == run and proof['trial_id'] == trial and proof['scope'] == 'engineering',
                'collection_verification_differs')

    proof = obtain('verification.json', check_proof, 'verify', run, trial, transport_digest)

    def check_envelope(envelope):
        manifest = envelope['manifest']
        require(manifest['run_id'] == run and manifest['definition_sha256'] == transport_digest and
                manifest['artifact_ref'] == proof['artifact'] and manifest['build_sha256'] == proof['build_sha256'],
                'collection_envelope_differs')

    obtain('envelope.json', check_envelope, 'result', run)
    full, mode = checked_report(args, store, frozen, frozen_revision, original, root, inputs, retain=True, refresh=refresh)
    return dict(study=study, run=run, verified_accounts=proof['verified_accounts'], review=mode,
                candidates=list(full['candidates']))


def publish(args, store, session, revision):
    folder = args.folder
    frozen, frozen_revision, inputs = frozen_inputs(args, store, session)
    study, comparison = frozen['study'], frozen.get('active_reference')
    inputs.update({name: (folder / name).read_bytes() for name in RESULT_FILES})
    original, root = original_base(store, frozen)
    full, mode = checked_report(args, store, frozen, frozen_revision, original, root, inputs)
    trial, run = full['trial_id'], full['run_id']
    if comparison:
        active = full['active_reference']
        require(all(active[k] == value for k, value in comparison.items()) and active['books_matched'] == 32,
                'signed_active_reference_differs')
    refs = {name: ref(folder / name, data) for name, data in inputs.items()}
    files, entries = candidate_deliveries(full, parse_json(args.analysis.read_bytes()), folder, refs, frozen_revision, original.store)
    summary = dict(schema='dividend_search_signed_historical_batch_v1', environment='engineering', study_id=study,
                   service_run_id=run, service_trial_id=trial, operator_release_sha256=args.release_sha256,
                   artifact_ref=full['artifact_ref'], current_original_base_run=full['original_base_run_id'],
                   freeze_record_revision=frozen_revision, entries=entries, evidence=refs)
    if comparison:
        summary['active_reference'] = full['active_reference']
    if 'research_criteria' in full:
        summary['research_criteria'] = full['research_criteria']
    index_path = folder / 'signed-historical-deliveries.json'
    files[index_path] = encode(summary)
    index = ref(index_path, files[index_path])
    require(all(not path.exists() or path.read_bytes() == content for path, content in files.items()),
            'existing_dividend_publication_differs')
    # The input files above were already read and checked against the signed account reconstruction.
    files.update({folder / name: data for name, data in inputs.items()})
    result = {'study': study, 'run': run, 'receipts': len(entries), 'index_sha256': index['sha256'], 'review': mode}
    if args.apply:
        ledger = MySQLResearchLedger(LANE, workspace=args.workspace, store=store)
        active, _, _ = load_session(ledger, materialize_accounts=False)
        require(active['lane'] + '/' + active['run_id'] == args.session and active['status'] == 'active' and
                active['dividend_service_result'] == frozen['prior_base'], 'unexpected_active_session')
        persist(store, files)
        path = key(args.session, study, 'signed-results')
        body = dict(**summary, framework_session=args.session, result_ref=index)
        result['operational_review_revision'] = store.seed('operational_review', path, body)
        record_deliveries(ledger, deliveries=entries)
        state, result['session_revision'] = store.get('research_session', args.session)
        require(all(entry in state['deliveries'] for entry in entries) and
                store.get('operational_review', path)[0] == body, 'publication_readback_differs')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    pre = commands.add_parser('freeze', help='Freeze committed inputs before submitting a backtest')
    pre.add_argument('--round-path', required=True, help='Git-relative directory with definition.json and freeze.md')
    pre.add_argument('--commit', required=True, help='Full Git commit ID for the round')
    criteria = pre.add_mutually_exclusive_group(required=True)
    criteria.add_argument('--criteria-from', help='Previously frozen study in this session')
    criteria.add_argument('--criteria-path', help='Git-relative criteria file in --commit')
    post = commands.add_parser('publish', help='Verify signed accounts and register historical candidate reviews')
    post.add_argument('--analysis', type=Path, required=True)
    collect_cmd = commands.add_parser('collect', help='Submit or resume an admitted study and independently review it')
    collect_cmd.add_argument('--instance', required=True, help='Existing engineering service instance')
    for command in (collect_cmd, post):
        command.add_argument('--release-sha256', required=True, help='Independently pinned operator release ZIP digest')
    for sub in (pre, collect_cmd, post):
        sub.add_argument('--workspace', type=Path, default=WORKSPACE)
        sub.add_argument('--session', required=True, help='Active central lane/run_id')
        sub.add_argument('--folder', type=Path, required=True, help='Round directory under the shared research archive')
        sub.add_argument('--apply', action='store_true', help='Write immutable evidence and register it in central MySQL')
    args = parser.parse_args()
    args.workspace, args.folder = args.workspace.resolve(), args.folder.resolve()
    store = CentralStore()
    research_root = store.archive_root / 'quant_research' / 'research'
    require(research_root.resolve() in args.folder.parents, 'expected_central_research_folder')
    # Preserve the catalog's path spelling when a Windows UNC resolver case-folds the host.
    args.folder = research_root / args.folder.relative_to(research_root.resolve())
    session, revision = store.get('research_session', args.session)
    require(session['lane'] == LANE and LANE + '/' + session['run_id'] == args.session and
            session['status'] == 'active' and session.get('dividend_service_result'), 'unexpected_dividend_session')
    require(args.command == 'freeze' or digest(args.release_sha256), 'invalid_pinned_release')
    result = {'freeze': freeze, 'collect': collect, 'publish': publish}[args.command](args, store, session, revision)
    print(json.dumps({'applied': args.apply, **result}))


if __name__ == '__main__':
    main()
