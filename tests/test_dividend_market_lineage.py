"""A larger admitted market must still reproduce the original securities and entitlement history."""
import json
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import pytest
import pandas as pd

from quant_research_backtest_service.protocol import ServiceError
from quant_research_signal_runtime.dividend_market_lineage import MANIFEST, verify_members
from quant_research_signal_runtime.dividend_issuer_lineage import verify_income_changes


def test_issuer_income_change_is_restricted_to_the_paid_stock_and_date():
    frame = pd.DataFrame({'ts_code':['002352.SZ','002352.SZ','600900.SH'],
                          'formation_date':['20241031','20241129','20241129'],
                          'yield_ttm':[.02,.03,.04], 'paid_years':[3,3,3], 'stable_yield':[.01,.01,.01],
                          'covered':[True,True,True], 'price':[20.,22.,23.]})
    correct = frame.copy()
    correct.loc[1,'yield_ttm'] = .06
    assert verify_income_changes(frame, correct) == {'002352.SZ': 1}
    for index, field in ((0,'yield_ttm'), (2,'yield_ttm'), (1,'price')):
        invalid = correct.copy()
        invalid.loc[index,field] = .07
        with pytest.raises(AssertionError):
            verify_income_changes(frame, invalid)


def encoded(value):
    return json.dumps(value).encode()


def bundle(files, codes, *, revision=None):
    payload = dict(files={k: sha256(v).hexdigest() for k, v in files.items()}, codes=codes, stocks=codes,
                   cutoff="2026-11-30")
    if revision is not None:
        payload["leader_revision"] = revision
    data = encoded(payload)
    raw = BytesIO()
    with ZipFile(raw, "w") as archive:
        for path, contents in {**files, MANIFEST: data}.items():
            archive.writestr(path, contents)
    return ZipFile(raw), sha256(data).hexdigest()


@pytest.mark.parametrize("mutation", ["none", "partial_parent", "old_price", "old_entitlement", "extra_symbol", "wrong_parent"])
def test_additive_market_preserves_existing_investor_rights_and_prices(mutation):
    old, added = "601398.SH", "600900.SH"
    original_action = {"ts_code": old, "units": 17}
    inputs = {"input/industry.parquet": b"industry", f"input/quotes/{old}.parquet": b"old price",
              "prepared/actions.json": encoded([original_action]), "prepared/issues.json": b"[]"}
    if mutation == "partial_parent":
        inputs[f"input/quotes/{added}.parquet"] = b"new"
    parent, parent_sha = bundle(inputs, [old])
    updated = {**inputs, f"input/quotes/{added}.parquet": b"new",
               f"input/quotes_verified/{added}.parquet": b"new verified",
               "prepared/actions.json": encoded([original_action, {"ts_code": added, "units": 20}])}
    spec = dict(parent_zip_sha256="a"*64, parent_manifest_sha256=parent_sha, new_stock_codes=[added],
                monthly_selection_sha256="b"*64)
    if mutation == "old_price":
        updated[f"input/quotes/{old}.parquet"] = b"silently revised"
    if mutation == "old_entitlement":
        updated["prepared/actions.json"] = encoded([dict(original_action, units=18)])
    if mutation == "extra_symbol":
        updated["input/quotes/600050.SH.parquet"] = b"undeclared"
    if mutation == "wrong_parent":
        spec["parent_zip_sha256"] = "1"*64
    child, child_sha = bundle(updated, [old, added], revision=spec)
    with parent, child:
        args = (parent, child, parent_sha, child_sha, "a"*64, sha256(added.encode()).hexdigest())
        if mutation in ("none", "partial_parent"):
            result = verify_members(*args)
            assert result["new_stock_codes"] == [added]
            assert result["added_quote_members"] == (1 if mutation == "partial_parent" else 2)
        else:
            with pytest.raises(ServiceError, match="dividend_lineage"):
                verify_members(*args)
