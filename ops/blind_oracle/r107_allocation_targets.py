"""Freeze close-only target evidence for the R107 ETF allocation study."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from quant_research_blind_oracle.adapters.aer_etf import AERETF
from quant_research_blind_oracle.adapters.market import verified
from quant_research_blind_oracle.adapters.trend_etf import ETF, OPENING
from quant_research_blind_oracle.schema import VaultSpec
from quant_research_signals.live.blind_etf_shadow import DEFINITIONS, scores as parent_scores
from quant_research_signal_runtime.dynamic_stock_execution import file_reference


PARENT = "2a089478"
LIMITS = (0.50, 0.60, 0.70, 0.80, 0.90)
CONSTRUCTION = dict(top_k=2, volatility_target=0.95, rebalance_step=10,
                    weight_cap=0.50, mode="long_only")
OUTPUT_ROOT = Path("D:/quant-engineering/blind-oracle-r107-20261211/o2").resolve()


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return sha256(raw).hexdigest()


def target_digest(grid):
    stable = {day: {entity: float(weight) for entity, weight in sorted(weights.items())}
              for day, weights in sorted(grid.items())}
    return digest(stable)


def source_ref(sha):
    path = verified(sha)
    return dict(sha256=sha, bytes=path.stat().st_size)


def main():
    parser = ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if OUTPUT_ROOT not in output.parents:
        raise ValueError("close-only evidence must be written below the D-drive engineering output")

    adapter = AERETF()
    vault = VaultSpec("V1", "contaminated_retest")
    campaign = "r107-allocation-close-only"
    entities = tuple(sorted(adapter.universe(campaign, vault)))
    seed = sha256(b"r107-allocation-close-only-v1").digest()
    features = adapter.features(campaign, vault, entities, seed)
    parent = parent_scores(features, PARENT)
    variants = [("parent", None)] + [(f"corr-{int(limit * 100):03d}", limit) for limit in LIMITS]
    records = {}
    parent_grid = None
    base_grid = None
    return_panel = adapter._session.last[0]
    full_vol = adapter._session.last[1]
    entity_index = {entity: index for index, entity in enumerate(entities)}

    for name, limit in variants:
        construction = dict(CONSTRUCTION)
        if limit is not None:
            construction["correlation_limit"] = limit
        targets = adapter.target_weights(campaign, vault, entities, parent, construction,
                                         base_policy="broad_liquid_20")
        if parent_grid is None:
            parent_grid, base_grid = targets.grid, targets.base
        if limit is not None and targets.neighbor != parent_grid:
            raise ValueError("the existing neighbor role is not carrying the exact parent control")
        eligible_count = 0
        changed_dates = []
        for day, weights in targets.grid.items():
            row = return_panel.index.get_loc(day)
            if any(not features["can_buy"][row, entity_index[entity]] or
                   not (full_vol.iloc[row, entity_index[entity]] > 0) for entity in weights):
                raise ValueError("formed target includes an ineligible ETF")
            if len(weights) > 2 or sum(weights.values()) > 1.0 + 1e-12 or any(
                    not 0 < weight <= 0.50 for weight in weights.values()):
                raise ValueError("formed target violates the frozen gross-weight bounds")
            eligible_count += len(weights)
            if weights != parent_grid.get(day, {}):
                changed_dates.append(day)
        if targets.base != base_grid:
            raise ValueError("broad_liquid_20 changed across allocation definitions")
        records[name] = dict(
            correlation_limit=limit,
            target_sha256=target_digest(targets.grid),
            parent_control_sha256=target_digest(targets.neighbor) if limit is not None else None,
            formation_count=len(targets.grid),
            eligible_positions=eligible_count,
            changed_formations_vs_parent=len(changed_dates),
            first_changed_formation=changed_dates[0] if changed_dates else None,
            last_changed_formation=changed_dates[-1] if changed_dates else None,
        )

    parent_hashes = {record["target_sha256"] for name, record in records.items() if name == "parent"}
    variant_hashes = [records[f"corr-{int(limit * 100):03d}"]["target_sha256"] for limit in LIMITS]
    if len(parent_hashes) != 1 or len(set(variant_hashes)) != len(LIMITS):
        raise ValueError("allocation definitions did not form five distinct candidate targets")

    market_refs = {"etf_packet": source_ref(ETF), "opening_adjudications": source_ref(OPENING)}
    parent_source = Path(__file__).resolve().parents[2] / "src/quant_research_signals/live/blind_etf_shadow.py"
    result = dict(
        schema="r107-allocation-close-only-v1",
        scope="close-only target formation; no account or portfolio outcome calculation",
        parent_definition_sha256=DEFINITIONS[PARENT]["sha"],
        parent_source_sha256=file_reference(parent_source)["sha256"],
        market_refs=market_refs,
        universe=dict(count=len(entities), sha256=digest(entities)),
        window=dict(name="V1", start=return_panel.index[0], end=return_panel.index[-1]),
        base=dict(policy="broad_liquid_20", target_sha256=target_digest(base_grid)),
        candidates=records,
        distinct_candidate_target_streams=len(set(variant_hashes)),
        account_runs=0,
        portfolio_return_calculations=0,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "sha256": file_reference(output)["sha256"],
                      "candidates": len(LIMITS), "distinct_targets": len(set(variant_hashes))}, sort_keys=True))


if __name__ == "__main__":
    main()
