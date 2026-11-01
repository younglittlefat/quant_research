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


def source_identity():
    """Freeze all current signal source, including this IO boundary."""
    from quant_research_signals import aer, model, native, operators, pit
    root = Path(__file__).parent
    return {"quant_research_signals" + ("."+p.stem if p.stem != "__init__" else ""):
            hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob("*.py"))}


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
        require(name == "quant_research_signals" or name.startswith("quant_research_signals."), "unknown signal module")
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
                if name != "quant_research_signals.adapter":
                    require(not target.startswith(("quant_research.", "tools", "importlib", "subprocess", "os", "pathlib")),
                            f"pure calculation imports IO/runtime: {target}")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                require(name == "quant_research_signals.adapter" or node.func.id not in ("open", "eval", "exec", "__import__"),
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
    bundles = tuple(_calculate(spec, admitted_input_view) for spec in specs)
    require(fingerprint(admitted_input_view.values) == value_hash, 'mechanism mutated shared input')
    return bundles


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
    refs = admitted_input_view.references
    require(set(spec.input_hashes) == {*refs, "prepared_values"}, "input declaration differs")
    for key, ref in refs.items():
        require(ref["sha256"] == spec.input_hashes[key], "input reference differs")
    require(value_hash == spec.input_hashes["prepared_values"], "prepared input changed")
    require(set(admitted_input_view.limitations) <= set(spec.limitations), "source limitation omitted")


def _calculate(spec, admitted_input_view):
    from quant_research_signals.model import SignalBundle, require
    result = spec.mechanism(admitted_input_view.values, **spec.parameters)
    require(set(result.targets) == set(result.receipts) == set(spec.roles), "role/output mismatch")
    require(result.decisions.is_unique and result.decisions.is_monotonic_increasing, "invalid decisions")
    require(len(result.decisions) > 0, "no decisions; cannot certify an empty result")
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
    if "output_columns" in admitted_input_view.values:
        columns = admitted_input_view.values["output_columns"]
        require(len(set(columns)) == len(columns), "duplicate admitted output carrier")
        for role, frame in targets.items():
            require(set(frame.columns) <= set(columns), "target leaves admitted carrier union")
            targets[role] = frame.reindex(columns=columns, fill_value=0.).rename_axis("formation_date")
    # Explicit legacy serializer metadata, bound as prepared input. It must never
    # silently replace a calculated source/eligibility fact.
    for role, columns in admitted_input_view.values.get("receipt_columns", {}).items():
        require(role in receipts, "metadata for unknown role")
        for name, value in columns.items():
            require(name not in receipts[role], "metadata would overwrite calculated receipt")
            receipts[role][name] = value
    explanation = dict(result.explanation)
    explanation["diagnostics"] = diagnostics(targets, result.decisions,
                                             admitted_input_view.values.get('reference_base', admitted_input_view.values.get('base')))
    return SignalBundle(targets, result.decisions, receipts, result.implementation,
                        explanation, {"definition": spec.definition, "code_files": spec.code_files,
                                      "input_hashes": spec.input_hashes, "clock": spec.clock,
                                      "executed_mechanism": spec.mechanism.__module__+'.'+spec.mechanism.__qualname__,
                                      "executed_parameters": dict(spec.parameters),
                                      "environment": spec.environment, "capability": spec.capability,
                                      "limitations": spec.limitations})


def legacy_output(bundle, role):
    """Copy one role into the existing runner's targets/details contract.

    The caller retains the original adapter, capital, clock and full audit. The
    runner's current account identity binds BOTH targets and formation receipt;
    diagnostics fingerprints must never replace that identity.
    """
    from quant_research_signals.model import require
    require(role in bundle.targets and role in bundle.receipts, 'unknown bundle role')
    details = {'decisions': bundle.decisions.copy(), 'receipt': bundle.receipts[role].copy()}
    if bundle.implementation:
        details['implementation'] = dict(bundle.implementation)
    return bundle.targets[role].copy(), details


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
