"""Verified signal IO, source adaptation and execution boundary.

Source loading uses continuity.execution.provider_dependencies. This module is
candidate-frozen, not an extension of the shared financial runtime. No account,
task, publication or installation is performed here.
"""
import ast
import hashlib
import inspect
import json
from pathlib import Path
import sys
from types import CodeType, FunctionType

import numpy as np
import pandas as pd


def _json_value(value):
    """Only JSON-native types can use the C encoder without losing type identity."""
    if type(value) in (str, int, float, bool, type(None)):
        return True
    if type(value) is list:
        return all(_json_value(item) for item in value)
    if type(value) is dict:
        return all(type(key) is str and _json_value(item) for key, item in value.items())
    return False


def fingerprint(value, *, raw_buffers=False, compact_json=False):
    """Content and structural identity, including index/column order and dtypes."""
    h = hashlib.sha256()
    encode = json.JSONEncoder(default=str, ensure_ascii=False, sort_keys=True).encode
    def visit(obj):
        if compact_json and isinstance(obj, (dict, list)) and _json_value(obj):
            h.update(b'json-v2:')
            h.update(encode(obj).encode())
        elif isinstance(obj, (pd.DataFrame, pd.Series, pd.Index)):
            h.update(type(obj).__name__.encode())
            try:
                if raw_buffers:
                    columns = [obj.iloc[:, i] for i in range(len(obj.columns))] if isinstance(obj, pd.DataFrame) else [obj]
                    for column in columns:
                        array = column.to_numpy()
                        h.update((array if array.flags.c_contiguous else array.tobytes()) if not array.dtype.hasobject else
                                 pd.util.hash_pandas_object(column, index=False).values.tobytes())
                else:
                    h.update(pd.util.hash_pandas_object(obj, index=True).values.tobytes())
            except TypeError:
                # Arrow list-valued provenance columns are legitimate immutable
                # inputs. Never hash ndarray object pointers or discard them.
                if isinstance(obj, pd.DataFrame):
                    for col in obj.columns:
                        visit(obj[col].tolist())
                else:
                    visit(obj.tolist())
            if isinstance(obj, pd.DataFrame):
                visit(obj.index); visit(obj.columns); visit([str(d) for d in obj.dtypes])
            elif isinstance(obj, pd.Series):
                visit(obj.index); visit(obj.name); visit(str(obj.dtype))
            else:
                visit(obj.names); visit(str(obj.dtype))
        elif isinstance(obj, np.ndarray):
            visit(str(obj.dtype)); visit(obj.shape)
            if obj.dtype.hasobject:
                visit(obj.tolist())
            else:
                h.update(obj if obj.flags.c_contiguous else obj.tobytes())
        elif isinstance(obj, dict):
            for key in sorted(obj):
                visit(key); visit(obj[key])
        elif isinstance(obj, (list, tuple)):
            h.update(type(obj).__name__.encode())
            for item in obj:
                visit(item)
        else:
            h.update(encode(obj).encode())
        h.update(b"\x00")
    visit(value)
    return h.hexdigest()


def input_fingerprint(values, *, version='buffers-v2'):
    """Versioned input bytes; every call recomputes values, with no mutable cache.

    v2 encodes JSON-native subtrees together. Tuples, non-string dictionary keys,
    arrays and pandas structures retain the typed recursive representation.
    Legacy output hashes and both earlier input formats remain reproducible.
    """
    if version not in ('legacy', 'buffers-v1', 'buffers-v2'):
        raise ValueError('unknown input fingerprint version')
    return ('' if version == 'legacy' else version+':') + fingerprint(
        values, raw_buffers=version != 'legacy', compact_json=version == 'buffers-v2')


def source_identity(*, shared_preparation=False):
    """Freeze all current signal source, including this IO boundary."""
    from quant_research_signals import aer, model, native, operators, pit, preparation, trend, equity, fire, sector, holdouts
    root = Path(model.__file__).parent
    result = {"quant_research_signals" + ("."+p.stem if p.stem != "__init__" else ""):
            hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob("*.py"))}
    import quant_research_signal_runtime
    from quant_research_signal_runtime import release, trend_deployed
    result.update({name: hashlib.sha256(Path(path).read_bytes()).hexdigest() for name, path in (
        ('quant_research_signal_runtime', quant_research_signal_runtime.__file__),
        ('quant_research_signal_runtime.adapter', __file__),
        ('quant_research_signal_runtime.release', release.__file__),
        ('quant_research_signal_runtime.trend_deployed', trend_deployed.__file__))})
    if shared_preparation:
        from quant_research.lanes import stocks, fsta
        from quant_research.adapters import market_inputs
        result.update({m.__name__: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
                       for m in (stocks, fsta, market_inputs)})
    return result


def verify_code(code_files, mechanism):
    """Check loaded bytes AND the transitive static import closure before dispatch.

    Trusted Python, not a hostile-code sandbox. Financial modules may not hide
    dynamic imports or IO in a declared pure module. The provider's own entrypoint
    SHA separately pins this verifier when loaded via the existing frozen API.
    """
    from quant_research_signals.model import require
    require(mechanism.__module__.startswith("quant_research_signals."), "unregistered mechanism module")
    required = {"quant_research_signals", "quant_research_signal_runtime", __name__, mechanism.__module__}
    # In provider_call this file has an entrypoint alias; verify it against its
    # canonical code_files key as well as the enclosing provider's SHA.
    required.discard(__name__)
    required.add("quant_research_signal_runtime.adapter")
    require(required <= set(code_files), "missing mechanism/adapter/package identity")
    for name, digest in code_files.items():
        shared = name in ('quant_research.lanes.stocks', 'quant_research.lanes.fsta',
                          'quant_research.adapters.market_inputs')
        runtime = name in ('quant_research_signal_runtime', 'quant_research_signal_runtime.adapter',
                           'quant_research_signal_runtime.release', 'quant_research_signal_runtime.trend_deployed')
        require(name == "quant_research_signals" or name.startswith("quant_research_signals.") or shared or runtime, "unknown signal module")
        module = sys.modules.get(name)
        if module is None and name.startswith('quant_research_signals.'):
            # source_identity inventories every package file. New files need
            # not be added to a second, hand-maintained import list. Verify the
            # declared local bytes before loading this trusted package member.
            from importlib import import_module
            from quant_research_signals import model
            member = name.removeprefix('quant_research_signals.')
            path = Path(model.__file__).parent/(member+'.py')
            require(member.isidentifier() and path.is_file()
                    and hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                    f'undeclared or changed signal dependency: {name}')
            module = import_module(name)
        if name == "quant_research_signal_runtime.adapter":
            path = Path(__file__)
        else:
            require(module is not None and getattr(module, "__file__", None), f"dependency not loaded: {name}")
            path = Path(module.__file__)
        source = path.read_bytes()
        require(hashlib.sha256(source).hexdigest() == digest, f"actual dependency differs: {name}")
        # File bytes alone cannot identify a module already imported before an
        # edit. Refuse stale in-memory functions instead of certifying new disk
        # bytes for old running code. Frozen loading can then restore old bytes.
        namespace = globals() if name == 'quant_research_signal_runtime.adapter' else vars(module)
        tree = ast.parse(source)
        compiled = compile(tree, str(path), 'exec', dont_inherit=True)
        expected = {code.co_name: code for code in compiled.co_consts if isinstance(code, CodeType)}
        for attr, value in namespace.items():
            if isinstance(value, FunctionType) and value.__module__ == namespace.get('__name__'):
                require(attr in expected and value.__code__ == expected[attr], f"loaded function differs from source: {name}.{attr}")
        for node in ast.walk(tree):
            imports = ([a.name for a in node.names] if isinstance(node, ast.Import) else
                       [node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
            if isinstance(node, ast.ImportFrom) and node.module in ('quant_research_signals', 'quant_research_signal_runtime'):
                imports += [node.module+'.'+alias.name for alias in node.names]
            for target in imports:
                if target.startswith(("quant_research_signals", "quant_research_signal_runtime")):
                    require(target in code_files, f"unreported transitive dependency: {target}")
                if not runtime and not shared:
                    require(not target.startswith(("quant_research.", "quant_research_signal_runtime", "tools", "importlib", "subprocess", "os", "pathlib")),
                            f"pure calculation imports IO/runtime: {target}")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                require(runtime or shared or node.func.id not in ("open", "eval", "exec", "__import__"),
                        "dynamic import or side effect in pure computation")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and not runtime and not shared:
                require(node.func.attr not in ('read_parquet', 'read_csv', 'read_json', 'read_bytes', 'read_text',
                                               'write_text', 'write_bytes', 'to_parquet', 'connect'),
                        'pure calculation performs IO')
    require(inspect.getsourcefile(mechanism) == sys.modules[mechanism.__module__].__file__, "mechanism origin differs")


def specification_identity(view, *, shared_preparation=False):
    """Bind current bytes, decoded values and environment for a new frozen spec.

    Call once per admitted view when constructing a batch. This is not a pass
    certificate: build_signals still checks every binding and detects mutation.
    Research definition, clock, roles and limitations remain explicit choices.
    """
    from quant_research.continuity.contracts import environment_identity
    return {'input_hashes': {**{name: ref['sha256'] for name, ref in view.references.items()},
                             'prepared_values': input_fingerprint(view.values)},
            'code_files': source_identity(shared_preparation=shared_preparation),
            'environment': environment_identity()}


def build_signal(spec, admitted_input_view):
    """The single-definition API uses the same mandatory boundary as a batch."""
    return build_signals((spec,), admitted_input_view)[0]


_ONCE = {}
_ONCE_LIMIT = 64


def _declaration(spec):
    from dataclasses import asdict
    body = asdict(spec)
    for key in ('mechanism', 'preparation'):
        function = getattr(spec, key)
        body[key] = function.__module__+'.'+function.__qualname__ if function else None
    return body


def build_signal_once(spec, admitted_input_view):
    """build_signal computed once per process for one exact spec on exactly the same admitted inputs (EP-2).

    One trial's worker process prepares every role for compute and again for evaluate. Every
    call still runs the full boundary before any reuse: environment, input bytes and SHA,
    the decoded-input fingerprint, the spec and the loaded code closure. Only the complete
    spec declaration, the input references, the current input fingerprint and the
    environment form the key, never an object, name or path alone; a hit returns a deep
    copy of the bundle the verified computation produced, never the cached objects.
    """
    return build_signals_once((spec,), admitted_input_view)[0]


def build_signals_once(specs, admitted_input_view):
    """Verify every role, then share preparation for all uncached declarations."""
    import copy
    from quant_research.core.experiment import canonical_hash
    specs = tuple(specs)
    environment, value_hashes, versions = _verify_batch(specs, admitted_input_view)
    keys = [canonical_hash({'declaration': _declaration(spec), 'references': admitted_input_view.references,
                            'values': value_hashes[version], 'environment': environment})
            for spec, version in zip(specs, versions)]
    bundles = {key: _ONCE[key] for key in keys if key in _ONCE}
    missing = {key: spec for key, spec in zip(keys, specs) if key not in bundles}
    if missing:
        computed = _compute_batch(tuple(missing.values()), admitted_input_view, value_hashes)
        for key, bundle in zip(missing, computed):
            if len(_ONCE) >= _ONCE_LIMIT:
                _ONCE.pop(next(iter(_ONCE)))
            _ONCE[key] = copy.deepcopy(bundle)
            bundles[key] = bundle
    return tuple(copy.deepcopy(bundles[key]) for key in keys)


def build_signals(specs, admitted_input_view):
    """Compose definitions sharing ONE admitted immutable view.

    Verify all specs before computation, share only input/code validation, and
    verify input immutability before returning any bundle. No cross-run cache,
    account reuse, candidate selection or return-based filtering is involved.
    """
    specs = tuple(specs)
    value_hashes = _verify_batch(specs, admitted_input_view)[1]
    return _compute_batch(specs, admitted_input_view, value_hashes)


def _verify_batch(specs, admitted_input_view):
    """The boundary every computation passes first: inputs, specs and loaded code."""
    from quant_research_signals.model import require
    from quant_research.continuity.contracts import verify_ref, environment_identity
    require(bool(specs), 'empty signal batch')
    environment = environment_identity()
    versions = [spec.input_hashes.get('prepared_values', '').partition(':')[0]
                if ':' in spec.input_hashes.get('prepared_values', '') else 'legacy' for spec in specs]
    value_hashes = {version: input_fingerprint(admitted_input_view.values, version=version)
                    for version in set(versions)}
    refs = admitted_input_view.references
    for ref in refs.values():
        path = verify_ref(ref, Path.cwd())
        require('bytes' in ref and path.stat().st_size == ref['bytes'], 'input byte size differs/missing')
    verified = set()
    for spec, version in zip(specs, versions):
        _validate_spec(spec, admitted_input_view, environment, value_hashes[version])
        identity = fingerprint(spec.code_files)
        if identity not in verified:
            verify_code(spec.code_files, spec.mechanism)
            verified.add(identity)
        else:
            require(spec.mechanism.__module__ in spec.code_files, 'missing mechanism identity')
            module = sys.modules.get(spec.mechanism.__module__)
            require(module is not None and getattr(module, spec.mechanism.__name__, None) is spec.mechanism,
                    'mechanism is not the verified module function')
    return environment, value_hashes, versions


def _compute_batch(specs, admitted_input_view, value_hashes):
    from quant_research_signals.model import require
    prepared, prepared_hashes = {}, {}
    bundles = []
    for spec in specs:
        values = admitted_input_view.values
        if spec.preparation is not None:
            key = fingerprint([spec.preparation.__module__, spec.preparation.__qualname__,
                               spec.preparation_parameters])
            if key not in prepared:
                prepared[key] = spec.preparation(values, **spec.preparation_parameters)
                prepared_hashes[key] = input_fingerprint(prepared[key])
            values = prepared[key]
        bundles.append(_calculate(spec, admitted_input_view, values))
    for key, values in prepared.items():
        require(input_fingerprint(values) == prepared_hashes[key], 'mechanism mutated shared preparation')
    for version, value_hash in value_hashes.items():
        require(input_fingerprint(admitted_input_view.values, version=version) == value_hash, 'mechanism mutated shared input')
    return tuple(bundles)


def _validate_spec(spec, admitted_input_view, environment, value_hash):
    from quant_research_signals.model import require
    require(spec.schema == 1, "unknown signal schema")
    require(spec.capability == 'weights', "policy_inputs require the existing stateful admission and per-account lifecycle")
    require(spec.definition and spec.clock and spec.roles, "definition/clock/roles required")
    definition = spec.definition.get('experiment', spec.definition)
    require({'item_id', 'lane', 'hypothesis', 'formula', 'formula_key', 'comparison'} <= set(definition), "incomplete original definition")
    require(spec.environment == environment, "frozen signal environment changed/missing")
    require({"timezone", "information_cutoff", "execution"} <= set(spec.clock), "incomplete decision clock")
    require(len(set(spec.roles)) == len(spec.roles), "duplicate roles")
    inspect.signature(spec.mechanism).bind(admitted_input_view.values, **spec.parameters)
    if spec.preparation is not None:
        from quant_research_signals import preparation
        function = spec.preparation
        require(function not in (preparation.sector_turnover, preparation.sector_panels),
                'sector turnover requires the shared membership validation')
        require(not (function is preparation.trend_prices and
                     'session_absorption' in spec.preparation_parameters.get('features', ())),
                'session absorption requires admitted account and source validation')
        require(function.__module__ in spec.code_files, 'missing preparation identity')
        module = sys.modules.get(function.__module__)
        require(module is not None and getattr(module, function.__name__, None) is function,
                'preparation is not the verified module function')
        inspect.signature(function).bind(admitted_input_view.values, **spec.preparation_parameters)
        if spec.preparation_parameters.get('report_ties') == 'frozen_pandas_order' or function in (prepare_fire_incremental, prepare_fire_financials):
            require(any('same-day fiscal tie' in text for text in spec.limitations), 'historical fiscal tie limitation omitted')
        if function in (prepare_stock_inputs, prepare_fire_incremental, prepare_fire_financials,
                        prepare_sector_inputs, prepare_sector_turnover, prepare_sector_market):
            require({'quant_research.lanes.stocks', 'quant_research.lanes.fsta'} <= set(spec.code_files),
                    'shared preparation source identity missing')
        if function is prepare_fire_financials:
            require('quant_research.adapters.market_inputs' in spec.code_files, 'paid action normalization identity missing')
    else:
        require(not spec.preparation_parameters, 'preparation parameters without a preparation')
    refs = admitted_input_view.references
    if spec.preparation is prepare_trend_session:
        from quant_research.core.experiment import canonical_hash
        require({'request', 'admission', 'runtime', 'quotes', 'events', 'calendar', 'event_proofs'} <= set(refs),
                'trend admission references missing')
        values = admitted_input_view.values
        request, gate, runtime = values['request'], values['admission'], values['runtime']
        require(gate['runtime_ref']['sha256'] == refs['runtime']['sha256'] and
                all(runtime['sources'][key]['sha256'] == refs[key]['sha256']
                    for key in ('quotes', 'events', 'calendar', 'event_proofs')),
                'trend input lineage differs')
        providers = [request['trial']['candidate'], *request['trial']['controls'].values()]
        params = spec.parameters
        require(any(canonical_hash(p['config']) == params.get('policy_config_sha256') and
                    p['config'].get('arm') == params.get('arm') and
                    p['config']['admission_ref']['sha256'] == refs['admission']['sha256'] == params.get('source_gate_sha256')
                    for p in providers), 'trend policy config or admission identity differs')
    if spec.preparation is prepare_trend_inputs:
        require({'admission', 'runtime', 'quotes', 'events', 'calendar', 'event_proofs'} <= set(refs) and
                'request' not in refs, 'trend admission references missing')
        values = admitted_input_view.values
        gate, runtime = values['admission'], values['runtime']
        require(gate['runtime_ref']['sha256'] == refs['runtime']['sha256'] and
                all(runtime['sources'][key]['sha256'] == refs[key]['sha256']
                    for key in ('quotes', 'events', 'calendar', 'event_proofs')),
                'trend input lineage differs')
        require(spec.parameters.get('source_gate_sha256') == refs['admission']['sha256'],
                'trend admission identity differs')
    require(set(spec.input_hashes) == {*refs, "prepared_values"}, "input declaration differs")
    for key, ref in refs.items():
        require(ref["sha256"] == spec.input_hashes[key], "input reference differs")
    require(value_hash == spec.input_hashes["prepared_values"], "prepared input changed")
    require(set(admitted_input_view.limitations) <= set(spec.limitations), "source limitation omitted")


def _calculate(spec, admitted_input_view, values=None):
    from quant_research_signals.model import SignalBundle, require
    values = admitted_input_view.values if values is None else values
    result = spec.mechanism(values, **spec.parameters)
    require(set(result.targets) == set(result.receipts) == set(spec.roles), "role/output mismatch")
    require(set(result.role_implementation) <= set(spec.roles) and
            all(value is None or isinstance(value, dict) for value in result.role_implementation.values()),
            'role implementation declaration differs from output roles')
    require(result.decisions.is_unique and result.decisions.is_monotonic_increasing, "invalid decisions")
    if not len(result.decisions):
        require(spec.allow_empty_decisions, 'no decisions; undeclared empty policy')
        require(all(not f.empty and 'formation_date' not in f and (f.to_numpy() == 0).all()
                    for f in result.targets.values()), 'empty decisions require a complete all-cash target calendar')
        require(all(not f.empty and 'formation_date' in f for f in result.receipts.values()),
                'empty decisions require observed formation receipts')
    for frame in result.targets.values():
        if 'formation_date' in frame:
            require({'ts_code', 'target_weight'} <= set(frame), "incomplete long target")
            require(not frame.duplicated(['formation_date', 'ts_code']).any(), "duplicate target")
            weights = frame.target_weight.to_numpy(dtype=float)
            require(pd.DatetimeIndex(frame.formation_date.unique()).isin(result.decisions).all(), "unscheduled target")
        else:
            require(frame.index.is_unique and frame.columns.is_unique, "duplicate target axes")
            require(result.decisions.isin(frame.index).all(), "decision outside target calendar")
            weights = frame.to_numpy(dtype=float)
        require(np.isfinite(weights).all() and (weights >= 0).all(), "nonfinite or short weight")
    receipts = {role: frame.copy() for role, frame in result.receipts.items()}
    targets = dict(result.targets)
    if "output_columns" in values:
        columns = values["output_columns"]
        require(len(set(columns)) == len(columns), "duplicate admitted output carrier")
        for role, frame in targets.items():
            require(set(frame.columns) <= set(columns), "target leaves admitted carrier union")
            targets[role] = frame.reindex(columns=columns, fill_value=0.).rename_axis("formation_date")
    # Explicit legacy serializer metadata, bound as prepared input. It must never
    # silently replace a calculated source/eligibility fact.
    for role, columns in values.get("receipt_columns", {}).items():
        require(role in receipts, "metadata for unknown role")
        for name, value in columns.items():
            require(name not in receipts[role], "metadata would overwrite calculated receipt")
            receipts[role][name] = value
    explanation = dict(result.explanation)
    explanation["diagnostics"] = diagnostics(targets, result.decisions,
                                             values.get('reference_base', values.get('base')))
    return SignalBundle(targets, result.decisions, receipts, result.implementation,
                        explanation, {"definition": spec.definition, "code_files": spec.code_files,
                                      "input_hashes": spec.input_hashes, "clock": spec.clock,
                                      "executed_mechanism": spec.mechanism.__module__+'.'+spec.mechanism.__qualname__,
                                      "executed_parameters": dict(spec.parameters),
                                      "executed_preparation": (spec.preparation.__module__+'.'+spec.preparation.__qualname__
                                                               if spec.preparation is not None else None),
                                      "preparation_parameters": dict(spec.preparation_parameters),
                                      "environment": spec.environment, "capability": spec.capability,
                                      "allow_empty_decisions": spec.allow_empty_decisions,
                                      "limitations": spec.limitations}, result.details, result.role_implementation)


def legacy_output(bundle, role):
    """Copy one role into the existing runner's targets/details contract.

    The caller retains the original adapter, capital, clock and full audit. The
    runner's current account identity binds BOTH targets and formation receipt;
    diagnostics fingerprints must never replace that identity.
    """
    from quant_research_signals.model import require
    require(role in bundle.targets and role in bundle.receipts, 'unknown bundle role')
    details = {'decisions': bundle.decisions.copy(), 'receipt': bundle.receipts[role].copy()}
    extra = bundle.details.get(role, {})
    require(not {'decisions', 'receipt', 'implementation'} & set(extra), 'extra detail overwrites financial contract')
    details.update({k: v.copy() if hasattr(v, 'copy') else v for k, v in extra.items()})
    implementation = bundle.role_implementation.get(role, bundle.implementation)
    if implementation:
        details['implementation'] = dict(implementation)
    return bundle.targets[role].copy(), details


def read_inputs(references, formats, limitations):
    """Decode verified admitted files, with no strategy/provider execution.

    Formats contain only a reader name, date columns and an optional index/JSON
    key. Financial transforms belong in the frozen pure preparation function.
    The format declaration is retained in values, hence bound by SignalSpec.
    """
    from quant_research_signals.model import AdmittedInput, require
    from quant_research.continuity.contracts import verify_ref
    require(set(references) == set(formats), 'input reader declaration differs')
    values = {}
    for name, ref in references.items():
        path = verify_ref(ref, Path.cwd())
        require(path.stat().st_size == ref.get('bytes'), 'input byte size differs/missing')
        config = formats[name]
        require(set(config) <= {'format', 'dates', 'index', 'key'}, 'unknown input reader option')
        if config['format'] == 'parquet':
            value = pd.read_parquet(path)
            for col in config.get('dates', ()):
                value[col] = pd.to_datetime(value[col])
            if config.get('index'):
                value = value.set_index(config['index'])
        elif config['format'] == 'json':
            value = json.loads(path.read_bytes())
            if 'key' in config:
                value = value[config['key']]
        else:
            raise ValueError('unsupported admitted input format')
        values[name] = value
    values['_input_formats'] = formats
    return AdmittedInput(values, references, tuple(limitations))


def prepare_stock_inputs(values, *, mode, decisions=(), report_ties='newest_fiscal'):
    """Reuse admitted src financial readers; never construct an account/provider."""
    from types import SimpleNamespace
    from quant_research.lanes import stocks
    from quant_research_signals import preparation
    from quant_research_signals.model import require
    snapshot = SimpleNamespace(table=lambda name: values[name].copy())
    require(mode in ('fire', 'annual_pairs', 'annual_levels', 'working_capital'), 'unknown financial preparation')
    fields = {'balance_detail': ['total_assets', 'intan_assets'],
              'income_detail': ['revenue', 'total_revenue', 'oper_cost'], 'income': ['n_income'],
              'cashflow': ['n_cashflow_act', 'c_pay_acq_const_fiolta'], 'indicator': ['debt_to_assets']}
    if mode == 'annual_levels':
        fields = {'balance_detail': ['total_assets', 'intan_assets', 'accounts_receiv', 'contract_liab', 'adv_receipts'],
                  'income_detail': ['revenue', 'total_revenue'], 'income': ['n_income'],
                  'cashflow': ['n_cashflow_act', 'c_pay_acq_const_fiolta']}
    elif mode == 'working_capital':
        fields = {'balance_detail': ['total_assets', 'accounts_receiv', 'inventories', 'contract_liab',
                                     'adv_receipts', 'acct_payable', 'accounts_pay', 'fix_assets', 'cip'],
                  'income_detail': ['revenue', 'total_revenue', 'operate_profit', 'n_income_attr_p', 'rd_exp'],
                  'income': ['n_income']}
    elif mode == 'fire':
        fields = {'balance_detail': ['total_assets', 'accounts_receiv', 'inventories', 'contract_liab', 'adv_receipts',
                    'notes_payable', 'acct_payable', 'accounts_pay', 'fix_assets', 'cip', 'intan_assets'],
                  'income_detail': ['revenue', 'total_revenue', 'operate_profit', 'n_income_attr_p', 'oper_cost', 'total_cogs', 'rd_exp'],
                  'income': ['n_income'], 'cashflow': ['n_cashflow_act', 'c_pay_acq_const_fiolta'],
                  'indicator': ['debt_to_assets'], 'eps_supplement': ['profit_dedt']}
    reports = None
    for name, names in fields.items():
        table = stocks.annual_source(snapshot, name, names)
        reports = table if reports is None else reports.merge(table, on=['ts_code', 'end_date'], how='outer', validate='one_to_one')
    if mode == 'fire':
        calendar = pd.DatetimeIndex(sorted(pd.to_datetime(values['quotes'].trade_date).unique()))
        return {'features': preparation.financial_report_grid(reports, values['formation_features'], calendar, report_ties=report_ties)}
    # Calendar-only modes still validate every date/security pair, without
    # duplicating price and provenance columns that the preparation never uses.
    quote_fields = ['trade_date', 'ts_code'] + (['close', 'pre_close', 'open'] if mode == 'annual_levels' else [])
    quote_frames = [values['quotes'][quote_fields]]
    if 'quote_supplement' in values:
        quote_frames.append(values['quote_supplement'][quote_fields])
    quotes = pd.concat(quote_frames, ignore_index=True)
    quotes.trade_date = pd.to_datetime(quotes.trade_date)
    require(not quotes.duplicated(['trade_date', 'ts_code']).any(), 'overlapping quote snapshots')
    calendar = pd.DatetimeIndex(sorted(quotes.trade_date.unique()))
    frame = preparation.annual_report_grid(reports, values['formation_features'], calendar,
                                           pd.DatetimeIndex(decisions), paired=mode in ('annual_pairs', 'working_capital'))
    result = {'features': frame}
    if mode == 'annual_levels':
        codes = sorted(quotes.ts_code.unique())
        for field in ('close', 'pre_close', 'open'):
            result[field] = quotes.pivot(index='trade_date', columns='ts_code', values=field).reindex(index=calendar, columns=codes).astype(float)
    return result


def prepare_sector_inputs(values):
    """Existing src Base feature semantics plus shared, causal price panels."""
    from types import SimpleNamespace
    from quant_research.lanes import fsta
    panels = prepare_sector_market(values, price_fields=('close', 'opening'), basic_fields=('dv_ttm',),
                                   sources=('financial_indicator',))
    base = panels['base']
    snapshot = SimpleNamespace(table=lambda name: values[name].copy())
    features = fsta.build_features(snapshot, base)
    close, opening = panels['close'], panels['opening']
    from quant_research_signals.preparation import sector_price_statistics
    statistics = sector_price_statistics(panels, values['raw_daily'])
    return {'features': features['formation_features'], 'base': base, 'financial_targets': values['financial_targets'],
            'close': close, 'opening': opening, 'returns': statistics['returns'], 'residual': statistics['residual'],
            'amount': statistics['amount'],
            'dividend': panels['dv_ttm'], 'financial': panels['financial_indicator']}


def prepare_fire_incremental(values, *, start, end):
    """FIRE57's same-fiscal old balance and income sources, on the original grid."""
    from types import SimpleNamespace
    from quant_research.lanes import stocks
    from quant_research_signals.model import require
    frame = prepare_stock_inputs(values, mode='fire', report_ties='frozen_pandas_order')['features']
    snapshot = SimpleNamespace(table=lambda name: values[name].copy())
    for table, fields, prefix in (
        ('balance_detail', ['total_assets'], 'prior_balance'),
        ('income_detail', ['revenue', 'total_revenue', 'operate_profit', 'oper_cost'], 'prior57_income_detail'),
    ):
        previous = stocks.annual_source(snapshot, table, fields).copy()
        previous.end_date = previous.end_date + pd.DateOffset(years=1)
        previous = previous.rename(columns={table+'_visible': prefix+'_visible',
                                             **{field: prefix+'_'+field for field in fields}})
        frame = frame.merge(previous, on=['ts_code', 'end_date'], how='left', validate='many_to_one')
    require(pd.Timestamp(start) <= pd.Timestamp(end), 'invalid FIRE formation window')
    frame = frame[frame.formation_date.between(start, end)].copy().reset_index(drop=True)
    require(not frame.duplicated(['ts_code', 'formation_date']).any(), 'duplicate original formation source')
    return {'features': frame, 'start': start, 'end': end}


def prepare_fire_financials(values, *, start, end, paid=False):
    """Adjacent fiscal sources and optional real paid/share events; no account."""
    from types import SimpleNamespace
    from quant_research.lanes import stocks
    from quant_research.adapters.market_inputs import stock_actions
    from quant_research_signals.fire import paid_yield
    result = prepare_fire_incremental(values, start=start, end=end)
    frame = result['features']
    snapshot = SimpleNamespace(table=lambda name: values[name].copy())
    for table, fields, prefix in (
        ('balance_detail', ['fix_assets'], 'prior_balance'),
        ('balance_detail', ['contract_liab', 'adv_receipts'], 'prior57_balance_detail'),
        ('cashflow', ['n_cashflow_act', 'c_pay_acq_const_fiolta'], 'prior_cash'),
        ('indicator', ['roe', 'bps'], 'prior57_indicator'),
    ):
        current = stocks.annual_source(snapshot, table, fields)
        missing = [field for field in fields if field not in frame]
        if missing:
            frame = frame.merge(current[['ts_code', 'end_date', *missing]], on=['ts_code', 'end_date'],
                                how='left', validate='many_to_one')
        current = current.copy()
        current.end_date += pd.DateOffset(years=1)
        renamed = current.rename(columns={table+'_visible': prefix+'_visible',
                                          **{field: prefix+'_'+field for field in fields}})
        # prior_balance visibility is already bound by the asset preparation.
        columns = ['ts_code', 'end_date', *[c for c in renamed if c not in frame]]
        frame = frame.merge(renamed[columns], on=['ts_code', 'end_date'], how='left', validate='many_to_one')
    extra = values['formation_features'][['ts_code', 'formation_date', 'momentum', 'pb']].copy()
    extra.formation_date = pd.to_datetime(extra.formation_date)
    frame = frame.merge(extra, on=['ts_code', 'formation_date'], how='left', validate='one_to_one')
    if paid:
        q = pd.concat([values['quotes'], values['quote_supplement']], ignore_index=True)
        calendar = pd.DatetimeIndex(sorted(pd.to_datetime(q.trade_date).unique()))
        events, _ = stock_actions(values['dividend'], calendar, set(q.ts_code))
        native = values['fire_market']
        missing = set(q.ts_code)-set(native['codes'])
        actions = pd.DataFrame([*native['actions'], *[e for e in events if e['ts_code'] in missing]])
        actions = actions.drop_duplicates('event_id').copy()
        for name in ('record_date', 'pay_date', 'share_available_date'):
            actions[name] = pd.to_datetime(actions[name], errors='coerce')
        frame['paid_yield_1y'] = paid_yield(frame, actions, start=start, end=end)
        valid = (frame.formation_date-frame.end_date).dt.days.between(0, 550) & frame.available_at.le(frame.formation_date)
        frame['paid_yield_1y'] = frame.paid_yield_1y.where(valid)
        price_pool = valid & frame.paid_yield_1y.gt(0) & frame.momentum.notna()
        frame['paid_price_common'] = frame.paid_yield_1y.where(price_pool)
        frame['momentum_price_common'] = frame.momentum.where(price_pool)
        result['actions'] = actions
    result['features'] = frame
    return result


def prepare_sector_turnover(values):
    """Apply the shared historical membership check to the prepared axes."""
    return prepare_sector_market(values, basic_fields=('turnover',))


def prepare_sector_market(values, *, price_fields=('close',), basic_fields=(), sources=()):
    """Shared membership admission is inseparable from sector panel preparation."""
    from quant_research.lanes.fsta import membership_map
    from quant_research_signals.preparation import sector_panels
    result = sector_panels(values, price_fields=price_fields, basic_fields=basic_fields, sources=sources)
    result['sectors'] = membership_map(values['memberships'], result['close'].index, result['close'].columns)
    return result


def prepare_sector_prices(values):
    """Price/volume research shares admitted panels without computing filings."""
    from quant_research_signals.preparation import sector_price_statistics
    panels = prepare_sector_market(values, price_fields=('close', 'opening', 'high', 'low'))
    return {**panels, **sector_price_statistics(panels, values['raw_daily'])}


def prepare_trend_session(values, *, symbols):
    """Validate the original admitted trend account metadata, then prepare panels."""
    from quant_research_signals.model import require
    from quant_research_signals.preparation import trend_prices
    request, gate = values['request'], values['admission']
    providers = [request['trial']['candidate'], *request['trial']['controls'].values()]
    for provider in providers:
        config = provider['config']
        require(config.get('mode', 'native') == 'weights', 'trend account is not a weights policy')
        require(config['account_code_ref'] in gate['account_code_refs'], 'trend account code was not admitted')
        require(config['symbols'] == list(symbols), 'trend role universe differs')
    # The historical bridge read this event input even though the pure signal
    # does not act on fills or corporate actions.
    require(isinstance(values['events'], list) and all('symbol' in row for row in values['events']),
            'trend event source differs')
    return trend_prices(values, symbols=symbols, features=('session_absorption',))


def prepare_trend_inputs(values, *, symbols, assets, window, initial_cash, features=(), component_config=None):
    """Admitted trend sources with the frozen scope; a new definition needs no trial request.

    The scope (admitted assets, window, capital) is frozen with the definition, and
    the shared trend_prices checks it against the source/execution admission.
    """
    from quant_research_signals.model import require
    from quant_research_signals.preparation import trend_prices
    require(isinstance(values['events'], list) and all('symbol' in row for row in values['events']),
            'trend event source differs')
    scope = {'constraints': {'assets': list(assets)}, 'execution': {'initial_cash': initial_cash},
             'window': dict(window)}
    result = trend_prices({**values, 'request': scope}, symbols=symbols, features=tuple(features))
    if component_config is not None:
        from quant_research_signal_runtime.trend_deployed import prepare_market, effective_config
        from quant_research_signals.trend import component_inputs
        config = effective_config(component_config)
        quotes = values['quotes'].loc[values['quotes'].source_admitted]
        frames = prepare_market(quotes, list(symbols)).frames
        result.update(component_inputs(frames, sessions=result['sessions'], component_config=config,
                                       symbols=list(symbols)))
    return result


def diagnostics(targets, decisions, base=None):
    """Facts only; warnings never authorize/skip an account or claim turnover."""
    result = {}
    if base is not None and 'formation_date' in base:
        base = base.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0.)
    for role, target in targets.items():
        if "formation_date" in target:
            selected = target[target.formation_date.isin(decisions)]
            weights = selected.pivot(index="formation_date", columns="ts_code", values="target_weight").fillna(0.)
        else:
            weights = target.reindex(decisions)
        changed = weights.ne(weights.shift()).any(axis=1)
        if len(changed):
            changed.iloc[0] = False
        result[role] = {"formation_count": len(decisions), "target_change_count": int(changed.sum()),
                        "fingerprint": fingerprint(weights), "actual_turnover": None,
                        "base_difference_count": None, "base_comparison": 'not provided or calendar incomplete',
                        "warning": "no target change" if not changed.any() else None}
        if base is not None and decisions.isin(base.index).all():
            left, right = weights.align(base.loc[decisions], join='outer', axis=1, fill_value=0.)
            result[role]['base_difference_count'] = int(left.ne(right).any(axis=1).sum())
            result[role]['base_comparison'] = 'exact formation weights; not realised returns or turnover'
    return result
