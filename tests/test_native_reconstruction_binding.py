"""Explicit native-parent reconstructions keep old identities and failures intact."""
from copy import deepcopy

import pytest

from quant_research.adapters.storage import write_json
from quant_research.continuity.delivery import candidate_identity
from quant_research.continuity.period_coverage import definition_bindings
from quant_research.continuity.session import reference
from quant_research.core.experiment import canonical_hash, EvidenceError


def case(root):
    parent = {'lane': 'trend_following', 'item_id': 'old-item', 'formula': 'original full-history formula'}
    child = {**parent, 'formula': 'cash until genuine history ready; original formula thereafter'}
    source = root/'parent.json'; write_json(source, parent)
    authorization = root/'authorization.json'
    write_json(authorization, {'schema': 'user_reconstruction_authorization_v1', 'user_message': '同意按此重建。'})
    entry = {'kind': 'source_rejected_native_definition', 'candidate_id': candidate_identity(parent),
             'run_id': 'old-run', 'original_id': parent['item_id'], 'experiment': parent,
             'original_failure': '2020 history incomplete', 'definition_refs': [{'source_ref': reference(source)}]}
    inventory = root/'inventory.json'; write_json(inventory, {'strategies': [entry]})
    row = {'inventory_candidate_id': entry['candidate_id'], 'inventory_entry_sha256': canonical_hash(entry),
           'original_run_id': 'old-run', 'original_item_id': 'old-item', 'experiment': child,
           'parent_experiment': parent, 'relationship': 'authorized_executable_reconstruction',
           'authorization_ref': reference(authorization), 'semantic_changes': ['cash before true history'],
           'original_nav_equivalence': False, 'recovery_evidence_refs': [reference(source)], 'reason': 'Approved rebuild.'}
    plan_ref = reference(source)
    document = {'schema': 'historical_definition_bindings_v1', 'lane': 'trend_following',
                'period_plan_ref': plan_ref, 'bindings': [row]}
    return entry, child, document, plan_ref, reference(inventory)


@pytest.mark.parametrize('change', [None, 'no_auth', 'changed_parent', 'same_identity', 'nav_equivalence'])
def test_native_reconstruction_binding_is_explicit_and_immutable(tmp_path, change):
    entry, child, document, plan_ref, inventory_ref = case(tmp_path)
    before = deepcopy(entry)
    row = document['bindings'][0]
    if change == 'no_auth': row.pop('authorization_ref')
    if change == 'changed_parent': row['parent_experiment'] = {**row['parent_experiment'], 'formula': 'other'}
    if change == 'same_identity': row['experiment'] = dict(row['parent_experiment'])
    if change == 'nav_equivalence': row['original_nav_equivalence'] = True
    path = tmp_path/'binding.json'; write_json(path, document)
    body = {'lane': 'trend_following', 'scope': 'historical_supplement', 'period_plan_ref': plan_ref,
            'historical_definition_bindings': [{'binding_ref': reference(path)}]}
    plan = {'historical_inventory_ref': inventory_ref}
    if change:
        with pytest.raises(EvidenceError): definition_bindings(body, plan, tmp_path)
    else:
        aliases, refs = definition_bindings(body, plan, tmp_path)
        assert list(aliases) == [candidate_identity(child)]
        assert aliases[candidate_identity(child)]['inventory_candidate_id'] == entry['candidate_id']
        assert row['authorization_ref'] in refs
    assert entry == before
