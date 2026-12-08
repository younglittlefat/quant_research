"""Pure daily target formation for the five live strategy ledgers."""


def signal_payload(strategy_id, weights, facts, identity):
    """The deployment adapter supplies the loaded source identity."""
    return {"target_weights": dict(weights), "metadata": {
        **facts, **identity, "strategy_id": strategy_id, "signal_provider": "quant_research_signals",
        "repaired_clock": "pre_open_v2", "repaired_version": "pre_open_v2"}}
