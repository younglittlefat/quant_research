"""Tie the bounded AER C889 raw formation check to its original signed replay."""

from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import pandas as pd

from quant_research.adapters.storage import file_hash
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import plan_filename, verify_attestation

from check_historical_formation import check, frames, verified_bytes, write


def ref(path):
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': file_hash(path)}


def link(root):
    candidate_ref = ref(root / 'signal-formation-AER255-01-2020-r5/receipt.json')
    base_ref = ref(root / 'signal-raw-base-AER255-01-2020-r2/receipt.json')
    candidate, base = (json.loads(verified_bytes(item)) for item in (candidate_ref, base_ref))
    check(candidate['cohort'] == base['cohort'] == 'cash_start_2020' and candidate['packet_ref'] == base['packet_ref']
          and candidate['checks']['exact_formation_identities'] and candidate['checks']['exact_decision_dates'],
          'Original candidate and regenerated Base do not bind the same frozen inputs')
    raw = base['checks']['raw_stream']['decisions']
    generated = [json.loads(line) for line in verified_bytes(raw['generated_ref']).splitlines()]
    common_base = pd.read_parquet(BytesIO(verified_bytes(candidate['frozen_common_base'])))
    dates = pd.DatetimeIndex([row['as_of_date'] for row in generated])
    expected = common_base.loc[common_base['formation_date'].isin(dates)].reset_index(drop=True)
    prepared = pd.DataFrame([row['decision']['target_weights'] if row['decision'] is not None else {} for row in generated],
                            index=dates).fillna(0.0)
    prepared = prepared.reindex(columns=expected.columns.drop('formation_date'), fill_value=0.0)
    candidate_base_comparison = frames(expected, prepared.rename_axis('formation_date').reset_index(), 'candidate_base_input')
    evidence = json.loads(verified_bytes({**ref(root / 'historical-economics-five-lane-evidence-v1.json'),
                                         'sha256': '05fef0b5bd991c5c675e055afb93b4938a5dafeea5b1c6485eeaea2d5432d545'}))
    source = evidence['samples']['AER255-01']
    receipt = json.loads(verified_bytes(source['service_client_receipt']))
    envelope = receipt['envelope']
    signed = envelope['manifest']
    release = ref(root / 'release-evidence/census-03-admitted.zip')
    with ZipFile(release['path']) as z:
        published = json.loads(z.read('release-manifest.json'))
        plan_path = 'plans/' + plan_filename(signed['trial_id'], signed['definition_sha256'])
        plan_raw = z.read(plan_path)
    plan = json.loads(plan_raw)
    check(sha256(plan_raw).hexdigest() == published['files'][plan_path]
          and canonical_hash(plan) == signed['plan_sha256'] and published['key_id'] == signed['key_id']
          and published['build_sha256'] == signed['build_sha256'], 'Signed account service release or plan differs')
    cas_root = root / 'service-archive/quant_research/objects/sha256'

    def paths(digests):
        resolved = {digest: cas_root / digest[:2] / digest[2:4] / digest for digest in digests}
        check(all(file_hash(path) == digest for digest, path in resolved.items()), 'Engineering CAS byte digest differs')
        return resolved

    observed = verify_attestation(envelope, {published['key_id']: published['public_key_hex']},
        environment=published['environment'], trial_id=plan['trial_id'], task_id=plan['task_id'], lane=plan['lane'],
        definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'], expected_accounts=plan['accounts'],
        resolve_many=paths, build_sha256=published['build_sha256'], run_id=source['run_id'], plan_sha256=canonical_hash(plan))
    reconciliations = {}
    for role in ('base:candidate', 'candidate'):
        account, = [row for row in observed['accounts'] if row['role'] == role and row['scenario'] == 'normal']
        item, = [entry for entry in account['evidence'] if '/verification-' in entry['path']]
        object_ref = {**item, 'path': str(paths([item['sha256']])[item['sha256']])}
        review = json.loads(verified_bytes(object_ref))
        expected_manifest = (base['checks']['account_formation']['original_manifest_ref'] if role == 'base:candidate'
                             else source['original_account_manifest'])
        check(review['original_manifest_sha256'] == expected_manifest['sha256']
              and review['exact_table_comparison']['status'] == 'passed', f'Signed account mismatch in {role}')
        reconciliations[role] = {'service_verification_ref': object_ref, 'original_manifest_ref': expected_manifest,
                                 'signed_computation_id': account['computation_id']}
    output = root / 'signal-raw-base-AER255-01-2020-r2/linked-evidence.json'
    write(output, {'schema': 'qr-historical-signal-replay-link-v1', 'verified_at_utc': datetime.now(timezone.utc).isoformat(),
                   'cohort': base['cohort'], 'packet_ref': base['packet_ref'], 'raw_base_ref': base_ref,
                   'frozen_view_candidate_ref': candidate_ref, 'candidate_base_input_comparison': candidate_base_comparison,
                   'raw_base_exact': base['exact'], 'signature_and_full_artifact_readback': True,
                   'installed_release_ref': release, 'signed_result_client_ref': source['service_client_receipt'],
                   'signed_plan_sha256': observed['plan_sha256'], 'signed_run_id': observed['run_id'], 'accounts': reconciliations,
                   'kept_failure': ref(root / 'signal-raw-base-AER255-01-2020/receipt.json')})
    check(base['exact'] and candidate_base_comparison['exact'], 'Raw Base formation evidence differs')
    print(json.dumps(ref(output)))


if __name__ == '__main__':
    link(Path(sys.argv[1]).resolve(strict=True))
