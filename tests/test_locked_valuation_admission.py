from copy import deepcopy
import json

import pytest

from quant_research.adapters.locked_valuation_admission import validate_extension
from quant_research.adapters.storage import file_hash, write_json
from quant_research.core.experiment import EvidenceError


def reference(path):
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def approve(tmp_path, policy):
    write_json(tmp_path/'changed-policy.json', policy)
    ref = reference(tmp_path/'changed-policy.json')
    return {'parent_policy_ref': ref}, ref


def setup_policy(tmp_path):
    def quotes(name, bars):
        path = tmp_path/name
        path.write_text('source='+json.dumps({'code': 0, 'data': {'nq400001': {'day': bars}}})+';', 'utf8')
        return reference(path)
    old = quotes('old.raw', [['2026-09-30', '2', '3']])
    new = quotes('new.raw', [['2026-09-30', '2', '3'], ['2026-10-08', '4', '5']])
    parent = {'schema': 'c356_fsta_legacy_valuation_engineering_policy_v1',
              'ordinary_holder_research_premise': True, 'ordinary_quantity_ratio': 1,
              'actual_funds_authorized': False, 'cash_rights': [], 'cutoff': '2026-09-30',
              'scope': {'definition': 'OLD', 'cohorts': ['continuous'], 'old_codes': ['OLD.SH'],
                        'original_capital_cny': 100000000},
              'anchors': [{'old_code': 'OLD.SH', 'successor': '400001', 'factor': '2', 'price_ref': old}]}
    write_json(tmp_path/'parent.json', parent)
    review = {'scope': 'descriptive_research_only', 'definitions': ['NEW'],
              'cohorts': {'continuous': {'start': '2020-01-02', 'end': '2026-10-08'}},
              'cutoff': '2026-10-08', 'evidence_refs': [new]}
    write_json(tmp_path/'review.json', review)
    policy = deepcopy(parent)
    policy.update(previous_policy_ref=reference(tmp_path/'parent.json'),
                  source_review_ref=reference(tmp_path/'review.json'), cutoff='2026-10-08')
    policy['scope']['definition'] = 'NEW'
    policy['anchors'][0]['price_ref'] = new
    write_json(tmp_path/'policy.json', policy)
    approved = reference(tmp_path/'policy.json')
    return {'parent_policy_ref': approved}, policy, approved, {file_hash(tmp_path/'parent.json')}


def test_current_permission_keeps_units_cash_and_entire_original_raw_prefix(tmp_path):
    body, policy, approved, known = setup_policy(tmp_path)
    validate_extension(body, policy, approved, legacy_policy_hashes=known)
    for field, value in [('ordinary_quantity_ratio', 2), ('actual_funds_authorized', True),
                          ('cash_rights', [{'new_cash': 1}])]:
        changed = deepcopy(policy); changed[field] = value
        changed_body, changed_ref = approve(tmp_path, changed)
        with pytest.raises(EvidenceError, match='changes the admitted valuation model'):
            validate_extension(changed_body, changed, changed_ref, legacy_policy_hashes=known)
    with pytest.raises(EvidenceError, match='not approved by this mandate'):
        validate_extension(body, policy, None, legacy_policy_hashes=known)
    with pytest.raises(EvidenceError, match='admitted model ancestor'):
        validate_extension(body, policy, approved, legacy_policy_hashes=set())


def test_extension_cannot_revise_frozen_quotes_or_grant_another_definition(tmp_path):
    body, policy, approved, known = setup_policy(tmp_path)
    changed = deepcopy(policy); changed['scope']['definition'] = 'UNREVIEWED'
    with pytest.raises(EvidenceError, match='differs from its approved bytes'):
        validate_extension(body, changed, approved, legacy_policy_hashes=known)
    changed_body, changed_ref = approve(tmp_path, changed)
    with pytest.raises(EvidenceError, match='does not cover'):
        validate_extension(changed_body, changed, changed_ref, legacy_policy_hashes=known)
    path = tmp_path/'revised.raw'
    path.write_text('s='+json.dumps({'code': 0, 'data': {'nq400001': {'day': [['2026-09-30', '2', '4']]}}}), 'utf8')
    changed = deepcopy(policy); changed['anchors'][0]['price_ref'] = reference(path)
    changed_body, changed_ref = approve(tmp_path, changed)
    with pytest.raises(EvidenceError, match='revises or drops'):
        validate_extension(changed_body, changed, changed_ref, legacy_policy_hashes=known)
