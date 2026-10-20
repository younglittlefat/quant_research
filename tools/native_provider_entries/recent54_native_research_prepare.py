"""Identity-preserving Recent54/true-Base research preparation.

No research authority is created. Invoke the exact original reviewed provider
with the unmodified request and its actual Root/source permissions; all native
source/Pure/implementation/cohort gates remain inside that original provider.
This is not the engineering bundle and has no replay or audit implementation.
"""
from pathlib import Path
from quant_research.continuity.execution import provider_call
from quant_research.continuity.contracts import require


def prepare(request):
    require(request.get("mandate", {}).get("purpose") == "research",
            "original native research purpose is required")
    config = request["config"]
    require(set(config) == {"role_kind", "original_provider"},
            "one reviewed original provider and one role kind only")
    role = config["role_kind"]
    require(role in ("recent54_original", "true_deployed_Base"), "unknown Recent54 native role")
    provider = config["original_provider"]
    require(provider["function"] == "prepare", "native entry must use original prepare")
    require("benchmark" not in str(provider["entrypoint"]["path"]).lower() and
            "fixture" not in str(provider["entrypoint"]["path"]).lower(),
            "engineering bridge cannot become a research native provider")
    # Original provider input config is supplied exactly by provider_call.
    # Do not synthesize an Experiment, Root auth, date, target, implementation
    # declaration, identity, or account. An unsupported original window stops.
    prepared = provider_call(provider, request, Path(request["workspace"]))
    native = prepared["adapter"]
    require(native.lane == "trend_following", "wrong original lane")
    require(type(native).__name__ == ("HistoricalPublicAccount" if role == "recent54_original" else "PeriodTrend"),
            "Recent54 must not fall through to the default PeriodTrend candidate route")
    if role == "recent54_original":
        require(type(native.inner).__name__ == "HistoricalWeightAccount",
                "original execution-open account is required")
        require(prepared["details"]["decision_mode"] == "frozen_weights_with_execution_open_sizing",
                "original target contract changed")
    else:
        require(prepared["details"]["decision_mode"] == "stateful_native",
                "true Base cannot be a historical candidate target role")
    # Return the real adapter and the original targets/details unchanged. No
    # bundle/new sources/session/class means native account_identity is exact.
    # Keep the original dependency receipt for the outer provider's caller.
    prepared["original_native_dependency_receipt"] = prepared.get("_dependency_receipt")
    return prepared
