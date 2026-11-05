"""Task-scoped document discovery; content authority remains Git and the ledger."""
from pathlib import Path
import subprocess

from .contracts import require, verify_ref
from ..adapters.storage import file_hash


def git_documents(workspace, base=None):
    """Only changed docs, including untracked files; never scan artifacts."""
    workspace = Path(workspace)
    def git(*args):
        result = subprocess.run(['git', *args], cwd=workspace, capture_output=True)
        require(result.returncode == 0, 'cannot inspect changed documents')
        return result.stdout.decode('utf-8').strip()
    probe = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=workspace, capture_output=True)
    if probe.returncode or Path(probe.stdout.decode().strip()).resolve() != workspace.resolve():
        return {'head': None, 'files': {}}
    head = git('rev-parse', 'HEAD')
    names = git('diff', '--name-only', '-z', '--no-renames', '--diff-filter=AM', base or 'HEAD', '--', 'docs').split('\0')
    names += git('ls-files', '--others', '--exclude-standard', '-z', '--', 'docs').split('\0')
    return {'head': head, 'files': {name: file_hash(workspace/name) for name in names
            if name.lower().endswith('.md') and (workspace/name).is_file()}}


def collect_documents(body, workspace, evidence_refs, report_dirs=(), document_metadata=None):
    """Auto-include task Markdown and require an explicit role for changed docs."""
    workspace = Path(workspace).resolve()
    metadata = document_metadata or {}
    refs = {str(verify_ref(ref, workspace).resolve()): ref for ref in evidence_refs}
    # Explicit frozen inputs and task research reports are evidence. Merely
    # changing a guideline does not make it a research input: retain its Git
    # metadata without copying the ordinary document into the NAS archive.
    evidence_paths = set(refs)
    directories = [workspace/'reports'/body['run_id'], *[workspace/Path(p) for p in report_dirs]]
    for directory in directories:
        directory = directory.resolve()
        require(directory.is_relative_to(workspace/'reports') and directory != workspace/'reports',
                'report directory must be a task folder inside reports')
        for path in sorted(directory.rglob('*.md')):
            require(path.resolve().is_relative_to(directory), 'report document escapes task directory')
            refs.setdefault(str(path.resolve()), {'path': str(path.resolve()), 'sha256': file_hash(path)})
            evidence_paths.add(str(path.resolve()))
    baseline = body.get('document_baseline', {})
    changed = git_documents(workspace, baseline.get('head'))['files'] if baseline else {}
    for name, digest in changed.items():
        if baseline.get('files', {}).get(name) == digest:
            continue
        info = metadata.get(name, {})
        require(info.get('status') in ('current', 'proposal', 'historical', 'unknown')
                and info.get('purpose') and info.get('retention_reason'),
                'changed docs need purpose, status and retention_reason or move task report into reports', path=name)
        refs.setdefault(str((workspace/name).resolve()), {'path': str((workspace/name).resolve()), 'sha256': digest})
    documents = []
    for absolute, ref in sorted(refs.items()):
        path = Path(absolute)
        if path.suffix.lower() != '.md':
            continue
        name = path.relative_to(workspace).as_posix() if path.is_relative_to(workspace) else str(path)
        info = metadata.get(name, {})
        related = info.get('related_run_ids', [])
        require(isinstance(related, list) and all(isinstance(run, str) and run for run in related),
                'related document task ids must be explicit nonempty strings')
        title = next((line[2:].strip() for line in path.read_text(encoding='utf-8-sig').splitlines()
                      if line.startswith('# ')), path.stem)
        documents.append({'title': title, 'purpose': info.get('purpose', title),
                          'lane': body['lane'], 'run_id': body['run_id'], 'path': name,
                          'sha256': ref['sha256'], 'status': info.get('status',
                              'historical' if path.is_relative_to(workspace/'reports') else 'unknown'),
                          'storage': 'research_evidence' if absolute in evidence_paths else 'git',
                          **({'related_run_ids': related} if related else {}),
                          **({'retention_reason': info['retention_reason']} if info.get('retention_reason') else {})})
    return [ref for path, ref in refs.items() if path in evidence_paths], documents
