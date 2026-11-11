"""JSON declarations for the lane providers; identities are derived, never user supplied."""
from importlib import import_module

from quant_research.continuity.contracts import require
from quant_research_signals.model import SignalSpec
from . import adapter


def signal_function(name):
    if name is None:
        return None
    module, attribute = name.rsplit('.', 1)
    require(module.startswith('quant_research_signals.') or module == 'quant_research_signal_runtime.adapter',
            'signal declaration leaves the public signal modules')
    value = getattr(import_module(module), attribute)
    require(callable(value) and value.__module__ == module, 'signal function must be explicitly named in its module')
    return value


def signal_cohorts(config, workspace):
    """Decode cohort views and specs, retaining lane-owned frozen configuration fields.

    Each cohort declares view={references,formats,limitations}, specifications={role:spec},
    plus the lane's Base/source settings. No code strings, import paths or precomputed
    identities are executed. Public read_inputs verifies all referenced bytes.
    """
    from pathlib import Path
    result = {}
    for name, declaration in config['cohorts'].items():
        row = dict(declaration)
        view_config = dict(row.pop('view'))
        references = {key: {**ref, 'path': str(Path(workspace)/ref['path'])}
                      for key, ref in view_config['references'].items()}
        view = adapter.read_inputs(references, view_config['formats'], view_config['limitations'])
        identity = adapter.specification_identity(view, shared_preparation=True)
        specs = {}
        for role, declared in row.pop('specifications').items():
            spec = dict(declared)
            require(not set(spec).intersection(identity), 'signal identity is calculated from actual dependencies')
            spec['mechanism'] = signal_function(spec['mechanism'])
            spec['preparation'] = signal_function(spec.get('preparation'))
            specs[role] = SignalSpec(**spec, **identity)
        require(specs, 'cohort has no signal declarations')
        result[name] = {**row, 'view': view, 'specs': specs}
    require(result, 'signal batch has no cohorts')
    return result
