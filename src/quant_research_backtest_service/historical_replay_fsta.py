"""Reopen pinned FSTA sources whose historical readers required local files."""

from contextlib import contextmanager
from hashlib import sha256
from importlib import util
from importlib.machinery import SourceFileLoader
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
from uuid import uuid4

from quant_research.adapters.storage import file_hash, read_json
from quant_research.continuity import execution
from quant_research.continuity.contracts import require, verify_provider, verify_ref
from quant_research.continuity.execution import provider_dependencies
from quant_research.core.experiment import canonical_hash


_C290 = 'cc38facf3e04e3c946a7bc056365ae75558c4a4ca0bbf7d5d956330fb93b0866'
_IO_HELPERS = {
    _C290: 'exact',
    '8c85150c4c7ed8681b9ee6bb303d3e46e9dc5ca08fee23d8b6eb2750b97c2855': 'local',
    '81c177b4c6450f52de1214c5cf2c9d4351ff8996b214a65c7e41e43be42c47c3': 'verify',
    'c856d9f78a97a200e7e401e72d812c19691246a13b02ddabc75b2b3428901040': 'checked',
    '6d81303b26789e140c34854fa9da9f78b116b2cee701cc7a9e57f5d4204b131f': 'read',
    '5e4c55950d1d1f1a8bcb4839294e30469bff910143cdb12b8ad5db1d0e402d76': 'checked',
    'aa7bae7105e4ebd21ad95dd83010702ad327313d9c7ce7118d1d5bd9a312e47a': 'check',
    '2d7068c0a4fd3d0c639cf463fa5570c5ac2947763441d7ab0ca38bc41b78be62': 'read',
    '2d602754a8658f8d2cb8e2a8d6a92b24e86d404cce7ff44586b931a5cd5e29ed': 'checked',
    'dd238847097abd507df32e29f6f857272a8fbf69d8ca93245732efbbdc36957e': 'checked',
    '7c73618ab27cbf810e1e5d78e18542d91a8cf82379d21a35b59dbb2ea5777772': 'checked',
    '0155eec1810367e9c2498d69df9e413d10f990de01eb79cf7a9ba616cf33b53d': 'read',
    'a30138a600b64730fa9eff51d792961a16a7f435bffceae1e86a8b77717d8bd9': 'checked',
    '7c005222881a12eaef8bdcca330574419f07a77dd656cc57213ada5bf00ad595': 'checked',
    '7f43aa5ab0c58bc464873144f31d65fee105351705f5cb96bd0e3b9a71cbba82': 'checked',
}
_ANNUAL_ASSOCIATION = '6d81303b26789e140c34854fa9da9f78b116b2cee701cc7a9e57f5d4204b131f'
SCOPED_FSTA_CARRIERS = frozenset({'associated_scope_provider.py', 'combined_first.py', 'source_router.py'})
_ECONOMIC_MODULES = (
    'quant_research.markets.weight_integrity',
    'quant_research.markets.weight_account',
    'quant_research.lanes.fsta',
)


class _ArchiveLoader(SourceFileLoader):
    def __init__(self, name, path, archive):
        super().__init__(name, str(path))
        self.archive = archive

    def exec_module(self, module):
        path = Path(self.path)
        data = path.read_bytes()
        digest = sha256(data).hexdigest()
        require(digest in self.archive.sources, 'unadmitted FSTA dynamic source', module=module.__name__, digest=digest)
        exec(compile(data, str(path), 'exec'), module.__dict__)
        self.archive.bind_reader(module, digest)


class _FSTAArchive:
    def __init__(self, provider, workspace, model_root=None):
        self.workspace = workspace
        self.sources = {ref['sha256'] for ref in [provider['entrypoint'], *provider['dependencies']]}
        self.model_root = model_root
        self.previous_modules = {}

    def reader(self, ref):
        source = verify_ref(ref, self.workspace)
        require('bytes' not in ref or ref['bytes'] == source.stat().st_size, 'archived FSTA input byte count changed')
        if ref['sha256'] in _IO_HELPERS:
            self.sources.add(ref['sha256'])
        return source

    def specification(self, name, path):
        self.previous_modules.setdefault(name, sys.modules.get(name))
        return util.spec_from_file_location(name, path, loader=_ArchiveLoader(name, path, self))

    def load(self, ref, name):
        path = self.reader(ref)
        spec = self.specification(name, path)
        module = util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    def bind_reader(self, module, digest):
        helper = _IO_HELPERS.get(digest)
        if helper:
            setattr(module, helper, self.read_json if helper == 'read' else self.reader)
        if digest == _ANNUAL_ASSOCIATION:
            module.load = self.load
        if getattr(module, 'importlib', None) is not None:
            module.importlib = SimpleNamespace(util=SimpleNamespace(spec_from_file_location=self.specification,
                                                                  module_from_spec=util.module_from_spec))
        if self.model_root is not None and hasattr(module, 'P'):
            # The old location assertion refers to the same pinned FSTA model.
            # The historical paths inside the read-only manifests remain intact.
            require(self.model_root / 'src/quant_research/lanes/fsta.py' == Path(sys.modules[_ECONOMIC_MODULES[-1]].__file__),
                    'archived FSTA runtime location differs')
            module.P = self.model_root

    def read_json(self, ref):
        return read_json(self.reader(ref))

    def provider_call(self, provider, request, workspace):
        require(Path(workspace) == self.workspace and request['lane'] == 'financial_sector_tactical_allocation',
                'archived FSTA source router leaves the registered comparison')
        verify_provider(provider, workspace)
        entry = provider['entrypoint']
        self.reader(entry)
        require(entry['sha256'] in self.sources, 'archived FSTA router selects an unregistered carrier')
        module = self.load(entry, '_archived_fsta_' + entry['sha256'])
        return getattr(module, provider['function'])({**request, 'config': provider['config'], 'workspace': str(workspace)})

    def restore_modules(self):
        for name, previous in self.previous_modules.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous


def freeze_scoped_fsta_models(native_code, preparation_root, store):
    modules = {name: name.removeprefix('quant_research.').replace('.', '/') + '.py' for name in _ECONOMIC_MODULES}
    binding = {name: native_code[filename] for name, filename in modules.items()}
    root = preparation_root / 'fsta-runtime' / canonical_hash(binding) / 'src' / 'quant_research'
    refs = {}
    for name, filename in modules.items():
        path = root / filename
        digest = binding[name]
        if not path.is_file():
            original = store.resolve(digest)
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(f'{path.name}.{uuid4().hex}.writing')
            try:
                shutil.copyfile(original, temporary)
                require(file_hash(temporary) == digest, 'historical FSTA runtime copy changed')
                if not path.is_file():
                    temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
        require(file_hash(path) == digest, 'historical FSTA runtime source changed')
        refs[name] = {'path': str(path.resolve()), 'bytes': path.stat().st_size, 'sha256': digest}
    return refs


def restore_scoped_fsta(provider, request, workspace, runtime):
    model = runtime[_ECONOMIC_MODULES[-1]]
    model_root = Path(model['path']).parents[3]
    archive = _FSTAArchive(provider, workspace, model_root)
    dependency_binding = {**provider, 'dependency_mode': 'frozen', 'dependencies': list(runtime.values()),
                          'dependency_modules': {name: runtime[name] for name in _ECONOMIC_MODULES}}
    for ref in runtime.values():
        archive.reader(ref)
    provider_call = execution.provider_call
    try:
        with provider_dependencies(dependency_binding, workspace):
            execution.provider_call = archive.provider_call
            result = archive.provider_call(provider, request, workspace)
    finally:
        execution.provider_call = provider_call
        archive.restore_modules()
    result['adapter'].historical_replay_sources = {name.removeprefix('quant_research.').replace('.', '/') + '.py': ref['sha256']
                                                    for name, ref in runtime.items()}
    return result


@contextmanager
def restore_c290(module, provider, request, workspace):
    """Use the original C286 construction and Base router with exact restored reads."""
    require(provider['entrypoint']['sha256'] == _C290, 'unknown historical FSTA execution-source projection')
    archive = _FSTAArchive(provider, workspace)
    archive.bind_reader(module, _C290)
    original = provider['dependency_modules']
    modules = {name: original[name] for name in _ECONOMIC_MODULES}
    originals = {name: sys.modules.get(name) for name in original if name not in modules}
    accounts = {name.removeprefix('quant_research.').replace('.', '/') + '.py': original[name]['sha256']
                for name in _ECONOMIC_MODULES}
    try:
        with provider_dependencies({**provider, 'dependency_mode': 'frozen', 'dependency_modules': modules}, workspace):
            with provider_dependencies(provider, workspace):
                config = provider['config']
                candidate = module.construct(config['projection_ref'], request['experiment']['item_id'])
                base = module.prepare({**request, 'config': config, 'workspace': str(workspace)})
                candidate.historical_replay_sources = base['adapter'].historical_replay_sources = accounts
                yield candidate, base
    finally:
        for name, previous in originals.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
