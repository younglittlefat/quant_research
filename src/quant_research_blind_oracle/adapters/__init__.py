"""Trusted-side lane boundary. Implementations bind frozen inputs and verified accounts."""
from typing import Mapping, Protocol, Sequence

import numpy as np

from ..schema import VaultSpec, require


class LaneVaultAdapter(Protocol):
    def universe(self, campaign: str, vault: VaultSpec) -> Sequence[str]: ...
    def features(self, campaign: str, vault: VaultSpec, entities: tuple, seed: bytes) -> Mapping[str, np.ndarray]: ...
    def target_weights(self, campaign: str, vault: VaultSpec, entities: tuple,
                       scores: np.ndarray, construction: dict) -> object: ...


class Registry(dict):
    def resolve(self, name) -> LaneVaultAdapter:
        require(name in self, "ADAPTER_UNAVAILABLE")
        return self[name]
