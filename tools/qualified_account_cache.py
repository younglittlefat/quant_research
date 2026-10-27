"""Transport qualified saved accounts; never execute or replace an account."""
from pathlib import Path

import pandas as pd

from quant_research.adapters.storage import RunStore
from quant_research.continuity.cell_spec import nas_output
from quant_research.continuity.contracts import runtime_identity
from run_native_fire_batch import read, save


def reuse_saved_accounts(preparation_ref, saved_M_N_ref, destination, proof_path):
    preparation, computed = read(preparation_ref), read(saved_M_N_ref)
    known = {}
    for record in computed['records']:
        summary = read(record['summary_ref'])
        assert summary['complete'] and summary['eligible'] and not summary['errors']
        source = RunStore(Path(summary['result_ref']['path']).parents[3]/'_accounts')
        for value in summary['full_role_NI'].values():
            known.setdefault(value['account_id'], (value, source))
    expected = {value['account_id']: value for cell in preparation['cells']
                for value in [*cell['native'].values(), *cell['true_Base'].values()]}
    target = RunStore(nas_output(destination))
    rows, missing = [], []
    for aid, value in expected.items():
        identity = value['identity']
        exact = known.get(aid)
        association = False
        if exact is None and 'provider' in identity['computation_files']:
            matches = [(old, source) for old, source in known.values()
                if {k:v for k,v in old['identity'].items() if k != 'computation_files'} ==
                   {k:v for k,v in identity.items() if k != 'computation_files'}]
            if matches:
                assert len({old['account_id'] for old, _ in matches}) == 1
                exact = matches[0]; association = True
                old = exact[0]['identity']
                assert old['computation_files']['provider'] == identity['computation_files']['provider']
                assert identity['computation_files'] == {
                    **runtime_identity(), 'provider': old['computation_files']['provider']}
        if exact is None:
            missing.append(aid)
            continue
        old, source = exact
        original, manifest = source.load_account(old['account_id'], old['identity'], required=True)
        assert len(original) == 10 and manifest['audit']['status'] == 'passed'
        folder=target.root/'accounts'/aid
        exists = (folder/'manifest.json').exists()
        assert not folder.exists() or exists, 'Partial saved target account is preserved, never overwritten'
        if not exists:
            if association:
                target.save_account(aid, original, identity, manifest['audit'])
            else:
                assert old == value
                target.copy_account_from(source, aid, identity)
        copied, copied_manifest = target.load_account(aid, identity, required=True)
        assert set(copied) == set(original) and copied_manifest['audit'] == manifest['audit']
        for table in original:
            pd.testing.assert_frame_equal(original[table], copied[table], check_exact=True)
        rows.append(dict(account_id=aid, source_account_id=old['account_id'],
            already_valid=exists, original_Base_runtime_association=association,
            full_non_computation_NI_exact=True, all_ten_tables_and_audit_exact=True))
    return save(proof_path, dict(status='passed', preparation_ref=preparation_ref,
        saved_M_N_ref=saved_M_N_ref, destination=str(target.root), expected=len(expected),
        transported=len(rows), genuinely_new_or_missing=len(missing), missing=missing,
        records=rows, financial_replays=0, successful_accounts_overwritten=0))
