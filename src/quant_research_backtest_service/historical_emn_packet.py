"""Run the original SignalEMN formation provider under its archived admission."""

from contextlib import contextmanager
from hashlib import sha256
import importlib
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path, PurePosixPath
import sys

from quant_research.adapters.storage import file_hash, read_json
from quant_research.continuity import contracts
from quant_research.continuity.contracts import require, verify_ref


RELEASE_MODULE = 'quant_research_signal_runtime.release'
HELPER_MODULE = 'quant_research_signal_runtime.provider'


def _file(ref, workspace):
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref['bytes'], 'historical EMN source byte count differs')
    return path


def _module(name, path, confirm_sha256):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == confirm_sha256, 'archived EMN Python bytes changed before loading', module=name)
    spec = spec_from_file_location(name, path, loader=SourceFileLoader(name, str(path)))
    module = module_from_spec(spec)
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


@contextmanager
def _mounted(module):
    name = module.__name__
    parent_name, _, attribute = name.rpartition('.')
    parent = importlib.import_module(parent_name)
    previous = sys.modules.get(name)
    old_attribute = getattr(parent, attribute, None)
    sys.modules[name] = module
    setattr(parent, attribute, module)
    try:
        yield
    finally:
        if previous is None:
            sys.modules.pop(name)
        else:
            sys.modules[name] = previous
        if old_attribute is None:
            delattr(parent, attribute)
        else:
            setattr(parent, attribute, old_attribute)


class HistoricalEMNSource:
    """Use separate archived admission provenance and current account runtime."""

    def __init__(self, execution, workspace, provider):
        receipt_ref = execution.get('emn_packet_source_ref')
        require(receipt_ref is not None, 'original SignalEMN source release is required')
        receipt = read_json(_file(receipt_ref, workspace))
        packet = read_json(_file(provider['config']['packet_ref'], workspace))
        require(packet['schema'] == 'signal_emn_provider_v1' and packet['environment'] == contracts.environment_identity()
                and receipt['schema'] == 'historical_emn_committed_source_v1'
                and packet['source_release'] == receipt['release'] and packet['runtime'] == receipt['archived_runtime'],
                'archived EMN release, runtime or interpreter differs from the original declaration')
        self.root = Path(receipt['source_root']).resolve(strict=True)
        self.release = receipt['release']
        self.receipt_sha = receipt_ref['sha256']
        require(set(self.release['files']) <= set(receipt['files']), 'archived EMN release file set is incomplete')
        self.paths = {}
        for name, ref in receipt['files'].items():
            relative = PurePosixPath(name)
            require(not relative.is_absolute() and '..' not in relative.parts and relative.parts[0] == 'src',
                    'archived EMN source path leaves its immutable root')
            path = _file(ref, workspace)
            require(path == self.root / name, 'archived EMN source path differs from the original layout')
            expected = self.release['files'].get(name)
            require(expected is None or (expected['sha256'], expected['bytes']) == (ref['sha256'], ref['bytes']),
                    'archived EMN source bytes differ from the original release')
            self.paths[name] = path
        original_runtime_file = 'src/quant_research/continuity/financial_identity.py'
        original = self._source_module('_archived_emn_financial_identity', original_runtime_file)
        self.runtime = original.financial_runtime(self.root / 'src/quant_research')
        require(self.runtime == packet['runtime'], 'actual archived EMN runtime identity differs')
        former_provider = self.release['files']['src/quant_research_signal_runtime/emn_provider.py']
        require(former_provider['sha256'] == provider['entrypoint']['sha256'], 'archived EMN provider entry bytes differ')

    def _source_module(self, name, relative):
        return _module(name, self.paths[relative], self.release['files'][relative]['sha256'])

    def _admitted_release(self, declaration, workspace, *, frozen_sources=None, required_paths=(), entry_file=None):
        require(declaration == self.release and entry_file is None
                and all(Path(path).relative_to(self.root).as_posix() in self.release['files'] for path in required_paths),
                'historical provider asked for a different executable release')
        for name, location in (frozen_sources or {}).items():
            require(name in self.release['files'] and file_hash(location) == self.release['files'][name]['sha256']
                    and Path(location).stat().st_size == self.release['files'][name]['bytes'],
                    'actual loaded historical EMN dependency differs', path=name)
        return {'commit': self.release['commit'], 'verified_files': len(self.release['files'])}

    @contextmanager
    def preparing(self):
        # The archived provider's original runtime gate describes its old
        # admission. Recompute that metadata from actual frozen bytes. The
        # service's runner and fresh financial identity still use its own code.
        runtime = contracts.runtime_identity
        release = self._source_module(RELEASE_MODULE, 'src/quant_research_signal_runtime/release.py')
        helper = self._source_module(HELPER_MODULE, 'src/quant_research_signal_runtime/provider.py')
        paths = release.runtime_paths
        release.runtime_identity = lambda: self.runtime
        release.runtime_paths = lambda _: paths(self.root)
        release.verify_release = self._admitted_release
        try:
            contracts.runtime_identity = lambda: self.runtime
            with _mounted(release), _mounted(helper):
                yield
        finally:
            contracts.runtime_identity = runtime
