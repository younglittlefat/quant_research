"""Bind the original AER native Base prefix reader inside an isolated replay."""

from contextlib import contextmanager
from hashlib import sha256
from importlib import import_module
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require, verify_ref


NATIVE_PREFIX_FILES = (
    'quant_research_signals/aer_deployed_components.py',
    'quant_research_signals/aer_deployed.py',
    'quant_research_signal_runtime/aer_deployed.py',
)


@contextmanager
def native_prefix_runtime(config, workspace, code_refs):
    if code_refs is None:
        yield {}
        return
    declared = read_json(verify_ref(config['native_base_ref'], workspace))['code_files']
    require(set(declared) == set(code_refs) == set(NATIVE_PREFIX_FILES), 'unknown historical AER native Base code closure')
    files = {}
    for relative in NATIVE_PREFIX_FILES:
        ref = code_refs[relative]
        path = verify_ref(ref, workspace)
        raw = path.read_bytes()
        require(ref['sha256'] == declared[relative] and len(raw) == ref['bytes']
                and sha256(raw).hexdigest() == declared[relative], 'frozen AER native Base source changed', path=relative)
        files[relative] = path, raw
    root = files[NATIVE_PREFIX_FILES[0]][0].parents[1]
    require(all(path == root / relative for relative, (path, _) in files.items()),
            'original AER Base native code is outside its frozen package layout')

    saved = []
    missing = object()
    try:
        for relative, (path, raw) in files.items():
            name = relative.removesuffix('.py').replace('/', '.')
            package, _, member = name.rpartition('.')
            parent = import_module(package)
            package_entry = vars(parent).get(member, missing)
            loaded_entry = sys.modules.get(name, missing)
            spec = spec_from_file_location(name, path)
            require(spec is not None and spec.loader is not None, 'frozen AER prefix module cannot be loaded', module=name)
            module = module_from_spec(spec)
            saved.append((name, parent, member, package_entry, loaded_entry))
            sys.modules[name] = module
            setattr(parent, member, module)
            exec(compile(raw, str(path), 'exec'), module.__dict__)
        yield {f'historical_aer_prefix:{name}': digest for name, digest in declared.items()}
    finally:
        for name, parent, member, package_entry, loaded_entry in reversed(saved):
            if loaded_entry is missing:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = loaded_entry
            if package_entry is missing:
                vars(parent).pop(member, None)
            else:
                setattr(parent, member, package_entry)
