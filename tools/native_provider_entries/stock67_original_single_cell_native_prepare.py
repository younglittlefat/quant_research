"""Original Stock36 single-cell transport; no new admission schema.

Actual Source/Pure/true-Base refs must already exist under the original parent
contract. The original factory/preflight and parent complete-NI/Base gates own
admission. Current Source67 missing refs/source failures remain STOP.
"""
from pathlib import Path
from importlib.machinery import SourceFileLoader
import importlib.util
import json
import sys

from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import require, verify_ref

SCOPE_SHA = "d9459264ab70713b94e8bfa0bf68811e775fb438b098a1e1a58aa266b23259cd"
PERIOD_SHA = "d83cb8b453c154496f7df397a0b5d6b4e637d099bf205dff940272f4c426a1c0"
CASH_SHA = "1136284c08a6b8759d5dd8b7da153a3787e03fbf7011f0184330ecd15cea4a34"
CONFIG_SHA = "bf593da313305490f192bbaaa1179d710b1a1dc7c1fb5bced732b3044c4821c0"


def _checked(ref, workspace):
    require(isinstance(ref, dict) and set(ref) == {"path", "sha256", "bytes"},
            "missing original Source/Pure/true-Base reference before construction")
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref["bytes"], "original input size changed")
    return path


def prepare(request):
    require(request.get("mandate", {}).get("purpose") == "research", "native research purpose required")
    require(request["lane"] == "equity_market_neutral" and request["execution"]["initial_cash"] == 1000000.,
            "original Stock capital/lane changed")
    cfg = request["config"]
    required = {"scope_ref", "case_index", "group", "item_id", "cohort", "target_role",
                "original_period_module_ref", "original_cash_module_ref", "original_config_ref",
                "actual_Source_ref", "actual_Pure_result_ref", "actual_true_Base_ref"}
    require(set(cfg) == required, "explicit original cell plus original source references required")
    # Physical refs only. Their original content/acceptance and the genuine
    # Base's full NI belong to the existing parent source/financial contract.
    # Do not invent a Root envelope, Base JSON schema, or additional permission.
    for name in ("actual_Source_ref", "actual_Pure_result_ref", "actual_true_Base_ref"):
        _checked(cfg[name], request["workspace"])
    scope_path = _checked(cfg["scope_ref"], request["workspace"])
    require(cfg["scope_ref"]["sha256"] == SCOPE_SHA, "wrong exact original36 scope")
    scope = json.loads(scope_path.read_bytes())
    rows = [r for r in scope["rows"] if r["case_index"] == cfg["case_index"]]
    require(len(rows) == 1, "ambiguous original cell")
    row = rows[0]
    require(cfg["group"] == row["round"] and cfg["item_id"] == row["item"] and cfg["cohort"] == row["cohort"],
            "explicit group/item/cohort differ from original cell")
    require(cfg["group"] in ("54", "55", "56") and request["window"] == row["window"],
            "no default group53 or window cropping")
    require(request["experiment"] == row["original_experiment"], "complete original Experiment changed")
    for name, sha in (("original_period_module_ref", PERIOD_SHA), ("original_cash_module_ref", CASH_SHA),
                      ("original_config_ref", CONFIG_SHA)):
        require(cfg[name] == scope[name] and cfg[name]["sha256"] == sha, "original factory/config pin changed")
        _checked(cfg[name], request["workspace"])
    original_config = json.loads(_checked(cfg["original_config_ref"], request["workspace"]).read_bytes())
    path = _checked(cfg["original_period_module_ref"], request["workspace"])
    name = "_native_original_stock67_" + PERIOD_SHA
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, path, loader=SourceFileLoader(name, str(path)))
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
    module = sys.modules[name]
    require(file_hash(module.BASE_PROVIDER) == CASH_SHA, "original relative cash factory changed")
    native = module.PeriodEMN(original_config, request["window"], group=cfg["group"], item_ids=[cfg["item_id"]])
    require(type(native).__name__ == "PeriodEMN" and len(native.keys) == 1, "wrong original native class/item")
    key = native.keys[0]
    complete_roles = {}
    for role, direction in row["original_target_directions"].items():
        target, details = native.targets(key, direction)
        native.preflight(target, details)
        complete_roles[role] = (target, details)
    role = cfg["target_role"]
    require(role in complete_roles, "original required role absent; true Base uses its own original parent provider")
    target, details = complete_roles[role]
    # Original source-control direction9 remains a control, never a true Base.
    # No adapter/session/sources/method/NI mutation; parent campaign_accounts
    # requires every original expected NI, all controls and genuine Base jobs.
    return {"adapter": native, "targets": target, "details": details,
            "sessions": native.evaluation_sessions,
            "source_refs": [cfg[k] for k in ("scope_ref", "original_period_module_ref", "original_cash_module_ref",
                "original_config_ref", "actual_Source_ref", "actual_Pure_result_ref", "actual_true_Base_ref")]}
