"""Bind executable research dependencies to a Git commit and frozen bytes."""
import ast
import hashlib
from importlib.util import resolve_name
import os
from pathlib import Path
import subprocess
import sys

from quant_research.continuity.contracts import require, runtime_identity
from quant_research.adapters.storage import content_cache


def _git(workspace, *arguments, data=None):
    result = subprocess.run(['git', '-C', str(workspace), *arguments], input=data,
                            capture_output=True, check=False,
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    require(result.returncode == 0, 'research source Git command failed', command=arguments[0])
    return result.stdout.strip().decode('utf-8')


def _committed_files(workspace, commit, names):
    requests = ''.join(commit+':'+name+'\n' for name in names).encode('utf-8')
    result = subprocess.run(['git', '-C', str(workspace), 'cat-file', '--batch'],
                            input=requests, capture_output=True, check=False,
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    require(result.returncode == 0, 'cannot read committed execution sources')
    cursor, records = 0, {}
    for name in names:
        end = result.stdout.index(b'\n', cursor)
        fields = result.stdout[cursor:end].decode('utf-8').split()
        require(len(fields) == 3 and fields[1] == 'blob', 'execution source is absent from Git', path=name)
        size = int(fields[2])
        records[name] = (fields[0], result.stdout[end+1:end+1+size])
        cursor = end+size+2
    require(cursor == len(result.stdout), 'unexpected Git source reply')
    return records


def _same_git_source(raw, committed):
    # Git's Windows checkout conversion changes CRLF. The execution SHA below
    # still binds the exact frozen bytes, including their actual line endings.
    return raw.replace(b'\r\n', b'\n') == committed.replace(b'\r\n', b'\n')


def _import_closure(workspace, roots):
    source = Path(workspace)/'src'
    modules = {}
    for path in source.rglob('*.py'):
        name = path.relative_to(source).with_suffix('').as_posix().replace('/', '.')
        modules[name.removesuffix('.__init__')] = path
    cache = content_cache('source')
    # Re-read every byte and the module inventory. Added/removed imports and
    # same-size edits (even with restored timestamps) cannot hit stale closure.
    payloads = {path: path.read_bytes() for path in set(modules.values()) | set(roots)} if cache else {}
    key = ('closure', tuple(sorted(str(path) for path in roots)),
           tuple(sorted((str(path), hashlib.sha256(raw).hexdigest()) for path, raw in payloads.items())))
    found = cache.get(key) if cache else None
    if found is not None:
        return set(found)
    pending, selected = list(roots), set()
    while pending:
        path = Path(pending.pop())
        if path in selected:
            continue
        require(path.is_file(), 'execution dependency is missing', path=str(path))
        selected.add(path)
        name = (path.relative_to(source).with_suffix('').as_posix().replace('/', '.')
                if path.is_relative_to(source) else '__main__')
        package = name.removesuffix('.__init__') if path.name == '__init__.py' else name.rpartition('.')[0]
        for node in ast.walk(ast.parse(payloads[path] if cache else path.read_bytes())):
            imports = []
            if isinstance(node, ast.Import):
                imports = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                target = resolve_name('.'*node.level+(node.module or ''), package) if node.level else node.module
                imports = [target, *(target+'.'+alias.name for alias in node.names)]
            for imported in imports:
                parts = imported.split('.')
                pending.extend(modules[prefix] for index in range(1, len(parts)+1)
                               if (prefix := '.'.join(parts[:index])) in modules)
    if cache:
        cache.put(key, frozenset(selected), sum(len(str(p))*2 + 128 for p in payloads))
    return selected


def runtime_paths(workspace):
    root = Path(workspace).resolve()
    financial = {root/'src/quant_research'/key.removeprefix('checks:') for key in runtime_identity()}
    entry = root/'src/quant_research_signal_runtime'
    current = {entry/name for name in ('__init__.py', '__main__.py', 'adapter.py', 'provider.py', 'market.py',
                                      'release.py', 'workflow.py', 'reporting.py', 'observation.py', 'qualification.py')}
    roots = current | {root/'src/quant_research/cli.py', root/'src/quant_research/continuity/cli.py'}
    main = getattr(sys.modules.get('__main__'), '__file__', None)
    if main and Path(main).is_file() and Path(main).resolve().is_relative_to(root):
        roots.add(Path(main).resolve())
    return financial | _import_closure(root, roots)


def freeze_release(workspace, paths):
    """Check only the selected executable closure; unrelated edits are allowed."""
    workspace = Path(workspace).resolve()
    commit = _git(workspace, 'rev-parse', 'HEAD')
    paths = sorted({Path(path).resolve() for path in paths})
    require(all(path.is_relative_to(workspace) for path in paths), 'release source must belong to the worktree')
    names = [path.relative_to(workspace).as_posix() for path in paths]
    committed = _committed_files(workspace, commit, names)
    records = {}
    for path in paths:
        relative = path.relative_to(workspace).as_posix()
        raw = path.read_bytes()
        expected_blob, content = committed[relative]
        require(_same_git_source(raw, content), 'execution dependency has uncommitted changes', path=relative)
        records[relative] = {'git_blob': expected_blob, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
    require(records, 'empty executable release')
    return {'schema': 'research_source_release_v1', 'commit': commit, 'files': records}


def verify_release(release, workspace, *, frozen_sources=None, required_paths=(), entry_file=None):
    """Verify committed provenance and actual runtime/frozen copies on every dispatch."""
    workspace = Path(workspace).resolve()
    require(release.get('schema') == 'research_source_release_v1' and release.get('files'),
            'committed execution source release required')
    if entry_file is not None:
        entry = Path(entry_file).resolve()
        require(bool(entry_file) and entry.is_file() and entry.is_relative_to(workspace) and
                entry.relative_to(workspace).as_posix() in release['files'],
                'formal entry must be a committed source in the frozen release')
    required = {Path(path).resolve().relative_to(workspace).as_posix() for path in required_paths}
    require(required <= set(release['files']), 'executable release omits runtime dependencies')
    committed = _committed_files(workspace, release['commit'], list(release['files']))
    for relative, record in release['files'].items():
        original = (workspace/relative).resolve()
        require(original.is_relative_to(workspace), 'release path escapes worktree')
        path = Path((frozen_sources or {}).get(relative, original))
        raw = path.read_bytes()
        require(len(raw) == record['bytes'] and hashlib.sha256(raw).hexdigest() == record['sha256'],
                'execution dependency differs from committed release', path=relative)
        blob, content = committed[relative]
        require(blob == record['git_blob'] and _same_git_source(raw, content),
                'frozen source lacks matching committed provenance', path=relative)
    return {'commit': release['commit'], 'verified_files': len(release['files'])}
