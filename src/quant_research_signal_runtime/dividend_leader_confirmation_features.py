"""Use the identical verified M source and tradeability checks for N."""
from quant_research_signals.dividend_leader_confirmation import ROLES, leader_confirmation_weights
from quant_research_signals.dividend_sectors import NAMED_BANKS
from .dividend_profit_leader_features import DividendProfitLeaderFormations


class DividendLeaderConfirmationFormations(DividendProfitLeaderFormations):
    weight_model = staticmethod(leader_confirmation_weights)
    roles = ROLES

    def _conflict_roles(self, leader):
        if leader.code in NAMED_BANKS:
            return self.roles
        unchanged = {"control_DSN01"}
        if leader.sector == "银行":
            unchanged.update(("DSN03", "control_DSN03"))
        return tuple(role for role in self.roles if role not in unchanged)
