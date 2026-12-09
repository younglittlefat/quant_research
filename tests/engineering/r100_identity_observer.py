"""Single-pass instrument for the frozen R100 independent keyed oracle."""
import inspect
from hashlib import sha256
from math import fsum
from pathlib import Path

import numpy as np
import pandas as pd

import test_dynamic_stock_r98 as keyed
import test_dynamic_stock_r100 as signed
import test_dynamic_stock_r99 as common
from quant_research_signal_runtime.dynamic_stock_execution import file_reference


class R100Identity:
    memory_bytes = 2 << 30

    @staticmethod
    def dependencies():
        return {str(p): file_reference(p) for p in (
            Path(__file__), Path(inspect.getfile(keyed)), Path(inspect.getfile(signed)), Path(inspect.getfile(common)),
            *(Path(inspect.getfile(fn)) for fn in (*signed.ARMS,*signed.CONTROLS)),
            signed.PROPOSAL, signed.PROPOSAL.with_name("feature-audit.json"))}

    @staticmethod
    def verify_evidence(evidence, spec, cohort):
        audit = signed.signed_audit()
        calls = sum(2 * len(row["arms"]) for row in audit["cohorts"][cohort]["formations"])
        if (set(evidence["worlds"]) != {"normal", "u6", "u7", "prefix"} or
                any(count != calls for count in evidence["worlds"].values()) or
                evidence["U1"]["changed_candidates"] != len(spec["candidate_roles"])):
            raise ValueError("Identity evidence coverage differs")

    def __call__(self, packet, spec, cohort):
        if not __debug__:
            raise ValueError("Assertion-enabled Python required")
        audit = signed.signed_audit()
        key = tuple(spec[k]["sha256"] for k in ("packet", "action_adjudications_ref", "halt_adjudications_ref"))
        if getattr(self, "_source_key", None) != key:
            oracle = keyed.KeyedSource(packet)
            days = set()
            for start,end in spec["periods"].values():
                calendar = [d for d in packet.calendar if start <= d <= end]
                for role in spec["base_roles"]:
                    days.update(calendar[:-1:spec["roles"][role]["step"]])
            medians = common.median_amounts(packet, oracle, days)
            self._source_key, self._source = key, (oracle, medians)
        return Cohort(packet, spec, cohort, audit, *self._source)


class Cohort:
    def __init__(self, packet, spec, cohort, audit, oracle, medians):
        if not __debug__:
            raise ValueError("The frozen oracle requires assertion-enabled Python")
        self.packet, self.spec = packet, spec
        for key, field in (("packet","packet"), ("face","face_values_ref"), ("halt","halt_adjudications_ref"),
                           ("action","action_adjudications_ref")):
            assert spec[field] == audit["frozen_inputs"][key]
        self.pairs = audit["pair_config"]
        self.rows = {r["day"]: r["arms"] for r in audit["cohorts"][cohort]["formations"]}
        self.oracle, self.medians = oracle, medians
        self.first, self.price = self.oracle.warm_prices(*spec["periods"][cohort])
        increments = [np.nan]
        for i in range(1, len(self.price)):
            members = self.oracle.eligible[self.first+i-1]
            r = np.log(self.price[i,members] / self.price[i-1,members])
            increments.append(fsum(r)/len(r) if len(r) and np.isfinite(r).all() else np.nan)
        self.factor = dict(sha256=sha256(np.asarray(increments, dtype="<f8").tobytes()).hexdigest(),
                           sessions=len(increments))
        self.counts = {}

    def world(self, name):
        return World(self, name)

    def finish(self, grid, dates):
        return dict(worlds=self.counts, U1=common.check_perturbation(self.packet, self.spec, dates, grid))


class World:
    def __init__(self, owner, name):
        self.owner, self.name = owner, name
        ids = owner.oracle.names
        self.owners = ({f"blind_{i}": k for i,k in enumerate(ids[::-1])} if name == "u6" else dict(zip(ids,ids)))
        self.offset = pd.Timedelta(days=863 if name == "u7" else 0)
        self.last, self.actual, self.seen = {}, {}, set()

    def observe_inputs(self, role, panels):
        o = self.owner
        prior = self.last.get(role, set())
        i, _ = keyed.check_panels(panels, self.owners, o.oracle, o.first, o.price, self.offset, prior, role)
        day = str(o.oracle.days[i].date())
        if role.removesuffix("C") not in o.rows.get(day, {}) or (day,role) in self.seen:
            raise ValueError("Unexpected entity-day observation")
        self.seen.add((day,role))
        if "prior" in panels:
            assert {self.owners[k] for k in panels["prior"]} == prior

    def observe_selection(self, role, panels, selected):
        o = self.owner
        day = str((panels["price"].index[-1]-self.offset).date())
        key = role.removesuffix("C")
        level = "control" if role.endswith("C") else "primary"
        if self.name == "normal":
            signed.check_tiers(panels, key, level, o.pairs[key], o.rows[day][key][level], selected)
        actual = {self.owners[k] for k in selected}
        i = o.oracle.positions[day]
        assert len(actual) == len(selected) and actual <= set(o.oracle.names[o.oracle.eligible[i] & ~o.oracle.blocked[i]])
        grid = self.actual.setdefault(role, {})
        if actual != self.last.get(role,set()):
            grid[day] = dict.fromkeys(actual, 1./o.spec["roles"][role]["slots"])
        self.last[role] = actual

    def verify_grid(self, grid, dates, factor):
        o = self.owner
        if factor != o.factor:
            raise ValueError("Independent stock market factor differs")
        assert set(grid) == set(o.spec["roles"])
        for role, formed in grid.items():
            if role in o.spec["base_roles"]:
                common.verify_passive(formed, o.spec["roles"][role], o.oracle, o.medians, dates)
            else:
                assert formed == self.actual[role]
        o.counts[self.name] = len(self.seen)

