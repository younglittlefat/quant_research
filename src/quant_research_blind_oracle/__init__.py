from .adapters import LaneVaultAdapter, Registry
from .schema import BlindTensor, ConstructionMenu, FeedbackReport, OracleError, SubmissionSpec, VaultSpec

__all__ = ["BlindOracle", "BlindTensor", "ConstructionMenu", "FeedbackReport", "LaneVaultAdapter",
           "Ledger", "OracleError", "Registry", "SubmissionSpec", "VaultSpec"]


def __getattr__(name):
    if name == "Ledger":
        from .ledger import Ledger
        return Ledger
    if name == "BlindOracle":
        from .oracle import BlindOracle
        return BlindOracle
    raise AttributeError(name)
