"""R109 C2 formation-only experiment; no prices, fills or account results enter state."""
import math


VARIANTS = {
    'R01': 'same_only',
    'R02': 'successor_only',
    'R03': 'same_score_reclaim',
    'R04': 'successor_confirmation',
    'R05': 'reclaim_and_confirmation',
    'R06': 'successor_after_old_ineligible',
}


def leader(weights):
    if len(weights) > 1 or any(not math.isfinite(w) or w <= 0 for w in weights.values()):
        raise ValueError('Expected original single-seat positive D3 target or explicit empty event')
    return next(iter(weights), None)


def apply_reentry(parent, scores, variant):
    """Filter parent events, retaining every event and exact positive weights.

    `parent` contains *actual D3 formation targets*, including empty events.
    `scores` is the ungated parent score at those same closes. Last pre-exit
    identity always follows D3, never the candidate's delayed holdings or fills.
    """
    if variant not in (*VARIANTS, 'D3'):
        raise ValueError('Unknown frozen variant')
    if list(parent) != sorted(parent) or set(parent) != set(scores):
        raise ValueError('Chronological, complete formation inputs required')
    result, trace = {}, []
    prior_parent = prior_parent_day = old = old_day = None
    old_score = None
    waiting = False
    previous_reopening_leader = None
    episode = 0
    for day, weights in parent.items():
        current = leader(weights)
        exited = prior_parent is not None and current is None
        if exited:
            old, old_day = prior_parent, prior_parent_day
            old_score = scores[old_day].get(old)
            waiting = True
            previous_reopening_leader = None
            episode += 1
        branch = None if current is None or old is None else ('same' if current == old else 'successor')
        before = waiting
        q = scores[day].get(current) if current else None
        reclaim = (q is not None and old_score is not None and math.isfinite(q)
                   and math.isfinite(old_score) and q >= old_score)
        confirmed = current is not None and current == previous_reopening_leader
        old_current_q = scores[day].get(old) if old is not None else None
        relinquished = (old_current_q is not None and math.isfinite(old_current_q)
                        and old_current_q != -999.0 and old_current_q <= 0.)
        allowed = True
        if current is not None and waiting:
            same = branch == 'same'
            allowed = {
                'D3': True,
                'R01': same,
                'R02': not same,
                'R03': not same or reclaim,
                'R04': same or confirmed,
                'R05': reclaim if same else confirmed,
                'R06': same or relinquished,
            }[variant]
            if allowed:
                waiting = False
        result[day] = dict(weights) if allowed else {}
        trace.append(dict(day=day, episode=episode, parent_leader=current,
                          parent_exit=exited, parent_reopening=current is not None and prior_parent is None and old is not None,
                          last_pre_exit_leader=old, last_pre_exit_day=old_day,
                          last_pre_exit_score=old_score, current_score=q,
                          branch=branch, waiting_before=before, waiting_after=waiting,
                          score_reclaimed=reclaim, consecutive_open_leader=confirmed,
                          admitted=current is not None and before and allowed,
                          blocked=current is not None and not allowed,
                          target=result[day]))
        if variant == 'R06':
            trace[-1].update(old_current_q=old_current_q, old_score_ineligible=relinquished)
        # A real empty event breaks confirmation. It never erases the exit identity.
        previous_reopening_leader = current
        prior_parent, prior_parent_day = current, day
    return result, trace
