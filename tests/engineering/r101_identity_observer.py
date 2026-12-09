"""Independent keyed readback at the R101 formation boundary."""
import inspect
from hashlib import sha256
from math import fsum
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

import r100_identity_observer as prior
import test_dynamic_stock_r98 as keyed
import test_dynamic_stock_r99 as common
import test_dynamic_stock_r101 as signed
from quant_research_signal_runtime import dynamic_stock_round as runtime
from quant_research_signal_runtime.dynamic_stock_execution import file_reference


class R101Identity(prior.R100Identity):
    @staticmethod
    def dependencies():
        modules = [prior, keyed, common, signed, signed.s]
        return {str(p):file_reference(p) for p in [
            Path(__file__), *(Path(inspect.getfile(m)) for m in modules),
            signed.PROPOSAL, signed.PROPOSAL.with_name("feature-audit.json")]}

    @staticmethod
    def verify_evidence(evidence, spec, cohort):
        count = signed.signed_audit()["cohorts"][cohort]["formation_count"] * 10
        assert evidence["worlds"] == dict.fromkeys(("normal","prefix","u6","u7"),count)
        assert set(evidence["U1"]["affected"]) == set(spec["candidate_roles"])

    def __call__(self, packet, spec, cohort):
        if not __debug__:
            raise ValueError("R101 requires assertion-enabled Python")
        refs = signed.signed_audit()["frozen_inputs"]
        for field,key in [("packet","packet"),("action_adjudications_ref","action"),
                          ("halt_adjudications_ref","halt"),("face_values_ref","face")]:
            assert spec[field] == refs[key]
        source_key = tuple(refs[k]["sha256"] for k in sorted(refs))
        if getattr(self, "_source_key", None) != source_key:
            self.oracle = keyed.KeyedSource(packet)
            days = set()
            for start,end in spec["periods"].values():
                calendar = [d for d in packet.calendar if start <= d <= end]
                for role in spec["base_roles"]:
                    days.update(calendar[:-1:spec["roles"][role]["step"]])
            self.medians = common.median_amounts(packet, self.oracle, days)
            self._source_key = source_key
        return Cohort(packet, spec, cohort, self.oracle, self.medians)


class Cohort:
    def __init__(self, packet, spec, cohort, oracle, medians):
        self.packet, self.spec, self.oracle, self.medians = packet, spec, oracle, medians
        start,end = spec["periods"][cohort]
        dates = [d for d in packet.calendar if start <= d <= end]
        self.formations = set(dates[:-1:20])
        begin = oracle.positions[start]
        first_month = oracle.days[max(0,begin-80)].to_period("M")
        self.first = oracle.days.searchsorted(first_month.start_time)
        self.price = oracle.values["price"][self.first:oracle.positions[end]+1].copy()
        factors = [np.nan]
        for i in range(1,len(self.price)):
            halted = oracle.halted[self.first+i]
            self.price[i,halted] = self.price[i-1,halted]
            members = oracle.eligible[self.first+i-1]
            r = np.log(self.price[i,members] / self.price[i-1,members])
            factors.append(fsum(r)/len(r) if len(r) and np.isfinite(r).all() else np.nan)
        self.factor = dict(sha256=sha256(np.asarray(factors,dtype="<f8").tobytes()).hexdigest(),sessions=len(factors))
        self.counts = {}

    def world(self, name):
        return World(self,name)

    def finish(self, grid, dates):
        through = dates[0]
        # Select the first post-cutoff active formation per arm before perturbing.
        affected = {r:next(d for d,w in sorted(grid[r].items()) if d>through and w)
                    for r in self.spec["candidate_roles"]}
        end = dates[dates.index(max(affected.values()))+1]
        aligned = self.packet.aligned_days
        def altered(*args):
            for day,frame in aligned(*args):
                if day > through:
                    frame = frame.assign(circ_mv=-1.)
                yield day,frame
        with patch.object(self.packet,"aligned_days",altered):
            _,shocked,_ = runtime.prepare_cohort(self.packet,self.spec["packet"],None,start=through,end=end,
                roles=self.spec["roles"],boards=["main"],face_values=self.spec["face_values"])
        for role in grid:
            assert shocked[role].get(through,{}) == grid[role].get(through,{})
        for role,day in affected.items():
            state = {}
            for date,weights in sorted(shocked[role].items()):
                if date <= day:
                    state = weights
            assert not state and grid[role][day]
        return dict(worlds=self.counts,U1=dict(through=through,end=end,affected=affected))


class World(prior.World):
    def observe_inputs(self, role, panels):
        o = self.owner
        previous = self.last.get(role,set())
        i,_ = keyed.check_panels(panels,self.owners,o.oracle,o.first,o.price,self.offset,previous,role)
        day = str(o.oracle.days[i].date())
        assert len(panels["price"]) == 81 and day in o.formations and (day,role) not in self.seen
        self.seen.add((day,role))

    def observe_selection(self, role, panels, selected):
        o = self.owner
        if self.name == "normal":
            assert set(selected) == signed.expected(role,panels)
        actual = {self.owners[k] for k in selected}
        day = str((panels["price"].index[-1]-self.offset).date())
        i = o.oracle.positions[day]
        assert len(actual) == len(selected) and actual <= set(o.oracle.names[o.oracle.eligible[i] & ~o.oracle.blocked[i]])
        grid = self.actual.setdefault(role,{})
        if actual != self.last.get(role,set()):
            grid[day] = dict.fromkeys(actual,1/5)
        self.last[role] = actual
