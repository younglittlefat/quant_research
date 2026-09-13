"""Prepare per-day zero-lot evidence using the corrected audited ETF parent."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import argparse
import shutil
import time
import zipfile

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_futures_zero_contracts import zero_contract_evidence

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'


def main(batch_root, out):
    require(not out.exists(), 'corrected futures proof preparation already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    shutil.copyfile(Path(__file__).with_name('trend_futures_zero_contracts.py'), out / 'trend_futures_zero_contracts.py')
    started = time.perf_counter()
    try:
        dispatch_ref = ref(batch_root / 'dispatch.json')
        dispatch = read_json(verify_ref(dispatch_ref, ROOT))
        contract = read_json(verify_ref(dispatch['contract_ref'], ROOT))
        require(contract['execution_admission_ref'] == read_json(OUT / 'corrected-admission37-latest.json')['admission_ref'], 'parent source admission is not corrected37')
        parent_record = next(r for r in dispatch['named_records'] if r['definition_id'] == 'I09-A01-frozen-reference')
        requests = [read_json(p) for p in (batch_root / 'requests').glob('*.json')]
        request = next(r for r in requests if r['record']['policy_hash'] == parent_record['policy_hash'])
        result = read_json(request['result_path'])
        require(result['summary']['status'] == 'completed_and_audited' and result['summary']['initial_cash'] == 100000., 'corrected parent package not completed')
        package_ref = result['archived_package_ref']
        package = verify_ref(package_ref, ROOT)
        repair_ref = ref(OUT / 'input-preparation/futures-unit-repair-v1/preparation.json')
        repair = read_json(verify_ref(repair_ref, ROOT))
        mapping = pd.read_parquet(verify_ref(repair['proposed_mapping_ref'], ROOT))
        check = read_json(verify_ref(repair['source_check_ref'], ROOT))
        ids = {r['definition_id'] for r in check['definition_checks'] if r['status'] in {
            'historical_consumed_quotes_match_not_execution_admitted', 'requires_source_repair'}}
        selection = read_json(verify_ref(repair['selection_ref'], ROOT))
        definitions = [r for r in selection['definitions'] if r['definition_id'] in ids]
        require(len(definitions) == 37, 'selected futures scope changed')
        parent = pd.read_parquet(verify_ref(parent_record['targets_ref'], ROOT)).set_index('formation_date')
        weights, original_parent_checks, target_sources = {}, [], {}
        for definition in definitions:
            etf_documents = [t['local_ref'] for t in definition['target_documents'] if t['logical_name'] == 'artifact_paths/target_positions']
            parent_id, precision, provenance_ref = 'I09-A01-frozen-reference', 'round_trip', None
            if etf_documents:
                etf_ref = etf_documents[0]
            else:
                require(definition['legacy_round'] == 12, 'original derivative parent targets absent')
                provenance_ref = ref(OUT / 'input-preparation-final/I12-original-parent-identity-v1.json')
                parent_identity = read_json(verify_ref(provenance_ref, ROOT))
                require(parent_identity['exactly_equal'] and parent_identity['parent_targets_ref'] == parent_record['targets_ref'], 'I12 original parent identity not verified')
                verify_ref(parent_identity['provenance_ref'], ROOT)
                etf_ref, parent_id, precision = parent_identity['original_source_ref'], parent_identity['consumed_item'], None
            if etf_ref['sha256'] not in {r['original_ref']['sha256'] for r in original_parent_checks}:
                rows = pd.read_csv(verify_ref(etf_ref, ROOT), parse_dates=['formation_date'], float_precision=precision)
                old_parent = rows.loc[rows.item_id.eq(parent_id)].pivot(index='formation_date', columns='ts_code', values='target_weight').reindex(index=parent.index, columns=parent.columns).fillna(0.).sort_index()
                require(old_parent.equals(parent), 'original derivative ETF parent differs from corrected account targets')
                original_parent_checks.append(dict(original_ref=etf_ref, consumed_item=parent_id, csv_precision=precision or 'default',
                    original_provenance_ref=provenance_ref, target_max_difference=0., exactly_equal=True))
            target_ref = next(t['local_ref'] for t in definition['target_documents'] if t['logical_name'] == 'artifact_paths/derivative_target_positions')
            if target_ref['sha256'] not in target_sources:
                target_sources[target_ref['sha256']] = pd.read_csv(verify_ref(target_ref, ROOT), parse_dates=['formation_date'], float_precision='round_trip')
            rows = target_sources[target_ref['sha256']]
            rows = rows.loc[rows.item_id.eq(definition['definition_id'])]
            weights[definition['definition_id']] = rows.pivot(index='formation_date', columns='root_code', values='target_weight').fillna(0.).sort_index()
        accounts = []
        with zipfile.ZipFile(package) as archive:
            inventory = read_json_bytes(archive.read('bundle_manifest.json'))
            summary = read_json_bytes(archive.read('summary.json'))
            require(summary['identity'] == result['summary']['identity'], 'parent package identity changed')
            for name in archive.namelist():
                if not name.endswith('/manifest.json'):
                    continue
                payload = archive.read(name)
                require(sha256(payload).hexdigest() == inventory['files'][name], 'parent manifest hash differs')
                manifest = read_json_bytes(payload)
                identity = manifest['identity']
                require(identity['initial_cash'] == 100000. and manifest['audit']['status'] == 'passed', 'parent cash or audit identity invalid')
                location = name.rsplit('/', 1)[0] + '/daily_account.parquet'
                content = archive.read(location)
                require(sha256(content).hexdigest() == manifest['tables']['daily_account']['sha256'], 'parent account bytes differ')
                variant = 'delay' if identity['delay'] == 2 else 'cost' if identity['cost'] == 2. else 'normal'
                accounts.append(dict(cohort=name.split('/')[0], variant=variant, delay=identity['delay'],
                    account=pd.read_parquet(BytesIO(content)), source=dict(manifest_path=name, manifest_sha256=sha256(payload).hexdigest(),
                        daily_account_path=location, daily_account_sha256=sha256(content).hexdigest())))
        require(len(accounts) == 45, 'original parent cohort paths changed')
        results = []
        for item, target in weights.items():
            frames, paths = [], []
            for account in accounts:
                evidence, proof = zero_contract_evidence(target, account['account'], mapping, delay=account['delay'])
                evidence['cohort'], evidence['variant'] = account['cohort'], account['variant']
                frames.append(evidence)
                paths.append(dict(cohort=account['cohort'], variant=account['variant'], parent_account_source=account['source'], **proof))
            path = out / (item + '-daily-lots.parquet')
            pd.concat(frames, ignore_index=True).to_parquet(path, index=False)
            results.append(dict(definition_id=item, daily_lot_evidence_ref=ref(path), paths=paths))
            write_json(out / 'progress.json', dict(completed_definitions=len(results), total_definitions=37, seconds=time.perf_counter() - started))
            print(item, len(results), sum(p['status'] == 'zero_contract_equivalence_proved' for p in paths), flush=True)
        write_json(out / 'preparation.json', dict(status='corrected_parent_conditional_lot_evidence_not_derivative_account_admission',
            records=results, definitions=37, paths=1665, zero_paths=sum(p['status'] == 'zero_contract_equivalence_proved' for r in results for p in r['paths']),
            original_parent_checks=original_parent_checks, parent_package_ref=package_ref, parent_targets_ref=parent_record['targets_ref'],
            dispatch_ref=dispatch_ref, contract_ref=dispatch['contract_ref'], unit_repair_ref=repair_ref,
            code_refs=[ref(out / Path(__file__).name), ref(out / 'trend_futures_zero_contracts.py')],
            seconds=time.perf_counter() - started, candidate_returns_computed=0, source_queries=0, provider_calls=0,
            boundary='Only original15 cohorts and37 selected futures definitions. Actual corrected ETF parent books are reused as conditional sizing inputs. A registered derivative source/execution admission and account equivalence contract are still required; recent targets, sources and controls remain separate.'))
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - started))
        raise


def read_json_bytes(value):
    import json
    return json.loads(value)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--batch-root', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    main(Path(args.batch_root), Path(args.out))
