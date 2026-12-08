"""Walk-forward ridge fit with strictly observable 20-interval labels."""
import numpy as np
import pandas as pd

from . import signal_payload

from .. import aer_deployed as base
from ..aer_deployed_components import fit_ridge


def predictions(frame, spec, sessions, asof, synthetic_start):
    # The NAV on a trace row includes the return to the following session.
    interval_end = pd.Series(sessions[1:], index=sessions[:-1])
    maturity = frame.trade_date.map(interval_end).shift(-20)
    output = []
    for year, test in frame.groupby("year"):
        training = frame.loc[(frame.year < year) & (maturity < synthetic_start)]
        training = training.dropna(subset=[*spec.feature_columns, spec.target_column])
        stops = maturity.loc[training.index].searchsorted(test.trade_date.clip(upper=asof), side="left")
        for stop in np.unique(stops):
            if stop < spec.min_train_rows:
                continue
            fit = fit_ridge(training.iloc[:stop], spec)
            selected = test.iloc[np.flatnonzero(stops == stop)]
            scores = fit.predict(selected.loc[:, spec.feature_columns].astype(float))
            output.append(pd.DataFrame({"trade_date": selected.trade_date, "model_score": scores}))
    if not output:
        return pd.DataFrame(columns=["trade_date", "model_score"]), 0
    return pd.concat(output, ignore_index=True).sort_values("trade_date"), len(output)


def decision(asof, **inputs):
    try:
        result = base._compute_decision(asof, **inputs, c889_prelisting=True, live_predict=predictions)
    except RuntimeError as exc:
        if str(exc) not in {"adaptive ETF true top1 model produced no live predictions",
                            "adaptive ETF true top1 model has no score for latest basis date"}:
            raise
        return {"target_weights": {}, "metadata": {"rebalance_due": False, "reason": "no_mature_model"}}
    if result["metadata"]["latest_decision_basis_date"] != pd.Timestamp(asof).date().isoformat():
        raise ValueError("Top1 source does not reach formation date")
    return result


def generate(asof, *, identity, **inputs):
    result = decision(asof, **inputs)
    weights, facts = result["target_weights"], result["metadata"]
    return signal_payload("adaptive_etf_rotation_top1", weights, facts, identity)
