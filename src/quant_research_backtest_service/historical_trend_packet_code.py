"""Bind the source versions declared by a historical trend signal packet."""

from contextlib import contextmanager
from hashlib import sha256
from importlib import import_module, util
from importlib.machinery import SourceFileLoader
from pathlib import Path
import sys

from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import require, verify_ref


_PREFIX = 'quant_research_signals.'
_RUNTIME = 'quant_research_signal_runtime.'
_SHARED = ('quant_research.lanes.stocks', 'quant_research.lanes.fsta', 'quant_research.adapters.market_inputs')
_ORDER = ('quant_research.adapters.market_inputs', _PREFIX + 'preparation',
          _PREFIX + 'aer_deployed_components', _PREFIX + 'aer_deployed', _PREFIX + 'trend_components',
          _PREFIX + 'trend', _PREFIX + 'trend_deployed', _PREFIX + 'fire', _PREFIX + 'fire_dividend', _PREFIX + 'holdouts',
          _PREFIX + 'trend_comparable', _RUNTIME + 'release', _RUNTIME + 'trend_deployed', _RUNTIME + 'adapter')
_IMPORTS = {
    _PREFIX + 'aer_deployed': {_PREFIX + 'aer_deployed_components'},
    _PREFIX + 'fire_dividend': {_PREFIX + 'fire'},
    _PREFIX + 'holdouts': {_PREFIX + 'fire', _PREFIX + 'trend'},
    _PREFIX + 'trend_deployed': {_PREFIX + 'trend_components'},
    _PREFIX + 'trend_comparable': {_PREFIX + 'trend_components'},
    _RUNTIME + 'trend_deployed': {_PREFIX + 'trend_components'},
}


def declared_trend_code(window):
    graphs = [body['code_files'] for body in window['roles'].values()]
    require(graphs and all(graph == graphs[0] for graph in graphs), 'historical trend roles declare different code graphs')
    return graphs[0]


def freeze_trend_code(code_files, store, restoration_root=None):
    result = {}
    for name, digest in code_files.items():
        path = Path(util.find_spec(name).origin)
        if file_hash(path) != digest:
            require(name in _ORDER, 'unimplemented historical trend source version', module=name)
            restored = restoration_root / digest if restoration_root is not None else None
            archived = restored if restored is not None and restored.is_file() else store.resolve(digest)
            require(file_hash(archived) == digest, 'historical trend archived signal code differs', module=name)
            result[name] = {'path': str(archived), 'sha256': digest, 'bytes': archived.stat().st_size}
    return result


@contextmanager
def bound_trend_code(code_files, archived, workspace):
    """Load actual archived functions and their dependent modules in the child."""
    for name in (*_SHARED, _RUNTIME + 'release', _RUNTIME + 'trend_deployed', _PREFIX + 'trend', _PREFIX + 'trend_fundamental'):
        if name in code_files:
            import_module(name)
    replaced = {}
    try:
        for name in _ORDER:
            if name not in code_files:
                continue
            old = import_module(name)
            current = Path(old.__file__)
            expected = code_files[name]
            changed = file_hash(current) != expected
            if not changed and not _IMPORTS.get(name, set()) & replaced.keys():
                continue
            if changed:
                ref = archived.get(name)
                require(ref and ref['sha256'] == expected, 'historical trend source version requires an approved archive', module=name)
                current = verify_ref(ref, workspace)
                require(current.stat().st_size == ref['bytes'], 'historical trend code byte count differs', module=name)
            data = current.read_bytes()
            require(sha256(data).hexdigest() == expected, 'historical trend runtime source changed', module=name)
            parent_name, attr = name.rsplit('.', 1)
            parent = import_module(parent_name)
            replaced[name] = old, parent, attr
            spec = util.spec_from_file_location(name, current, loader=SourceFileLoader(name, str(current)))
            module = util.module_from_spec(spec)
            sys.modules[name] = module
            setattr(parent, attr, module)
            exec(compile(data, str(current), 'exec', dont_inherit=True), module.__dict__)
        yield sys.modules[_RUNTIME + 'adapter']
    finally:
        for name, (module, parent, attr) in reversed(tuple(replaced.items())):
            sys.modules[name] = module
            setattr(parent, attr, module)
