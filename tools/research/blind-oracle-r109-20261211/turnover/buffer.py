"""Apply one frozen boundary policy to each original C03 formation event."""
from collections import Counter
from math import isfinite


RULES = {
    "T01": "unique third place",
    "T02": "rank <= 4; at most one consecutive grace for this incumbent",
    "T03": "rank <= 4; no consecutive grace for the same incumbent and challenger",
    "T04": "rank <= 4; challenger minus incumbent score < leader minus challenger score",
    "T05": "rank <= 4; challenger had valid prior session rank > 2",
}


def select(rule, parent, previous, last_pair, ranked, weights, tradable, prior_rank):
    """ranked contains the original eligible cross-section, including the -999 sentinel."""
    if rule not in RULES:
        raise ValueError(rule)
    target = dict(parent)
    audit = {"reason": "original", "pair": None}
    if len(parent) != 2:
        return target, audit
    symbols = sorted(parent, key=lambda code: ranked[code][0])
    leader, entrant = symbols
    if [ranked[s][0] for s in symbols] != [1, 2] or any(ranked[s][1] == -999 for s in symbols):
        return target, audit
    if entrant in previous or entrant not in tradable:
        return target, audit
    limit = 3 if rule == "T01" else 4
    near = [s for s in previous if s not in parent and s in ranked and 2 < ranked[s][0] <= limit]
    if not near:
        return target, audit
    incumbent = min(near, key=lambda s: ranked[s][0])
    rank, score = ranked[incumbent]
    audit.update(incumbent=incumbent, challenger=entrant, rank=rank)
    counts = Counter(r for r, _ in ranked.values())
    if counts[rank] != 1 or incumbent not in tradable or score == -999:
        audit["reason"] = "ambiguous_or_ineligible"
        return target, audit
    gap = ranked[entrant][1] - score
    lead = ranked[leader][1] - ranked[entrant][1]
    old_rank = prior_rank.get(entrant)
    pair = (incumbent, entrant)
    accept = {
        "T01": True,
        "T02": last_pair is None or last_pair[0] != incumbent,
        "T03": last_pair != pair,
        "T04": gap < lead,
        "T05": old_rank is not None and old_rank > 2,
    }[rule]
    audit.update(challenger_gap=gap, leader_gap=lead, prior_challenger_rank=old_rank,
                 reason="retained" if accept else "policy_replace")
    if accept:
        value = weights[incumbent]
        if not isfinite(value) or not 0 < value <= 0.5:
            raise ValueError("Invalid recomputed incumbent weight")
        del target[entrant]
        target[incumbent] = value
        audit["pair"] = pair
    return target, audit


def counterexamples():
    ranked = {"A": (1, 8.), "B": (2, 5.), "C": (3, 4.), "D": (4, 2.)}
    weights = {"A": .42, "B": .5, "C": .31, "D": .45}
    parent, prev = {"A": .42, "B": .5}, {"C": .48, "D": .45}
    def run(rule="T01", grid=parent, state=prev, pair=None, ranks=ranked, tradable=None, prior=None):
        return select(rule, grid, state, pair, ranks, weights, set(ranked) if tradable is None else tradable,
                      {"B": 4} if prior is None else prior)
    buffered, first = run()
    assert buffered == {"A": .42, "C": .31}
    for rule in RULES:
        assert run(rule, grid={})[0] == {}
        assert run(rule, state={})[0] == parent
        assert run(rule, grid={"A": .42})[0] == {"A": .42}
        assert run(rule, ranks={**ranked, "A": (2, 5.)})[0] == parent
        assert run(rule, ranks={**ranked, "C": (4, 2.)})[0] == parent
        assert run(rule, ranks={**ranked, "C": (3, -999.)})[0] == parent
        assert run(rule, tradable={"A", "B", "D"})[0] == parent
        assert run(rule, tradable={"A", "C", "D"})[0] == parent
    assert run("T02", state=buffered, pair=first["pair"])[0] == parent
    assert run("T03", state=buffered, pair=first["pair"])[0] == parent
    assert run("T03", state=buffered, pair=("C", "D"))[0] == buffered
    assert run("T04", ranks={**ranked, "A": (1, 6.)})[0] == parent
    assert run("T05", prior={})[0] == parent
    assert run("T05", prior={"B": 2})[0] == parent
    return dict(previous=prev, immediate=parent, retained=buffered, next_same_challenger=parent,
                halted_or_missing_or_tied=parent, exit={}, after_cash=parent)
