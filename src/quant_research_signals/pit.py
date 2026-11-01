"""Visibility over declared release records, without inventing first vintages."""
import pandas as pd


def visible_releases(frame, cutoff, *, count, mode="periods", max_age=None,
                     age_basis="available_at", keys=("asset", "series")):
    """Filter visibility BEFORE revision selection; count periods or release events.

    required: keys, period, release_id, available_at, collected_at, revision,
    value, source_ref. available_at/cutoff must both have explicit timezones.
    max_age is a pd.Timedelta (calendar time); trading-session expiry belongs to
    the owning mechanism. Missing collected_at is preserved, not manufactured.
    """
    required = {*keys, "period", "release_id", "available_at", "collected_at",
                "revision", "value", "source_ref"}
    if required - set(frame):
        raise ValueError(f"missing release columns: {sorted(required-set(frame))}")
    if mode not in ("periods", "events") or not isinstance(count, int) or count < 1:
        raise ValueError("declare positive count and periods/events mode")
    cutoff = pd.Timestamp(cutoff)
    clocks = pd.to_datetime(frame.available_at)
    if cutoff.tzinfo is None or clocks.dt.tz is None:
        raise ValueError("explicit source and cutoff timezone required")
    if frame[list(keys)+["period", "release_id", "revision", "source_ref"]].isna().any().any():
        raise ValueError("missing release identity or revision")
    visible = frame.loc[clocks <= cutoff].copy()
    if visible.duplicated([*keys, "period", "available_at", "revision"]).any():
        raise ValueError("ambiguous simultaneous revision; stable source rule required")
    visible = visible.sort_values([*keys, "period", "available_at", "revision"], kind="stable")
    if mode == "periods":
        visible = visible.drop_duplicates([*keys, "period"], keep="last")
    else:
        if visible.duplicated([*keys, "release_id"]).any():
            raise ValueError("duplicate release event")
        visible = visible.sort_values([*keys, "available_at", "revision", "release_id"], kind="stable")
    visible = visible.groupby(list(keys), sort=False, dropna=False).tail(count)
    if max_age is not None:
        if age_basis not in ("available_at", "period"):
            raise ValueError("unknown expiry basis")
        age = pd.to_datetime(visible[age_basis])
        if age.dt.tz is None:
            raise ValueError("expiry basis requires an explicit timezone")
        visible = visible.loc[age >= cutoff-pd.Timedelta(max_age)]
    return visible
