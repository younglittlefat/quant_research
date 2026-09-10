"""Unified discovery and exact evidence access for both research repositories."""
import json
from pathlib import Path
from .central import CentralStore, published_memory, check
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


def configure(sub):
    p = sub.add_parser('storage',help='Shared research authority and archive evidence')
    p.add_argument('action',choices=['status','search','document','source','object','restore','export'])
    p.add_argument('--lane'); p.add_argument('--query',default=''); p.add_argument('--limit',type=int,default=10)
    p.add_argument('--run'); p.add_argument('--name'); p.add_argument('--sha256')
    p.add_argument('--out',type=Path)


def dispatch(args):
    store = CentralStore()
    if args.action == 'search':
        memory = published_memory(offline=False)
        return {'source':'shared_mysql','current':search_memory(memory,query=args.query,lane=args.lane,limit=args.limit),
                'legacy':store.legacy_search(query=args.query,lane=args.lane,limit=args.limit),
                'continuity_context':continuity_context(store,args.lane),
                'memory_revision':memory['source_sha256']}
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
