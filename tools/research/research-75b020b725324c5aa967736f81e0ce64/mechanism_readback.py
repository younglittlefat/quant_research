"""Read realized formation characteristics from the frozen continuous signal calls."""
from collections import defaultdict
from sys import argv
from threading import setprofile

from quant_research.core.experiment import canonical_hash
from ops.backtest_service.dynamic_stock_orders import role_rules, supplement_packs
from quant_research_signal_runtime import dynamic_stock_round as runtime

from .stage12c import ROOT, read, save, stock


def observe(cohort=stock.CONT):
    spec = read(ROOT / "protocol-freeze.json")
    roles = role_rules(spec)
    records = defaultdict(dict)
    names = {fn.__code__: fn.__name__ for fn in runtime.stock_functions(roles).values()}
    # The service loads verified source bytes on each formation. Code objects
    # compare structurally, including filename and first line, across loads.
    def capture(frame, event, result):
        if event != "return" or frame.f_code.co_name not in ("pullback", "cooling", "candle_recovery", "support_hold"):
            return
        code = frame.f_code
        if code not in names:
            return
        v = frame.f_locals
        day = v["price"].index[-1].date().isoformat()
        index = list(result)
        prior = v["prior"]
        new = [s for s in index if s not in prior]
        row = dict(seats=index, new=new, exits=len(prior-set(index)))
        name = names[code]
        if name == "pullback":
            layer = v["pool"] & v["recent"].lt(0) & v["ratio"].lt(v["contraction"])
            row.update(priority=int(layer.loc[index].sum()), available_priority=int(layer.sum()))
        if name == "cooling":
            row.update(below_one=int(v["relative"].loc[index].lt(1).sum()))
        if name == "candle_recovery":
            shape_rank = v["shape"].where(v["pool"]).rank(ascending=False, method="max")
            drift_rank = v["drift"].where(v["pool"]).rank(ascending=False, method="max")
            row.update(shape_rank_sum=float(shape_rank.loc[index].sum()), drift_rank_sum=float(drift_rank.loc[index].sum()))
        if name == "support_hold":
            row.update(breakout_entries=int(v["breakout"].loc[new].ge(1).sum()))
        records[(name, v["control"])][day] = row

    with stock.ServiceClient() as client:
        ledger = stock.MySQLResearchLedger("trend_following", workspace=stock.Path.cwd())
        inputs = stock.RoundInputs(ROOT / "studies", ledger, client)
        packet = spec["packet"]
        packs = supplement_packs(spec, inputs.resolve, {})
        with runtime.verified_packet(inputs.resolve(packet), packet, **packs) as source:
            setprofile(capture)
            try:
                _, grids, _ = runtime.prepare_cohort(source, packet, None, start=spec["periods"][cohort][0],
                    end=spec["periods"][cohort][1], roles=roles, face_values=spec["face_values"], workers=2)
            finally:
                setprofile(None)
    frozen_grid = ROOT / "studies" / (cohort+"-grid.json")
    if frozen_grid.exists():
        assert grids == read(frozen_grid)
    rows = {}
    for name, num in (("pullback", 2), ("cooling", 3), ("candle_recovery", 4), ("support_hold", 5)):
        role = f"TS95-{num:02d}"
        a, b = records[name, False], records[name, True]
        assert a and a.keys() == b.keys()
        for arm, events in ((role, a), (role+"-control", b)):
            prev = set()
            replayed = {}
            for day, row in sorted(events.items()):
                seats = set(row["seats"])
                if seats != prev:
                    replayed[day] = dict.fromkeys(seats, 1/roles[arm]["slots"])
                prev = seats
            assert replayed == grids[arm]
        rows[role] = {"candidate": a, "control": b}
    filename = "mechanism-readback.json" if cohort == stock.CONT else cohort+"-mechanism-readback.json"
    save(ROOT / filename, dict(cohort=cohort, events=rows,
         grid_sha256=canonical_hash(grids)))


if __name__ == "__main__":
    for cohort in argv[1:] or [stock.CONT]:
        observe(cohort)
