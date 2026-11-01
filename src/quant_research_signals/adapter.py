"""Verified public boundary; IO is kept out of the calculation modules.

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


def fingerprint(value):
    """Content and structural identity, including index/column order and dtypes."""
    h = hashlib.sha256()
    def visit(obj):
        if isinstance(obj, (pd.DataFrame, pd.Series, pd.Index)):
            h.update(type(obj).__name__.encode())
            try:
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
                h.update(obj.tobytes())
        elif isinstance(obj, dict):
            for key in sorted(obj):
                visit(key); visit(obj[key])
        elif isinstance(obj, (list, tuple)):
            h.update(type(obj).__name__.encode())
            for item in obj:
                visit(item)
        else:
            h.update(json.dumps(obj, default=str, ensure_ascii=False, sort_keys=True).encode())
        h.update(b"\x00")
    visit(value)
    return h.hexdigest()


def source_identity(*, shared_preparation=False):
    """Freeze all current signal source, including this IO boundary."""
    from quant_research_signals import aer, model, native, operators, pit, preparation, trend, equity, fire, sector, holdouts
    root = Path(__file__).parent
    result = {"quant_research_signals" + ("."+p.stem if p.stem != "__init__" else ""):
            hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob("*.py"))}
    if shared_preparation:
        from quant_research.lanes import stocks, fsta
        result.update({m.__name__: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
                       for m in (stocks, fsta)})
    return result


def verify_code(code_files, mechanism):
    """Check loaded bytes AND the transitive static import closure before dispatch.

    Trusted Python, not a hostile-code sandbox. Financial modules may not hide
    dynamic imports or IO in a declared pure module. The provider's own entrypoint
    SHA separately pins this verifier when loaded via the existing frozen API.
    """
    from quant_research_signals.model import require
    require(mechanism.__module__.startswith("quant_research_signals."), "unregistered mechanism module")
    required = {"quant_research_signals", __name__, mechanism.__module__}
    # In provider_call this file has an entrypoint alias; verify it against its
    # canonical code_files key as well as the enclosing provider's SHA.
    required.discard(__name__)
    required.add("quant_research_signals.adapter")
    require(required <= set(code_files), "missing mechanism/adapter/package identity")
    for name, digest in code_files.items():
        shared = name in ('quant_research.lanes.stocks', 'quant_research.lanes.fsta')
        require(name == "quant_research_signals" or name.startswith("quant_research_signals.") or shared, "unknown signal module")
        module = sys.modules.get(name)
        if name == "quant_research_signals.adapter":
            path = Path(__file__)
        else:
            require(module is not None and getattr(module, "__file__", None), f"dependency not loaded: {name}")
            path = Path(module.__file__)
        source = path.read_bytes()
        require(hashlib.sha256(source).hexdigest() == digest, f"actual dependency differs: {name}")
        # File bytes alone cannot identify a module already imported before an
        # edit. Refuse stale in-memory functions instead of certifying new disk
        # bytes for old running code. Frozen loading can then restore old bytes.
        namespace = globals() if name == 'quant_research_signals.adapter' else vars(module)
        compiled = compile(source, str(path), 'exec', dont_inherit=True)
        expected = {code.co_name: code for code in compiled.co_consts if isinstance(code, CodeType)}
        for attr, value in namespace.items():
            if isinstance(value, FunctionType) and value.__module__ == namespace.get('__name__'):
                require(attr in expected and value.__code__ == expected[attr], f"loaded function differs from source: {name}.{attr}")
        for node in ast.walk(ast.parse(source)):
            imports = ([a.name for a in node.names] if isinstance(node, ast.Import) else
                       [node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
            if isinstance(node, ast.ImportFrom) and node.module == 'quant_research_signals':
                imports += [node.module+'.'+alias.name for alias in node.names]
            for target in imports:
                if target.startswith("quant_research_signals"):
                    require(target in code_files, f"unreported transitive dependency: {target}")
                if name != "quant_research_signals.adapter" and not shared:
                    require(not target.startswith(("quant_research.", "tools", "importlib", "subprocess", "os", "pathlib")),
                            f"pure calculation imports IO/runtime: {target}")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                require(name == "quant_research_signals.adapter" or shared or node.func.id not in ("open", "eval", "exec", "__import__"),
                        "dynamic import or side effect in pure computation")
    require(inspect.getsourcefile(mechanism) == sys.modules[mechanism.__module__].__file__, "mechanism origin differs")


def build_signal(spec, admitted_input_view):
    """The single-definition API uses the same mandatory boundary as a batch."""
    return build_signals((spec,), admitted_input_view)[0]


def build_signals(specs, admitted_input_view):
    """Compose definitions sharing ONE admitted immutable view.

    Verify all specs before computation, share only input/code validation, and
    verify input immutability before returning any bundle. No cross-run cache,
    account reuse, candidate selection or return-based filtering is involved.
    """
    from quant_research_signals.model import require
    from quant_research.continuity.contracts import verify_ref, environment_identity
    specs = tuple(specs)
    require(bool(specs), 'empty signal batch')
    environment = environment_identity()
    value_hash = fingerprint(admitted_input_view.values)
    refs = admitted_input_view.references
    for ref in refs.values():
        path = verify_ref(ref, Path.cwd())
        require('bytes' in ref and path.stat().st_size == ref['bytes'], 'input byte size differs/missing')
    verified = set()
    for spec in specs:
        _validate_spec(spec, admitted_input_view, environment, value_hash)
        identity = fingerprint(spec.code_files)
        if identity not in verified:
            verify_code(spec.code_files, spec.mechanism)
            verified.add(identity)
        else:
            require(spec.mechanism.__module__ in spec.code_files, 'missing mechanism identity')
            module = sys.modules.get(spec.mechanism.__module__)
            require(module is not None and getattr(module, spec.mechanism.__name__, None) is spec.mechanism,
                    'mechanism is not the verified module function')
    prepared, prepared_hashes = {}, {}
    bundles = []
    for spec in specs:
        values = admitted_input_view.values
        if spec.preparation is not None:
            key = fingerprint([spec.preparation.__module__, spec.preparation.__qualname__,
                               spec.preparation_parameters])
            if key not in prepared:
                prepared[key] = spec.preparation(values, **spec.preparation_parameters)
                prepared_hashes[key] = fingerprint(prepared[key])
            values = prepared[key]
        bundles.append(_calculate(spec, admitted_input_view, values))
    for key, values in prepared.items():
        require(fingerprint(values) == prepared_hashes[key], 'mechanism mutated shared preparation')
    require(fingerprint(admitted_input_view.values) == value_hash, 'mechanism mutated shared input')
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
        function = spec.preparation
        require(function.__module__ in spec.code_files, 'missing preparation identity')
        module = sys.modules.get(function.__module__)
        require(module is not None and getattr(module, function.__name__, None) is function,
                'preparation is not the verified module function')
        inspect.signature(function).bind(admitted_input_view.values, **spec.preparation_parameters)
        if spec.preparation_parameters.get('report_ties') == 'frozen_pandas_order':
            require(any('same-day fiscal tie' in text for text in spec.limitations), 'historical fiscal tie limitation omitted')
        if function in (prepare_stock_inputs, prepare_sector_inputs):
            require({'quant_research.lanes.stocks', 'quant_research.lanes.fsta'} <= set(spec.code_files),
                    'shared preparation source identity missing')
    else:
        require(not spec.preparation_parameters, 'preparation parameters without a preparation')
    refs = admitted_input_view.references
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
                                      "limitations": spec.limitations}, result.details)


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
    if bundle.implementation:
        details['implementation'] = dict(bundle.implementation)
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
    require(mode in ('fire', 'annual_pairs', 'annual_levels'), 'unknown financial preparation')
    fields = {'balance_detail': ['total_assets', 'intan_assets'],
              'income_detail': ['revenue', 'total_revenue', 'oper_cost'], 'income': ['n_income'],
              'cashflow': ['n_cashflow_act', 'c_pay_acq_const_fiolta'], 'indicator': ['debt_to_assets']}
    if mode == 'annual_levels':
        fields = {'balance_detail': ['total_assets', 'intan_assets', 'accounts_receiv', 'contract_liab', 'adv_receipts'],
                  'income_detail': ['revenue', 'total_revenue'], 'income': ['n_income'],
                  'cashflow': ['n_cashflow_act', 'c_pay_acq_const_fiolta']}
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
    quotes = pd.concat([values['quotes'], values['quote_supplement']], ignore_index=True) if 'quote_supplement' in values else values['quotes'].copy()
    quotes.trade_date = pd.to_datetime(quotes.trade_date)
    require(not quotes.duplicated(['trade_date', 'ts_code']).any(), 'overlapping quote snapshots')
    calendar = pd.DatetimeIndex(sorted(quotes.trade_date.unique()))
    frame = preparation.annual_report_grid(reports, values['formation_features'], calendar,
                                           pd.DatetimeIndex(decisions), paired=mode == 'annual_pairs')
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
    base = values['base_targets'][['formation_date', 'ts_code', 'subindustry', 'target_weight']].copy()
    base.formation_date = pd.to_datetime(base.formation_date)
    calendar = pd.DatetimeIndex(sorted(pd.to_datetime(values['prices'].trade_date).unique()))
    base = base[base.formation_date < calendar[-2]].reset_index(drop=True)
    snapshot = SimpleNamespace(table=lambda name: values[name].copy())
    features = fsta.build_features(snapshot, base)
    raw = values['raw_daily'].copy()
    raw['adjusted_close'] = raw.close_price*raw.adj_factor
    raw['adjusted_open'] = raw.open_price*raw.adj_factor
    close, opening = fsta.wide(raw, 'adjusted_close'), fsta.wide(raw, 'adjusted_open')
    returns = close.pct_change(fill_method=None)
    sectors = fsta.membership_map(values['memberships'], close.index, close.columns)
    peers = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
    for group in ('broker', 'insurer', 'other_financial', 'bank'):
        mean = returns.where(sectors.eq(group)).mean(axis=1)
        peers = peers.where(~sectors.eq(group), np.broadcast_to(mean.values[:, None], peers.shape))
    return {'features': features['formation_features'], 'base': base, 'financial_targets': values['financial_targets'],
            'close': close, 'opening': opening, 'returns': returns, 'residual': returns-peers,
            'amount': fsta.wide(raw, 'amount').reindex_like(close)*1000,
            'dividend': fsta.wide(values['daily_basic'], 'dv_ttm').reindex_like(close),
            'financial': values['financial_indicator']}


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
