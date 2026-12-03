"""Funded books from the three fixed seven-ETF reference policies."""

import ast
import dis
from functools import cached_property
from hashlib import sha256
from importlib import metadata
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from types import CodeType, FunctionType, ModuleType

from pymysql import MySQLError

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.contracts import environment_identity
from quant_research.core.experiment import canonical_hash
from quant_research_signals.trend_spiral import SYMBOLS

from .protocol import digest, exact_fields, member_name, parse_json, require


MECHANISMS = {'t43': 't43_reference', 'trend58': 'trend58_reference', 'passive': 'passive_seven'}
INPUT_SCHEMA = 'trend_seven_reference_inputs_v2'
ATTESTATION_FILE = 'reference-source.json'
SOURCE_ERRORS = (OSError, KeyError, TypeError, ValueError, MySQLError)
logger = logging.getLogger(__name__)


def _module_nodes(module):
    return ast.parse(Path(module.__file__).read_text(encoding='utf-8')).body


def _fingerprint_nodes(nodes):
    return canonical_hash([ast.dump(node, include_attributes=False) for node in nodes])


def _global_reads(code):
    reads = {op.argval for op in dis.get_instructions(code) if op.opname in ('LOAD_GLOBAL', 'LOAD_NAME')}
    for nested in code.co_consts:
        if isinstance(nested, CodeType):
            reads.update(_global_reads(nested))
    return reads


def _pure_signal_sources(function, module, financial_sources):
    """For the fixed mechanisms, follow local function references and bind imported dependencies."""
    functions = {node.name: node for node in _module_nodes(module) if isinstance(node, ast.FunctionDef)}
    pending = [function]
    code, bindings = {}, {}
    while pending:
        function = pending.pop()
        if function.__name__ in code:
            continue
        definition = functions.get(function.__name__)
        if definition is None:
            return None
        code[function.__name__] = ast.dump(definition, include_attributes=False)
        for name in _global_reads(function.__code__) & vars(module).keys():
            value = vars(module)[name]
            if isinstance(value, FunctionType) and value.__module__ == module.__name__:
                pending.append(value)
                bindings[name] = value.__qualname__
            elif isinstance(value, ModuleType) and value.__name__ in ('numpy', 'pandas'):
                bindings[name] = value.__name__
            elif isinstance(value, (FunctionType, type)) and value.__module__ in financial_sources:
                bindings[name] = [value.__module__, value.__qualname__]
            elif name == 'SYMBOLS' and value == SYMBOLS:
                bindings[name] = list(SYMBOLS)
            else:
                return None
    return {'functions': code, 'bindings': bindings}


def _registry_statement(node):
    # The installed registry is checked separately for each fixed mechanism.
    # Admit the declarative lists only. Calls in a modified registry bind its source.
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        name = node.targets[0].id
        if name in {'EIGHT_RULES', 'FULL_CALENDAR_RULES', 'CALENDAR_CHECKED_RULES', 'MECHANISMS'}:
            return not any(isinstance(part, ast.Call) for part in ast.walk(node.value))
    return False


def _reference_runtime_nodes(runtime):
    nodes = [node for node in _module_nodes(runtime) if not _registry_statement(node)]
    loaded = {part.id for node in nodes for part in ast.walk(node)
              if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Load)}
    for node in nodes:
        if isinstance(node, ast.ImportFrom) and (node.module or '').startswith('quant_research_signals'):
            # Keep bindings consumed outside the candidate-only registry.
            names = [alias for alias in node.names if alias.name == '*' or (alias.asname or alias.name) in loaded]
            if names:
                yield ast.ImportFrom(module=node.module, names=names, level=node.level)
        else:
            yield node


def dependency_digests():
    """Bind financial code and library builds, excluding the unrelated mechanism inventory."""
    from quant_research import runner
    from quant_research.adapters import storage
    from quant_research.continuity import contracts, implementation, period_coverage
    from quant_research.core import experiment
    from quant_research.lanes import capital
    from quant_research.markets import trend_account, trend_opening_policy
    from quant_research_signal_runtime import adapter, trend_deployed as deployed_bridge, trend_provider
    from quant_research_signal_runtime import trend_spiral as runtime
    from quant_research_signals import model, trend, trend_deployed, trend_eight_universe, trend_spiral as signals
    from . import trend_round
    import quant_research
    import quant_research_backtest_service
    import quant_research_signal_runtime
    import quant_research_signals

    modules = (runner, storage, contracts, implementation, period_coverage, experiment, capital,
               trend_account, trend_opening_policy, adapter, trend_provider, deployed_bridge, model, trend, trend_deployed,
               quant_research, quant_research_backtest_service, quant_research_signal_runtime,
               quant_research_signals)
    files = {module.__name__: file_hash(Path(module.__file__)) for module in modules}
    files[__name__] = file_hash(Path(__file__))
    files[runtime.__name__] = _fingerprint_nodes(_reference_runtime_nodes(runtime))
    files[trend_round.__name__] = _fingerprint_nodes(node for node in _module_nodes(trend_round)
        if not isinstance(node, ast.FunctionDef) or node.name != 'computation_files')
    libraries = {}
    for name in ('numpy', 'pandas', 'pyarrow', 'scipy'):
        package = metadata.distribution(name)
        record = package.read_text('RECORD')
        if record is None:
            return {}
        libraries[name] = [package.version, record, package.read_text('METADATA')]
    common = canonical_hash({'files': files, 'libraries': libraries, 'assets': list(SYMBOLS),
                             'eight_assets': list(trend_eight_universe.EIGHT_SYMBOLS)})
    result = {}
    for role, mechanism in MECHANISMS.items():
        function = runtime.MECHANISMS.get(mechanism)
        if (function is not getattr(signals, mechanism, None) or function is None
                or function in runtime.CALENDAR_CHECKED_RULES or function in runtime.EIGHT_RULES):
            continue
        sources = _pure_signal_sources(function, signals, files)
        if sources is not None:
            result[role] = canonical_hash({'common': common, 'mechanism': mechanism, 'sources': sources})
    return result


def input_digest(execution, runtime, definition, role, account, identity, financial_sources):
    """Bind the base view, account request and the fixed mechanism's financial sources."""
    mechanism = MECHANISMS.get(role)
    if (mechanism is None or role not in financial_sources
            or definition['roles'][role] != {'mechanism': mechanism, 'parameters': {}}):
        return None
    sources = runtime['sources']
    if (account.assets != list(SYMBOLS) or account.mode != 'weights' or account.native is not None
            or set(sources) != {'quotes', 'events', 'calendar', 'event_proofs'}
            or account.sources != {key: ref['sha256'] for key, ref in sources.items()}
            or 'implementation_check' not in identity):
        return None
    constraints = dict(definition['constraints'])
    constraints['assets'] = [symbol for symbol in SYMBOLS if symbol in constraints['assets']]
    # The source gate and formation receipt still bind the exact seven-ETF input
    # objects. The suite's pool description and unrelated assets only affect the
    # full mandate receipt recorded separately under the new computation identity.
    constraints.pop('universe_policy', None)
    check = dict(identity['implementation_check'])
    check.pop('constraints_sha256', None)
    book = {name: value for name, value in identity.items() if name != 'computation_files'}
    book['implementation_check'] = check
    return canonical_hash({'schema': INPUT_SCHEMA, 'financial_sources_sha256': financial_sources[role],
                           'environment': environment_identity(), 'role': role, 'mechanism': mechanism,
                           'sources': sources, 'clock': definition['clock'], 'cohort': execution['cohort'],
                           'opening_policy': execution['opening_policy'], 'constraints': constraints,
                           'book': book})


def _checked_bytes(path, ref):
    require(path.resolve(strict=True) == path, 'unsafe_trend_reference_path')
    payload = path.read_bytes()
    require(len(payload) == ref['bytes'] and sha256(payload).hexdigest() == ref['sha256'],
            'trend_reference_object_changed')
    return payload


class ReferenceBooks:
    def __init__(self, archive, output, load_source):
        self.archive = archive
        self.output = output
        self.load_source = load_source

    @cached_property
    def source(self):
        if self.load_source is None:
            return None
        try:
            envelope = self.load_source()
            manifest = envelope['manifest']
            ref = manifest['artifact_ref']
            exact_fields(ref, ('sha256', 'bytes'), 'invalid_trend_reference_bundle_ref')
            require(digest(ref['sha256']) and type(ref['bytes']) is int and ref['bytes'] > 0,
                    'invalid_trend_reference_bundle_ref')
            bundle = parse_json(_checked_bytes(self.archive.resolve(ref['sha256']), ref))
            require(isinstance(bundle, dict) and bundle.get('schema') == 1 and isinstance(bundle.get('files'), dict),
                    'invalid_trend_reference_bundle')
            by_cell = {(row['role'], row['cohort'], row['scenario']): row for row in manifest['accounts']}
            return envelope, bundle['files'], by_cell
        except SOURCE_ERRORS as exc:
            logger.info('Trend reference source unavailable (%s)', getattr(exc, 'code', type(exc).__name__))
            return None

    def _match(self, row, input_sha256):
        if input_sha256 is None or self.source is None:
            return None
        envelope, files, cells = self.source
        previous = cells.get((row['role'], row['cohort'], row['scenario']))
        if previous is None or previous.get('reference_input_sha256') != input_sha256:
            return None
        previous_id = previous['computation_id']
        prefix = f'accounts/{previous_id}/'
        members = {}
        for ref in previous['evidence']:
            path = ref['path']
            if not path.startswith(prefix):
                continue
            exact_fields(ref, ('path', 'sha256', 'bytes'), 'invalid_trend_reference_member')
            member = files.get(path, {})
            name = path.removeprefix(prefix)
            require(member_name(name) and '/' not in name and name not in members and digest(ref['sha256'])
                    and type(ref['bytes']) is int and ref['bytes'] >= 0
                    and member.get('sha256') == ref['sha256'] and member.get('byte_size') == ref['bytes'],
                    'trend_reference_member_differs')
            members[name] = {'sha256': ref['sha256'], 'bytes': ref['bytes']}
        require('manifest.json' in members, 'trend_reference_account_manifest_missing')
        manifest = envelope['manifest']
        origin = {'run_id': manifest['run_id'], 'trial_id': manifest['trial_id'], 'task_id': manifest['task_id'],
                  'build_sha256': manifest['build_sha256'],
                  'account_id': previous_id, 'manifest_sha256': members['manifest.json']['sha256'],
                  'attestation_sha256': canonical_hash(envelope), 'artifact_ref': manifest['artifact_ref']}
        return origin, members

    def materialize(self, row, input_sha256, aid, identity, expected_tables):
        """Stage the sealed ledger bytes under this job's ordinary account identity."""
        try:
            available = self._match(row, input_sha256)
            if available is None:
                return None
            origin, members = available
            sizes = {ref['sha256']: ref['bytes'] for ref in members.values()}
            paths = self.archive.resolve_many(sizes, expected_sizes=sizes)
            manifest_ref = members['manifest.json']
            manifest = parse_json(_checked_bytes(paths[manifest_ref['sha256']], manifest_ref))
            require(canonical_hash(manifest['identity']) == origin['account_id']
                    and set(manifest['tables']) == set(expected_tables)
                    and set(members) == {'manifest.json', *(ref['file'] for ref in manifest['tables'].values())},
                    'trend_reference_account_scope_differs')
            self.check_tables(manifest, members)
            audit = manifest['audit']
            require(audit['status'] == audit['implementation']['status'] == 'passed'
                    and audit['implementation']['check_sha256'] == canonical_hash(manifest['identity']['implementation_check']),
                    'trend_reference_account_audit_differs')
            # The matched proof binds the full participation inputs apart from
            # the broader suite constraint hash. The separate verifier reruns it.
            audit['implementation']['check_sha256'] = canonical_hash(identity['implementation_check'])
            account_root = self.output / 'accounts'
            account_root.mkdir(exist_ok=True)
            with TemporaryDirectory(dir=account_root, prefix='.reference-', ignore_cleanup_errors=True) as staging:
                staged = Path(staging) / aid
                staged.mkdir()
                for name in members.keys() - {'manifest.json'}:
                    ref = members[name]
                    (staged / name).write_bytes(_checked_bytes(paths[ref['sha256']], ref))
                write_json(staged / 'manifest.json', {**manifest, 'identity': identity})
                evidence = self.output / ATTESTATION_FILE
                if not evidence.exists():
                    write_json(evidence, self.source[0], compact=True)
                staged.rename(account_root / aid)
            return origin
        except SOURCE_ERRORS as exc:
            logger.info('Trend reference %s/%s unavailable (%s)', row['role'], row['scenario'],
                        getattr(exc, 'code', type(exc).__name__))
            return None

    @staticmethod
    def check_tables(manifest, members):
        for ref in manifest['tables'].values():
            require(members.get(ref['file'], {}).get('sha256') == ref['sha256'],
                    'trend_reference_ledger_differs')

    def verify(self, row, input_sha256, origin, manifest):
        found = self._match(row, input_sha256)
        require(found is not None and found[0] == origin, 'trend_reference_origin_differs')
        self.check_tables(manifest, found[1])
        path = self.output / ATTESTATION_FILE
        require(path.resolve(strict=True) == path and parse_json(path.read_bytes()) == self.source[0],
                'trend_reference_attestation_differs')
