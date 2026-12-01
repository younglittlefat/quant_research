"""Authenticate, derive and atomically publish narrow dividend v2 plans."""

from hashlib import sha256
from pathlib import Path

from quant_research.core.experiment import canonical_hash

from .admission import archive_approved_bytes, publish_once
from .dividend_core_satellite import FIRST_STUDY, LANE, RUNNER, V1, V2, _read, matrix, validate_definition
from .protocol import (PLAN_SCHEMA, PlanRegistry, ServiceError, canonical_bytes, digest, dividend_study_file, exact_fields,
                       parse_json, read_dividend_study, require, token)


def register_study(plan_dir, store, raw, definition, *, sources, build, accounts,
                   principals, disclosure, template_sha256=None):
    require(definition['schema'] == V2, 'dividend_prepare_requires_v2')
    study = definition['study_id']
    ref = {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}
    path = dividend_study_file(plan_dir, study)
    path.parent.mkdir(exist_ok=True)
    require(path.parent.resolve(strict=True) == path.parent and not path.is_symlink(),
            'unsafe_dividend_study_file', 503)

    plans = []
    for candidate in sorted(definition['candidates']):
        execution = {'definition_ref': ref, 'candidate': candidate, 'sources': sources}
        if template_sha256 is not None:
            execution['template_plan_sha256'] = template_sha256
        plans.append(dict(schema=PLAN_SCHEMA, trial_id=f'{study}:{candidate}', task_id=study, lane=LANE,
                          definition_sha256=canonical_hash({'definition_sha256': ref['sha256'], 'candidate': candidate}),
                          plan_revision=canonical_hash(execution), build_sha256=build, principals=principals,
                          runner=RUNNER, execution=execution, accounts=accounts, disclosure=disclosure))
    PlanRegistry(plans)
    document = {'study_id': study, 'definition_ref': ref, 'plans': plans}
    data = canonical_bytes(document)
    if path.exists():
        registered = read_dividend_study(path)
        require(canonical_bytes(registered) == data, 'dividend_study_conflict', 409)
        require(_read(store, registered['definition_ref']) == raw, 'dividend_definition_readback_differs', 503)
    else:
        # A release restored from the earlier operator-only format can already use this study ID.
        for static in plan_dir.glob('*.json'):
            require(parse_json(static.read_bytes())['task_id'] != study, 'dividend_study_conflict', 409)
        require(archive_approved_bytes(store, raw) == ref, 'dividend_definition_readback_differs', 503)
        try:
            publish_once(path, data)
        except FileExistsError as exc:
            raise ServiceError('dividend_study_conflict', 409) from exc
        require(read_dividend_study(path) == document, 'dividend_study_readback_differs', 503)
    return {'study_id': study, 'definition_ref': ref, 'template_plan_sha256': template_sha256,
            'plans': [{**{key: plan[key] for key in ('trial_id', 'definition_sha256', 'plan_revision')},
                       'plan_sha256': canonical_hash(plan), 'accounts': len(plan['accounts'])} for plan in plans]}


class DividendPreparation:
    def __init__(self, settings, registry, store, build):
        config = settings['dividend_prepare']
        exact_fields(config, ('trial_id', 'definition_sha256', 'plan_sha256', 'principals'),
                     'invalid_dividend_prepare_settings')
        principals = config['principals']
        require(isinstance(principals, list) and principals and all(token(name) and name in settings['tokens']
                for name in principals) and len(set(principals)) == len(principals)
                and token(config['trial_id']) and digest(config['definition_sha256']) and digest(config['plan_sha256'])
                and settings.get('plan_dir') and
                (settings['environment'] == 'engineering' or settings['environment'].startswith('engineering-')),
                'invalid_dividend_prepare_settings')
        template = registry.get(config['trial_id'], config['definition_sha256'], principals[0])
        require(template['runner'] == RUNNER and template['lane'] == LANE and template['task_id'] == FIRST_STUDY
                and template['build_sha256'] == build and canonical_hash(template) == config['plan_sha256']
                and set(principals) <= set(template['principals']), 'dividend_prepare_template_differs')
        execution = template['execution']
        exact_fields(execution, ('definition_ref', 'candidate', 'sources'), 'invalid_dividend_prepare_template')
        definition = validate_definition(parse_json(_read(store, execution['definition_ref'])))
        candidate = execution['candidate']
        sources = execution['sources']
        require(definition['schema'] == V1 and candidate in definition['candidates']
                and template['trial_id'] == f'{FIRST_STUDY}:{candidate}'
                and template['definition_sha256'] == canonical_hash(
                    {'definition_sha256': execution['definition_ref']['sha256'], 'candidate': candidate})
                and template['plan_revision'] == canonical_hash(execution) and template['accounts'] == matrix(definition)
                and {key: ref.get('sha256') for key, ref in sources.items()} == definition['source_sha256']
                and all(set(ref) == {'sha256', 'bytes'} and type(ref['bytes']) is int and ref['bytes'] > 0
                        for ref in sources.values()), 'dividend_prepare_template_differs')
        self.plan_dir = Path(settings['plan_dir'])
        self.store = store
        self.allowed = frozenset(principals)
        self.template = template
        self.template_sha256 = config['plan_sha256']

    def __call__(self, raw, principal):
        require(principal in self.allowed, 'run_not_available', 404)
        require(type(raw) is bytes and 0 < len(raw) <= 8192, 'invalid_dividend_definition_size')
        submitted = parse_json(raw)
        require(isinstance(submitted, dict) and submitted.get('schema') == V2, 'dividend_prepare_requires_v2')
        definition = validate_definition(submitted)
        template = self.template
        sources = template['execution']['sources']
        require({key: ref['sha256'] for key, ref in sources.items()} == definition['source_sha256'],
                'dividend_variant_sources_differ', 503)
        return register_study(self.plan_dir, self.store, raw, definition, sources=sources,
                              build=template['build_sha256'], accounts=template['accounts'],
                              principals=template['principals'], disclosure=template['disclosure'],
                              template_sha256=self.template_sha256)
