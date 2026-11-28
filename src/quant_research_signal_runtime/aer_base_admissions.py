"""Code-approved, read-only access to verified C889 Base streams."""
import hashlib
import json
import re

import pandas as pd

from quant_research.adapters.central import ordered_evidence_reads, read_evidence_operation
from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import environment_identity, require
from quant_research.core.experiment import canonical_hash

from . import aer_deployed


# Operators add the byte identity of an exact, complete native Base manifest
# after independent validation and registration of its entire CAS closure.
C889_BASE_ADMISSIONS = {
    # Original ETF provider responses, through 2026-09-30.
    '53f68c77e1f2b24c6720e425f219c9661eb18f762ffe79fdfc40a45979fcaca2': {
        'sha256': 'e0e9d707b88afabe364bc528543f59cc44446d42b7efc7f787a42ce9fb0c6f2e', 'bytes': 2153},
    # AER255 native research source, through 2026-11-17.
    '469edc609d84c982587c047998c859cbbcd57792f1c06601e5aec42844f1fd64': {
        'sha256': 'b0d2816c0f59c41a9d79ed9ef1e421ededf57de064b34fbe4534e05e7f1a9a2e', 'bytes': 2145},
}
REF_FIELDS = ('source_ref', 'calendar_ref', 'c889_policy_ref', 'validation_ref')


def _request(config):
    references = {}
    for field in REF_FIELDS:
        ref = config[field]
        require(isinstance(ref, dict) and isinstance(ref.get('path'), str)
                and isinstance(ref.get('sha256'), str) and re.fullmatch('[a-f0-9]{64}', ref['sha256'])
                and ('bytes' not in ref or (type(ref['bytes']) is int and ref['bytes'] >= 0)),
                'C889 Base request has an invalid reference', field=field)
        references[field] = ref['sha256']
    days = [pd.Timestamp(day).strftime('%Y-%m-%d') for day in config['dates']]
    require(days and days == sorted(set(days)), 'C889 Base request dates must be nonempty, sorted and unique')
    return {'schema': 'c889_deployed_base_request_v1', 'refs': references, 'dates': days,
            'cohort': 'continuous', 'initial_cash': 50000, 'initial_positions': {},
            'code': aer_deployed._native_code_hashes(), 'environment': environment_identity()}


def request_sha256(config):
    """Identify an operator-frozen request independently of its physical locators."""
    return canonical_hash(_request(config))


def find(config, *, store, workspace):
    if config.get('c889_policy_ref') is None:
        return None
    request = _request(config)
    key = canonical_hash(request)
    if key not in C889_BASE_ADMISSIONS:
        return None
    approval = C889_BASE_ADMISSIONS[key]
    require(store is not None and store.prefix == 'qr_', 'C889 Base admission requires production CAS')
    require(set(approval) == {'sha256', 'bytes'} and type(approval['bytes']) is int and approval['bytes'] > 0,
            'Invalid C889 Base admission')
    verified = {}

    def resolve(ref, _workspace):
        digest = ref['sha256']
        if digest not in verified:
            verified[digest] = store.resolve(digest)
        path = verified[digest]
        require('bytes' not in ref or path.stat().st_size == ref['bytes'],
                'Admitted C889 Base object length differs', sha256=digest)
        return path

    days = request['dates']
    with store.batch_connections(), read_evidence_operation(), ordered_evidence_reads(resolve):
        manifest_ref = {**approval, 'path': str(resolve(approval, workspace))}
        manifest = aer_deployed.load_base(manifest_ref, workspace=workspace)
        require(manifest['mode'] == 'c889_deployed_base_only'
                and manifest['code_files'] == request['code']
                and all(manifest[field]['sha256'] == request['refs'][field] for field in REF_FIELDS),
                'Admitted C889 Base differs from the frozen request')
        for field in REF_FIELDS:
            resolve(config[field], workspace)
        batch = read_json(resolve(manifest['batch_result_ref'], workspace))
        identity = batch['identity']
        dates_sha = hashlib.sha256(json.dumps(days, separators=(',', ':')).encode()).hexdigest()
        require(identity['environment'] == request['environment']
                and identity['cohort'] == request['cohort']
                and identity['dates_sha256'] == dates_sha
                and (identity['first_date'], identity['last_date'], identity['dates_count'])
                == (days[0], days[-1], len(days)), 'Admitted C889 Base environment or dates differ')
    return {'native_base_ref': manifest_ref, 'stream_mode': 'admitted_c889_reuse',
            'dates_count': len(days), 'request_sha256': key}
