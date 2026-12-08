"""Read-only research ownership; a historical ID alone is not a migration."""
from collections import Counter
from copy import deepcopy
import re

SCOPES = {'quant_research': '本工程研究', 'historical_reference': '历史参考', 'unverified': '归属待核'}


def sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def bound(ref):
    return isinstance(ref, dict) and bool(ref.get('path')) and sha(ref.get('sha256'))


def project_task(task):
    # Stored workflow identity proves which research system registered the task;
    # directory names, origin labels and successful outcomes cannot prove it.
    flow = task.get('flow_identity') or {}
    return (isinstance(flow, dict) and task.get('scope') in ('research', 'historical_supplement')
            and sha(task.get('mandate_sha256'))
            and all(sha(flow.get(k)) or sha(flow.get('checks:' + k))
                    for k in ('runner.py', 'continuity/session.py', 'adapters/storage.py')))


def comparison_scope(task, row):
    campaign = (row.get('kind') == 'campaign' and bound(row.get('plan_ref'))
                and bound(row.get('workload_ref')))
    trial = bool(row.get('trial_id')) and sha(row.get('plan_hash'))
    signed_delivery = (row.get('kind') == 'signed_historical_delivery'
                       and bound(row.get('result_ref')))
    # Older valid registrations lack a repeated mandate/account digest. The
    # owning task already binds the mandate; don't turn newer fields into a gate.
    if project_task(task) and sha(row.get('provider_id')) and (campaign or trial or signed_delivery):
        return 'quant_research'
    if row.get('binding_ref') or row.get('kind') == 'historical_import':
        return 'historical_reference'
    return 'unverified'


def assign_ownership(snapshot):
    tasks = {t['record_key']: t for t in snapshot['tasks']}
    by_id = {}
    for row in snapshot['comparisons']:
        row['research_scope'] = comparison_scope(tasks[row['record_key']], row)
        by_id.setdefault((row['lane'], row['candidate_id']), []).append(row)
    for item in snapshot['strategies']:
        rows = by_id.get((item['lane'], item['id']), [])
        owned = [r for r in rows if r['research_scope'] == 'quant_research']
        if owned:
            scope = 'quant_research'
        elif (not rows and item.get('native_definition')) or (
                rows and all(r['research_scope'] == 'historical_reference' for r in rows)):
            scope = 'historical_reference'
        else:
            scope = 'unverified'
        migrated = any(r.get('binding_ref') for r in owned)
        supplemented = any(tasks[r['record_key']].get('scope') == 'historical_supplement' for r in owned)
        label = ('旧策略迁入' if migrated else '历史补测' if supplemented else '本工程研究') if owned else SCOPES[scope]
        item.update(research_scope=scope, ownership_label=label,
                    ownership_evidence=[{'record_key': k, 'revision': tasks[k].get('revision'),
                                         'origin_workspace': tasks[k].get('origin_workspace')}
                                        for k in sorted({r['record_key'] for r in owned})])
    snapshot['scope_counts'] = {scope: sum(s['research_scope'] == scope for s in snapshot['strategies']) for scope in SCOPES}


def select_scope(snapshot, scope, *, workspace=None):
    """Recompute counts/coverage/rankings from the same selected evidence."""
    from .data import summarize
    from .lookahead import annotate_snapshot
    if scope not in SCOPES:
        raise ValueError('Unknown research scope')
    selected = deepcopy([s for s in snapshot['strategies'] if s.get('research_scope', 'unverified') == scope])
    keys = {(s['lane'], s['id']) for s in selected}
    rows = [r for r in snapshot['comparisons'] if (r['lane'], r['candidate_id']) in keys
            and r.get('research_scope', 'unverified') == scope]
    task_keys = {r['record_key'] for r in rows}
    tasks = [t for t in snapshot.get('tasks', []) if t['record_key'] in task_keys
             or (scope == 'quant_research' and project_task(t) and not t.get('comparison_count'))]
    task_counts = Counter(r['record_key'] for r in rows)
    tasks = [{**t, 'comparison_count': task_counts[t['record_key']]} for t in tasks]
    selected_task_keys = {t['record_key'] for t in tasks}
    out = {**snapshot, 'research_scope': scope, 'strategies': selected, 'comparisons': rows, 'tasks': tasks,
           'legacy': snapshot.get('legacy', []),
           'unmatched_deliveries': [d for d in snapshot.get('unmatched_deliveries', []) if d['record_key'] in selected_task_keys],
           'source_blockers': [b for b in snapshot.get('source_blockers', []) if (b['lane'], b['candidate_id']) in keys]}
    summarize(out)
    annotate_snapshot(out, workspace=workspace)
    return out
