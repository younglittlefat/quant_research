"""Archive readback, temporary-file cleanup and timing projection at closeout.

These commands replace hand-written closeout code seen in research rounds.
They add no financial rule and never delete a file: cleanup moves only files
whose bytes match an archived manifest, into a new directory under the
cleanup root, and records a plan, a move receipt and a SHA verification.

    python -m quant_research_signal_runtime.closeout archive-readback --root DIR --readback-root DIR --receipt FILE
    python -m quant_research_signal_runtime.closeout cleanup-plan --spec FILE
    python -m quant_research_signal_runtime.closeout cleanup-move --plan FILE
    python -m quant_research_signal_runtime.closeout cleanup-verify --plan FILE
    python -m quant_research_signal_runtime.closeout timing --session FILE --output FILE
    python -m quant_research_signal_runtime.closeout closeout-template --session FILE --root DIR --output FILE
    python -m quant_research_signal_runtime.closeout doc-links FILE.md ...
"""
import argparse
import json
from pathlib import Path, PurePosixPath
import shutil
import sys
import time

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require

CLEANUP_ROOT = Path(r'D:\cleanup')


def reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _new_file(path, what):
    path = Path(path).resolve()
    require(not path.exists(), what+' already exists; keep the earlier file', path=str(path))
    return path


def _object_columns(store):
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute('SHOW COLUMNS FROM '+store.prefix+'object')
        columns = [row[0] for row in cursor.fetchall()]
    # Reference bytes and archive object byte_size are different fields; check the schema first.
    require('byte_size' in columns, 'unexpected archive object schema', columns=columns)
    return columns


def _manifest(path):
    manifest = read_json(Path(path))
    require(manifest.get('schema') == 1 and isinstance(manifest.get('files'), dict),
            'unexpected archive manifest schema', path=str(path))
    return manifest


def archive_readback(store, roots, readback_root, receipt):
    """Archive each tree, restore it to a new directory and compare every byte count and SHA."""
    roots = [Path(root).resolve() for root in roots]
    require(roots and len({root.name for root in roots}) == len(roots), 'archive roots need distinct directory names')
    readback_root = Path(readback_root).resolve()
    targets = [readback_root/root.name for root in roots]
    for root, target in zip(roots, targets):
        require(root.is_dir(), 'archive root is not a directory', root=str(root))
        require(not target.exists(), 'readback destination already exists; keep the earlier copy', path=str(target))
        require(not target.is_relative_to(root), 'readback must stay outside the archived tree', root=str(root))
    receipt = _new_file(receipt, 'archive receipt')
    started = time.perf_counter()
    rows = []
    with store.batch_connections():
        columns = _object_columns(store)
        for root, target in zip(roots, targets):
            archive = store.freeze_tree(root)
            restored = store.restore_tree(archive['sha256'], target)
            manifest = _manifest(archive['path'])
            total = 0
            for name, item in manifest['files'].items():
                path = target/name
                require(path.stat().st_size == item['byte_size'] and file_hash(path) == item['sha256'],
                        'archive readback differs', file=name)
                total += item['byte_size']
            rows.append({'root': str(root), 'archive': archive, 'restored': restored,
                         'files': len(manifest['files']), 'bytes': total})
        body = {'schema': 'archive_readback_v1', 'roots': rows, 'readback_root': str(readback_root),
                'object_columns': columns, 'files': sum(row['files'] for row in rows),
                'bytes': sum(row['bytes'] for row in rows), 'seconds': time.perf_counter()-started}
        write_json(receipt, body)
        staged = store.stage_object(receipt)
        store.register_objects([staged])
        store.resolve(staged['sha256'])
    return {**body, 'receipt_ref': reference(receipt)}


def _receipt_paths(plan):
    plan = Path(plan)
    base = plan.stem[:-len('-plan')] if plan.stem.endswith('-plan') else plan.stem
    return plan.with_name(base+'-move-receipt.json'), plan.with_name(base+'-complete.json')


def cleanup_plan(*, sources, destination_root, plan_path, guard_files=(), guard_terms=(),
                 cleanup_root=CLEANUP_ROOT, store=None):
    """Map archived files to a new cleanup directory after checking every source byte.

    Each source names a directory, the archive manifest that lists its files, a
    destination label and optionally the first path parts to include. Guard files
    are active configurations that must not mention any guard term.
    """
    cleanup_root = Path(cleanup_root).resolve()
    destination = Path(destination_root).resolve()
    require(destination.is_relative_to(cleanup_root) and destination != cleanup_root,
            'cleanup destination must be a new directory under the cleanup root', cleanup_root=str(cleanup_root))
    require(not destination.exists(), 'cleanup destination already exists; choose a new directory')
    plan_path = _new_file(plan_path, 'cleanup plan')
    require(sources, 'cleanup needs at least one archived source')
    for guard in guard_files:
        text = Path(guard).read_text(encoding='utf-8')
        hits = sorted(term for term in guard_terms if term in text)
        require(not hits, 'active configuration mentions a cleanup member', file=str(guard), terms=hits)
    rows, records, targets = [], [], set()
    for index, source in enumerate(sources):
        unknown = set(source) - {'root', 'manifest', 'label', 'members'}
        require(not unknown, 'unknown cleanup source keys', source=index, keys=sorted(unknown))
        root = Path(source['root']).resolve()
        label = PurePosixPath(source['label'])
        require(str(label) not in ('', '.') and not label.is_absolute() and '..' not in label.parts and
                '\\' not in source['label'] and ':' not in source['label'], 'unsafe cleanup label', source=index)
        manifest_path = Path(source['manifest']).resolve()
        digest = file_hash(manifest_path)
        if store is not None:
            store.resolve(digest)  # Only archived trees are moved out of their roots.
        manifest = _manifest(manifest_path)
        members = set(source.get('members') or ())
        matched = set()
        for name, item in sorted(manifest['files'].items()):
            first = PurePosixPath(name).parts[0]
            if members and first not in members:
                continue
            matched.add(first)
            old, new = (root/name).resolve(), (destination/label/name).resolve()
            require(old.is_relative_to(root) and new.is_relative_to(destination), 'cleanup path escapes its root', file=name)
            require(old.is_file() and old.stat().st_size == item['byte_size'] and file_hash(old) == item['sha256'],
                    'cleanup source differs from its archived manifest', file=str(old))
            require(new not in targets, 'two cleanup files map to one destination', file=str(new))
            targets.add(new)
            rows.append({'source': str(old), 'destination': str(new), 'sha256': item['sha256'], 'bytes': item['byte_size']})
        require(not members - matched, 'cleanup members not found in the manifest', source=index,
                members=sorted(members - matched))
        records.append({'root': str(root), 'label': str(label), 'manifest': str(manifest_path),
                        'manifest_sha256': digest, 'members': sorted(members) or None})
    plan = {'schema': 'cleanup_plan_v1', 'source_roots': sorted({row['root'] for row in records}),
            'sources': records, 'destination_root': str(destination), 'files': rows, 'count': len(rows),
            'bytes': sum(row['bytes'] for row in rows), 'guard_files': [str(Path(p).resolve()) for p in guard_files],
            'guard_terms': sorted(guard_terms), 'archive_checked': store is not None}
    write_json(plan_path, plan)
    return {'plan_ref': reference(plan_path), 'files': plan['count'], 'bytes': plan['bytes'],
            'destination_root': plan['destination_root']}


def _plan(plan_path):
    plan = read_json(Path(plan_path))
    require(plan.get('schema') == 'cleanup_plan_v1', 'unknown cleanup plan schema')
    roots = [Path(root).resolve() for root in plan['source_roots']]
    destination = Path(plan['destination_root']).resolve()
    for entry in plan['files']:
        old, new = Path(entry['source']).resolve(), Path(entry['destination']).resolve()
        require(any(old.is_relative_to(root) for root in roots) and new.is_relative_to(destination),
                'cleanup path escaped its intended roots', file=entry['source'])
    return plan, destination


def cleanup_move(plan_path):
    """Move planned files; a rerun continues after files already moved with the planned size."""
    plan, destination = _plan(plan_path)
    receipt, _ = _receipt_paths(plan_path)
    _new_file(receipt, 'cleanup move receipt')
    pending, already = [], 0
    for entry in plan['files']:
        old, new = Path(entry['source']), Path(entry['destination'])
        if not old.exists() and new.is_file() and new.stat().st_size == entry['bytes']:
            already += 1
            continue
        require(old.is_file() and old.stat().st_size == entry['bytes'], 'cleanup source missing or changed', file=str(old))
        require(not new.exists(), 'cleanup destination already exists', file=str(new))
        pending.append((old, new))
    started = time.perf_counter()
    for old, new in pending:
        new.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(old), str(new))
    copy = destination/Path(plan_path).name
    if not copy.exists():
        shutil.copyfile(plan_path, copy)
    body = {'files': len(plan['files']), 'moved_now': len(pending), 'moved_before': already, 'bytes': plan['bytes'],
            'destination': str(destination), 'move_seconds': time.perf_counter()-started,
            'plan_ref': reference(plan_path), 'status': 'moved_pending_sha_verification'}
    write_json(receipt, body)
    return {**body, 'receipt_ref': reference(receipt)}


def cleanup_verify(plan_path, *, store=None, workspace='.'):
    """Check that every source is gone and every moved file keeps its SHA, then archive the receipts."""
    plan, destination = _plan(plan_path)
    receipt, complete = _receipt_paths(plan_path)
    require(Path(receipt).is_file(), 'run cleanup-move before verification')
    _new_file(complete, 'cleanup verification receipt')
    started = time.perf_counter()
    for entry in plan['files']:
        old, new = Path(entry['source']), Path(entry['destination'])
        require(not old.exists() and new.is_file() and new.stat().st_size == entry['bytes'] and
                file_hash(new) == entry['sha256'], 'cleanup verification differs', file=entry['source'])
    body = {'status': 'verified', 'files': plan['count'], 'bytes': plan['bytes'], 'destination_root': str(destination),
            'plan_ref': reference(plan_path), 'move_receipt_ref': reference(receipt),
            'seconds': time.perf_counter()-started}
    write_json(complete, body)
    refs = [body['plan_ref'], body['move_receipt_ref'], reference(complete)]
    archived = None
    if store is not None:
        with store.batch_connections():
            archived = store.archive_evidence(refs, workspace)
    return {**body, 'complete_ref': refs[-1], 'archived': archived}


def timing(session_path, output):
    """Project a task's timing logs with the existing aggregator; the projection wraps the task record."""
    from quant_research.adapters.research_efficiency import summarize
    from quant_research.continuity.session import task_logs
    output = _new_file(output, 'timing projection')
    body = _session(session_path)
    logs = task_logs(body, session_path)
    summary = summarize(logs)
    write_json(output, summary)
    return {'run_id': body['run_id'], 'logs': len(logs), 'attempts': len(summary['attempts']),
            'incomplete': len(summary['incomplete']), 'output_ref': reference(output)}


def _session(session_path):
    body = read_json(Path(session_path))
    body = body.get('record', body)
    require('run_id' in body and 'timing_path' in body, 'session file lacks run_id/timing_path', keys=sorted(body))
    return body


def closeout_template(*, session_path, output, roots=(), files=(), archive_receipts=(),
                      suffixes=('.json', '.log', '.xml'), workspace='.'):
    """Write a research closeout draft: evidence references and changed-document entries.

    Evidence is every file with the given suffixes directly in each root, the
    named files, the manifests listed by archive receipts and the task's earlier
    timing logs. The researcher writes the conclusion and each document's purpose
    and retention reason; closeout rejects the draft until they are written.
    """
    from quant_research.continuity.documents import git_documents
    from quant_research.continuity.session import task_logs
    output = _new_file(output, 'closeout draft')
    body = _session(session_path)
    paths = {Path(path) for path in files}
    for root in roots:
        paths.update(path for path in Path(root).iterdir() if path.is_file() and path.suffix in suffixes)
    for receipt in archive_receipts:
        data = read_json(Path(receipt))
        rows = [*data.get('roots', []), *data.get('releases', [])]
        require(rows, 'archive receipt lists no archived tree', receipt=str(receipt))
        paths.update(Path(row['archive']['path']) for row in rows)
    active = {Path(body['timing_path']).resolve(), (Path(session_path).parent/'timing-links.jsonl').resolve()}
    paths.update(Path(path) for path in task_logs(body, session_path) if Path(path).resolve() not in active)
    resolved = sorted({path.resolve() for path in paths} - {output})
    missing = [str(path) for path in resolved if not path.is_file()]
    require(not missing, 'closeout evidence files are missing', files=missing)
    baseline = body.get('document_baseline') or {}
    changed = {} if not baseline.get('head') else {
        name: digest for name, digest in git_documents(Path(workspace), baseline['head'])['files'].items()
        if baseline.get('files', {}).get(name) != digest}
    draft = {'evidence_refs': [reference(path) for path in resolved], 'conclusion': '',
             'document_metadata': {name: {'status': 'current', 'purpose': '', 'retention_reason': ''}
                                   for name in sorted(changed)}}
    write_json(output, draft)
    return {'draft_ref': reference(output), 'evidence_refs': len(resolved), 'documents': sorted(changed),
            'to_write': ['conclusion', *[name+': purpose/retention_reason' for name in sorted(changed)]]}


def document_links(paths):
    """List relative Markdown links whose target file does not exist."""
    import re
    missing = []
    for path in paths:
        path = Path(path)
        for link in re.findall(r'\]\(([^)\s]+)\)', path.read_text(encoding='utf-8')):
            target = re.sub(r':\d+$', '', link.split('#', 1)[0])  # file.py:42 names a line
            if '://' in link or link.startswith(('#', 'mailto:')) or not target:
                continue
            if not (path.parent/target).exists():
                missing.append({'file': str(path), 'link': link})
    return {'files': len(paths), 'missing_links': missing}


def _store():
    from quant_research.adapters.central import CentralStore
    return CentralStore()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    archive = commands.add_parser('archive-readback', help='archive trees and verify a full readback')
    archive.add_argument('--root', type=Path, action='append', required=True)
    archive.add_argument('--readback-root', type=Path, required=True)
    archive.add_argument('--receipt', type=Path, required=True)
    planning = commands.add_parser('cleanup-plan', help='map archived temporary files to a cleanup directory')
    planning.add_argument('--spec', type=Path, required=True,
                          help='JSON with sources, destination_root, plan_path and optional guard_files/guard_terms')
    moving = commands.add_parser('cleanup-move', help='move the planned files')
    moving.add_argument('--plan', type=Path, required=True)
    verifying = commands.add_parser('cleanup-verify', help='verify moved files and archive the receipts')
    verifying.add_argument('--plan', type=Path, required=True)
    verifying.add_argument('--workspace', type=Path, default=Path('.'))
    timed = commands.add_parser('timing', help='write the timing summary of one task projection')
    timed.add_argument('--session', type=Path, required=True)
    timed.add_argument('--output', type=Path, required=True)
    drafting = commands.add_parser('closeout-template', help='write a closeout draft with evidence and document entries')
    drafting.add_argument('--session', type=Path, required=True)
    drafting.add_argument('--output', type=Path, required=True)
    drafting.add_argument('--root', type=Path, action='append', default=[])
    drafting.add_argument('--file', type=Path, action='append', default=[])
    drafting.add_argument('--archive-receipt', type=Path, action='append', default=[])
    drafting.add_argument('--workspace', type=Path, default=Path('.'))
    linking = commands.add_parser('doc-links', help='list broken relative links in Markdown files')
    linking.add_argument('paths', type=Path, nargs='+')
    args = parser.parse_args(argv)
    if args.command == 'doc-links':
        result = document_links(args.paths)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result['missing_links'] else 0
    if args.command == 'archive-readback':
        result = archive_readback(_store(), args.root, args.readback_root, args.receipt)
        result = {key: value for key, value in result.items() if key != 'roots'}
    elif args.command == 'cleanup-plan':
        spec = read_json(args.spec)
        unknown = set(spec) - {'sources', 'destination_root', 'plan_path', 'guard_files', 'guard_terms', 'cleanup_root'}
        if unknown:
            parser.error(f'unknown cleanup spec keys {sorted(unknown)}')
        result = cleanup_plan(**spec, store=_store())
    elif args.command == 'cleanup-move':
        result = cleanup_move(args.plan)
    elif args.command == 'cleanup-verify':
        result = cleanup_verify(args.plan, store=_store(), workspace=args.workspace)
    elif args.command == 'closeout-template':
        result = closeout_template(session_path=args.session, output=args.output, roots=args.root, files=args.file,
                                   archive_receipts=args.archive_receipt, workspace=args.workspace)
    else:
        result = timing(args.session, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
