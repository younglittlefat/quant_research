"""Data contracts. No storage, provider, account or scheduling dependencies."""
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

import pandas as pd


class SignalError(ValueError):
    """An input or declared computation cannot satisfy its signal contract."""


def require(condition, message):
    if not condition:
        raise SignalError(message)


@dataclass(frozen=True)
class SignalSpec:
    definition: Mapping[str, Any]
    mechanism: Callable
    parameters: Mapping[str, Any]
    input_hashes: Mapping[str, str]
    code_files: Mapping[str, str]
    clock: Mapping[str, str]
    roles: tuple[str, ...]
    limitations: tuple[str, ...]
    schema: int = 1
    environment: Mapping[str, Any] | None = None
    capability: str = 'weights'
    preparation: Callable | None = None
    preparation_parameters: Mapping[str, Any] = field(default_factory=dict)
    allow_empty_decisions: bool = False


@dataclass(frozen=True)
class AdmittedInput:
    values: Mapping[str, Any]
    references: Mapping[str, Mapping[str, Any]]
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class SignalBundle:
    targets: Mapping[str, pd.DataFrame]
    decisions: pd.DatetimeIndex
    receipts: Mapping[str, pd.DataFrame]
    implementation: Mapping[str, Any]
    explanation: Mapping[str, Any]
    identity: Mapping[str, Any]
    details: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    role_implementation: Mapping[str, Mapping[str, Any] | None] = field(default_factory=dict)


@dataclass(frozen=True)
class Calculation:
    """Pure result before the public adapter adds validated provenance."""
    targets: Mapping[str, pd.DataFrame]
    decisions: pd.DatetimeIndex
    receipts: Mapping[str, pd.DataFrame]
    implementation: Mapping[str, Any]
    explanation: Mapping[str, Any]
    details: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    role_implementation: Mapping[str, Mapping[str, Any] | None] = field(default_factory=dict)
