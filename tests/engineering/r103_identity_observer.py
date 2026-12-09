"""Independent source-keyed readback for the 61-row R103 formation window."""
import inspect
from pathlib import Path

import r100_identity_observer as base
import r101_identity_observer as previous
import test_dynamic_stock_r98 as keyed
import test_dynamic_stock_r99 as common
import test_dynamic_stock_r103 as signed
from quant_research_signal_runtime.dynamic_stock_execution import file_reference


class R103Identity(base.R100Identity):
    @staticmethod
    def dependencies():
        paths = [Path(__file__), signed.PROPOSAL, signed.PROPOSAL.with_name("feature-audit.json")]
        paths.extend(Path(inspect.getfile(module)) for module in (base, previous, keyed, common, signed, signed.s))
        return {str(p): file_reference(p) for p in paths}

    @staticmethod
    def verify_evidence(evidence, spec, cohort):
        calls = 10 * signed.signed_audit()["cohorts"][cohort]["formations"]
        assert evidence["worlds"] == dict.fromkeys(("normal", "prefix", "u6", "u7"), calls)
        assert set(evidence["U1"]["affected"]) == set(spec["candidate_roles"])

    def __call__(self, packet, spec, cohort):
        if not __debug__:
            raise ValueError("R103 requires assertion-enabled Python")
        audit = signed.signed_audit()
        for field, name in [("packet", "packet"), ("action_adjudications_ref", "action"),
                            ("halt_adjudications_ref", "halt"), ("face_values_ref", "face")]:
            assert spec[field] == {k: audit["frozen_inputs"][name][k] for k in ("bytes", "sha256")}
        source_key = tuple(spec[k]["sha256"] for k in ("packet", "action_adjudications_ref", "halt_adjudications_ref"))
        if getattr(self, "_source_key", None) != source_key:
            self.oracle = keyed.KeyedSource(packet)
            days = set()
            for start, end in spec["periods"].values():
                calendar = [d for d in packet.calendar if start <= d <= end]
                for role in spec["base_roles"]:
                    days.update(calendar[:-1:spec["roles"][role]["step"]])
            self.medians = common.median_amounts(packet, self.oracle, days)
            self._source_key = source_key
        return Cohort(packet, spec, cohort, self.oracle, self.medians)


class Cohort(previous.Cohort):
    def __init__(self, packet, spec, cohort, oracle, medians):
        import numpy as np
        from hashlib import sha256
        from math import fsum

        self.packet, self.spec, self.oracle, self.medians = packet, spec, oracle, medians
        start, end = spec["periods"][cohort]
        dates = [d for d in packet.calendar if start <= d <= end]
        self.formations = set(dates[:-1:20])
        self.first, self.price = oracle.warm_prices(start, end)
        factors = [np.nan]
        for i in range(1, len(self.price)):
            members = oracle.eligible[self.first+i-1]
            moves = np.log(self.price[i,members] / self.price[i-1,members])
            factors.append(fsum(moves)/len(moves) if len(moves) and np.isfinite(moves).all() else np.nan)
        self.factor = dict(sha256=sha256(np.asarray(factors, dtype="<f8").tobytes()).hexdigest(), sessions=len(factors))
        self.counts = {}

    def world(self, name):
        return World(self, name)


class World(base.World):
    def observe_inputs(self, role, panels):
        owner = self.owner
        i, _ = keyed.check_panels(panels, self.owners, owner.oracle, owner.first, owner.price,
                                  self.offset, self.last.get(role, set()), role)
        day = str(owner.oracle.days[i].date())
        assert len(panels["price"]) == 61 and day in owner.formations and (day,role) not in self.seen
        self.seen.add((day,role))

    def observe_selection(self, role, panels, selected):
        if self.name == "normal":
            assert set(selected) == signed.expected(role, panels)
        day = str((panels["price"].index[-1] - self.offset).date())
        names = {self.owners[k] for k in selected}
        i = self.owner.oracle.positions[day]
        pool = self.owner.oracle.eligible[i] & ~self.owner.oracle.blocked[i]
        assert len(names) == len(selected) and names <= set(self.owner.oracle.names[pool])
        grid = self.actual.setdefault(role, {})
        if names != self.last.get(role, set()):
            grid[day] = dict.fromkeys(names, 1/self.owner.spec["roles"][role]["slots"])
        self.last[role] = names
