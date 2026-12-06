"""Unified discovery and exact evidence access for both research repositories."""
import json
from pathlib import Path
from .central import CentralStore, published_memory, check
from .storage import write_json, file_hash
from ..core.knowledge import search_memory


def continuity_context(store, lane):
    """Keep live Base blockers visible beside frozen published search results."""
    if not lane:
        return None
    with store.connection() as con, con.cursor() as cursor:
        cursor.execute(f'SELECT 1 FROM {store.prefix}event WHERE stream_key=%s LIMIT 1', ('lane:'+lane,))
        if cursor.fetchone() is None:
            return None
    from ..continuity.central_ledger import MySQLResearchLedger
    handoff = MySQLResearchLedger(lane, store=store).handoff()
    return {key:handoff[key] for key in ['lane','mode','mandate_sha256','ledger_sha256',
        'next_round','next_reason','next_action','resume_condition','budget_remaining','last_outcomes']}


def search_continuous_trials(snapshot, *, query='', limit=10):
    """Recall old development/failure evidence beyond the five latest outcomes.

    This projection is discovery only. It never publishes a strategy decision,
    hides a failed repair parent, or promotes a diagnostic to a full evaluation.
    """
    state = snapshot['state']; matches = []; needle = query.casefold()
    for trial_id, trial in reversed(list(state['trials'].items())):
        direction = state['directions'].get(trial['direction_id'], {})
        reflection = trial.get('reflection') or {}
        fields = {key:trial.get(key) for key in ['experiment','expected','falsifier','memory_application','outcome']}
        fields.update(trial_id=trial_id, direction=direction, reflection=reflection,
                      reflections=trial.get('reflections', []))
        if needle and needle not in json.dumps(fields, ensure_ascii=False).casefold():
            continue
        matches.append({'trial_id':trial_id, 'direction_id':trial['direction_id'],
            'status':trial['status'], 'stage':trial.get('stage'), 'kind':trial['kind'],
            'repair_of':trial.get('repair_of'), 'experiment':trial.get('experiment'),
            'mechanism':direction.get('mechanism'), 'plan_hash':trial.get('plan_hash'),
            'finding':(trial.get('outcome') or {}).get('finding'),
            'evidence_refs':(trial.get('outcome') or {}).get('evidence_refs', []),
            'reflection':reflection, 'comparison_allowed':False, 'deployment_allowed':False})
        if len(matches) >= max(1,min(int(limit),50)):
            break
    return {'lane':state['lane'], 'ledger_sha256':snapshot['sha256'],
        'source':'shared_mysql_lane', 'matches':matches,
        'coverage':'Bounded lexical trial/direction/reflection search; a match is related evidence, not duplicate-definition proof or promotion.'}


def continuous_trial_search(store, lane, *, query='', limit=10):
    if not lane:
        return None
    with store.connection() as con, con.cursor() as cursor:
        cursor.execute(f'SELECT 1 FROM {store.prefix}event WHERE stream_key=%s LIMIT 1', ('lane:'+lane,))
        if cursor.fetchone() is None:
            return None
    from ..continuity.central_ledger import MySQLResearchLedger
    return search_continuous_trials(MySQLResearchLedger(lane, store=store).status(), query=query, limit=limit)


def configure(sub):
    p = sub.add_parser('storage',help='Shared research authority and archive evidence')
    p.add_argument('action',choices=['status','search','document','source','object','restore','export'])
    p.add_argument('--lane'); p.add_argument('--query',default=''); p.add_argument('--limit',type=int,default=10)
    p.add_argument('--run'); p.add_argument('--name'); p.add_argument('--sha256')
    p.add_argument('--out',type=Path)
    p.add_argument('--clock-task', help='Attribute this search to an active local research task')


def dispatch(args):
    store = CentralStore()
    if args.action == 'search':
        from .order_timing import stage, task_timer
        from .storage import timing_context
        context = timing_context()
        task = getattr(args, 'clock_task', None) or context.get('root_run_id')
        lane = context.get('root_lane') or args.lane
        with stage(task_timer(task, lane), 'history_search'):
            return _search(args, store)
    if args.action == 'document':
        check(args.run and args.name,'document needs --run and --name')
        return store.legacy_document(args.run,args.name)
    if args.action == 'object':
        check(args.sha256,'object needs --sha256')
        return {'sha256':args.sha256,'verified_path':str(store.resolve(args.sha256))}
    if args.action == 'source':
        check(args.name,'source needs --name, including its source namespace')
        return {'source':args.name,'versions':store.source_versions(args.name),'selection':'Use the evidence hash of the relevant research version; do not guess latest.'}
    if args.action == 'restore':
        check(args.sha256 and args.out,'restore needs --sha256 and --out')
        return store.restore_tree(args.sha256,args.out)
    if args.action == 'export':
        check(args.out and not args.out.exists(),'export needs a new --out path')
        data = store.export();args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        return {'path':str(args.out),'sha256':data['sha256'],'tables':{k:len(v) for k,v in data['tables'].items()}}
    data = store.export()
    return {'source':'shared_mysql','tables':{k:len(v) for k,v in data['tables'].items()},
            'archive_root':str(store.archive_root),'snapshot_sha256':data['sha256']}


def _search(args, store):
    memory = published_memory(offline=False)
    result = {'source':'shared_mysql','current':search_memory(memory,query=args.query,lane=args.lane,limit=args.limit),
            'legacy':store.legacy_search(query=args.query,lane=args.lane,limit=args.limit),
            'continuous':continuous_trial_search(store,args.lane,query=args.query,limit=args.limit),
            'documents':store.search_documents(query=args.query,lane=args.lane,run_id=args.run,limit=args.limit),
            'continuity_context':continuity_context(store,args.lane),
            'memory_revision':memory['source_sha256']}
    if args.out:
        write_json(args.out, result)
        context = result['continuity_context']
        if context is not None:
            # Full outcomes remain in the referenced file. In AER these
            # can contain entire account targets, so even five are large.
            context = {**context, 'last_outcomes': [
                {'trial_id': row['trial_id'],
                 'status': (row.get('outcome') or {}).get('status'),
                 'finding_status': ((row.get('outcome') or {}).get('finding') or {}).get('status')}
                for row in context.get('last_outcomes', [])]}
        return {'source': result['source'], 'result_ref': {'path': str(args.out.resolve()),
                'sha256': file_hash(args.out)}, 'memory_revision': result['memory_revision'],
                'continuity_context': context}
    return result
