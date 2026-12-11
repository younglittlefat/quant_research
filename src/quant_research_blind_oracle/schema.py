"""Public tensor contracts. All coordinates and features on this side are anonymous."""
from dataclasses import asdict, dataclass
from functools import cached_property
from hashlib import sha256
from tempfile import TemporaryFile
from types import MappingProxyType
from typing import Mapping
import json
import re

import numpy as np


class OracleError(ValueError):
    """A fixed public code. Never interpolate input values or backend exceptions."""

    def public_code(self):
        code = str(self)
        public = {"INVALID_CAMPAIGN", "UNKNOWN_CAMPAIGN", "UNKNOWN_TRIAL", "CAMPAIGN_SEALED",
                  "VAULT_SEALED", "BUDGET_EXHAUSTED", "FEEDBACK_UNAVAILABLE", "FORBIDDEN_FIELD",
                  "INVALID_CONSTRUCTION", "INVALID_SUBMISSION", "DUPLICATE_IN_WAVE", "SANDBOX_LIMIT", "SANDBOX_FAILED",
                  "SANDBOX_TIMEOUT", "FUTURE_DEPENDENCE", "INVALID_TENSOR", "FEATURE_CONTRACT",
                  "INSUFFICIENT_DIAGNOSTIC", "MISSING_DIAGNOSTIC", "INVALID_DIAGNOSTIC", "UNDEFINED_SHARPE",
                  "INVALID_PIT_PERCENTILE", "VERIFIED_RECEIPT_REQUIRED", "FEEDBACK_LEAK"}
        if code in public or re.fullmatch(r"SIGNAL_(Value|Permission|Memory|Type|Syntax|FloatingPoint)Error:[0-9]{1,4}", code):
            return code
        return "EVALUATION_FAILED"


def require(condition, code):
    if not condition:
        raise OracleError(code)


MASKS = frozenset("can_buy can_sell halted limit_up_hit limit_down_hit short_allowed t_plus_1".split())
REGIMES = ("volatility", "dispersion", "breadth")
HORIZONS = (1, 5, 10, 20, 60)
FUNDAMENTALS = frozenset("value_rank quality_rank growth_rank dividend_rank announcement_age_rank".split())
MARKET_FEATURES = ("drawdown_20_rank", "drawdown_60_rank", "return_20_rank", "return_60_rank",
                   "vol_ratio_5_20", "intraday_range_rank", "amount_ratio_5_20", "close_pos_in_range",
                   "cluster_rel_return_rank", "gap_return_rank")
RANKS = FUNDAMENTALS | set(MARKET_FEATURES) | {"return_rank", "turnover_rank", "liquidity_rank", "size_rank", "volatility_rank",
                        "momentum_rank", *(f"{name}_percentile" for name in REGIMES)}
FEATURES = MASKS | RANKS | {"vol_scaled_return", "return_quantile", "atr_ratio", "drawdown",
                            "ma_distance", "breakout", "turnover_z", "listing_age_band", "cluster_id"}
FEATURES |= {f"{name}_{h}" for h in HORIZONS[1:] for name in ("vol_scaled_return", "return_rank", "return_quantile")}
FORBIDDEN = frozenset("ticker code name industry industry_name date year month weekday price close "
                      "market_cap raw_price raw_market_cap turnover_amount nav n(t) universe_size".split())
VAULTS = ("V0", "V1", "V2", "V3-Early", "V3-Recent")
PREDICTIONS = tuple(f"{r}:{side}" for r in REGIMES for side in ("high>low", "low>high"))


def fields_ok(fields):
    keys = set(fields)
    require(keys and not keys.intersection(FORBIDDEN) and keys <= FEATURES, "FORBIDDEN_FIELD")


@dataclass(frozen=True)
class VaultSpec:
    name: str
    exposure_status: str
    # An auditor may split an Early vault into disjoint, independently disclosed views.
    view: str = ""

    def __post_init__(self):
        require(self.name in VAULTS and self.exposure_status in
                ("synthetic", "exploration", "clean_lockbox", "contaminated_retest"), "INVALID_VAULT")
        if self.name.startswith("V3"):
            require(self.exposure_status in ("clean_lockbox", "contaminated_retest"), "INVALID_EXPOSURE")
        if self.name == "V0":
            require(self.exposure_status == "synthetic", "INVALID_EXPOSURE")


@dataclass(frozen=True)
class ConstructionMenu:
    top_k: tuple = (5, 10, 20)
    volatility_target: tuple = (0.10, 0.15)
    rebalance_step: tuple = (1, 5, 20)
    weight_cap: tuple = (0.1, 0.2)
    mode: tuple = ("long_only",)
    cash_gate: tuple | None = None
    correlation_limit: tuple | None = None

    def __post_init__(self):
        for name, values in asdict(self).items():
            if name in ("cash_gate", "correlation_limit") and values is None:
                continue
            values = tuple(values)
            require(values, "INVALID_MENU")
            for v in values:
                if name == "cash_gate":
                    ok = type(v) is str and v in ("off", "positive_score")
                elif name == "correlation_limit":
                    ok = ((type(v) is str and v == "off") or
                          (type(v) in (int, float) and 0 < v < 1))
                elif name == "mode":
                    ok = v in ("long_only", "long_short")
                elif name in ("top_k", "rebalance_step"):
                    ok = type(v) is int and v > 0
                else:
                    ok = type(v) in (int, float) and 0 < v <= 1
                require(ok, "INVALID_MENU")
            object.__setattr__(self, name, values)
        require(not self.cash_gate or "positive_score" not in self.cash_gate or
                self.mode == ("long_only",), "INVALID_MENU")

    def record(self):
        # Absent opt-in preserves the original five-field frozen menu.
        return {k: v for k, v in asdict(self).items() if v is not None}

    def validate(self, construction):
        options = self.record()
        construction = dict(construction)
        if self.cash_gate is not None:
            construction.setdefault("cash_gate", "off")
        if self.correlation_limit is not None:
            construction.setdefault("correlation_limit", "off")
        def matches(key, value, option):
            if key in ("volatility_target", "weight_cap"):
                return type(value) in (int, float) and float(value) == float(option)
            return type(value) is type(option) and value == option
        require(set(construction) == set(options) and all(
            any(matches(k, v, option) for option in options[k])
            for k, v in construction.items()), "INVALID_CONSTRUCTION")


@dataclass(frozen=True)
class BlindTensor:
    offset: int
    features: Mapping[str, np.ndarray]

    def __post_init__(self):
        fields_ok(self.features)
        require(type(self.offset) is int and self.offset >= 0, "INVALID_OFFSET")
        arrays = {}
        shape = None
        for key, raw in self.features.items():
            a = np.asarray(raw)
            require(a.ndim == 2 and a.shape[0] >= 2 and a.shape[1] >= 1 and
                    (shape is None or a.shape == shape) and a.dtype.kind in "biuf", "INVALID_TENSOR")
            require(not np.isinf(a).any(), "INVALID_TENSOR")
            if key in RANKS or key.startswith(("return_rank", "return_quantile")):
                require(np.all(np.isnan(a) | ((a >= 0) & (a <= 1))), "INVALID_FEATURE_SCALE")
            if key in MASKS:
                require(np.isin(a, (0, 1)).all(), "INVALID_MASK")
            if key in ("cluster_id", "listing_age_band"):
                require(np.all((a >= 0) & (a <= 255) & (a == np.floor(a))), "INVALID_FEATURE_SCALE")
            shape = a.shape
            arrays[key] = np.frombuffer(a.tobytes(), dtype=a.dtype).reshape(shape)
        object.__setattr__(self, "features", MappingProxyType(arrays))

    @property
    def sessions(self):
        return range(self.offset, self.offset + next(iter(self.features.values())).shape[0])

    @cached_property
    def _worker_input(self):
        packet = TemporaryFile()
        fields = {}
        for key, value in self.features.items():
            fields[key] = (packet.tell(), value.dtype.str, sha256(value).hexdigest())
            packet.write(value.data)
        packet.flush()
        return packet, fields


@dataclass(frozen=True)
class SubmissionSpec:
    signal_code: str
    construction: Mapping
    hypothesis: str
    regime_prediction: str

    def __post_init__(self):
        require(isinstance(self.signal_code, str) and 0 < len(self.signal_code) <= 8192 and
                isinstance(self.hypothesis, str) and 0 < len(self.hypothesis.strip()) <= 2048 and
                self.regime_prediction in PREDICTIONS, "INVALID_SUBMISSION")
        require(isinstance(self.construction, Mapping) and all(type(v) in (int, float, str)
                for v in self.construction.values()), "INVALID_CONSTRUCTION")
        object.__setattr__(self, "construction", MappingProxyType(dict(self.construction)))

    def record(self):
        construction = dict(self.construction)
        for key in ("cash_gate", "correlation_limit"):
            if construction.get(key) == "off":
                del construction[key]
        return dict(signal_code=self.signal_code, construction=construction,
                    hypothesis=self.hypothesis, regime_prediction=self.regime_prediction)


@dataclass(frozen=True)
class FeedbackReport:
    serialized: str

    def public(self):
        return json.loads(self.serialized)
