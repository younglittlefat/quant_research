"""Strict dependencies for a frozen src stage, not financial authorization."""
from contextlib import contextmanager
import importlib
import importlib.util
from pathlib import Path
import sys

from .cell_spec import need, pinned


class StageContext:
    def __init__(self, spec, cell, stage):
        self.spec, self.cell, self.stage = spec, cell, stage
        self.workspace = Path(__file__).resolve().parents[3]
        self.parameters = dict(spec.get('parameters', {}))
        self.stage_ref = dict(stage['module_ref'])
        pinned(self.stage_ref)
        self.dependencies = dict(spec['dependencies'])
        self._modules = {}
        for entry in self.dependencies.values():
            need(type(entry) is dict and set(entry) == {'module_ref', 'function'},
                 'dependency module_ref and function required')
            pinned(entry['module_ref'])
            need(type(entry['function']) is str and entry['function'].isidentifier(),
                 'dependency function required')

    def ref(self, name):
        value = self.dependencies[name]['module_ref']
        pinned(value)
        return dict(value)

    def module(self, name):
        reference = self.ref(name)
        if name not in self._modules:
            path = pinned(reference)
            source = self.workspace / 'src'
            if path.is_relative_to(source):
                module_name = '.'.join(path.relative_to(source).with_suffix('').parts)
                module = importlib.import_module(module_name)
                need(Path(module.__file__).resolve() == path.resolve(), 'dependency imported from another checkout')
            else:
                module_name = '_cell_dependency_' + reference['sha256'][:20]
                description = importlib.util.spec_from_file_location(module_name, path)
                module = importlib.util.module_from_spec(description)
                with self.import_paths([path.parent]):
                    previous = sys.modules.get(module_name)
                    sys.modules[module_name] = module
                    try:
                        description.loader.exec_module(module)
                    finally:
                        if previous is None:
                            sys.modules.pop(module_name, None)
                        else:
                            sys.modules[module_name] = previous
            need(callable(getattr(module, self.dependencies[name]['function'], None)),
                 'dependency function absent')
            self._modules[name] = module
        return self._modules[name]

    def function(self, name):
        return getattr(self.module(name), self.dependencies[name]['function'])

    @contextmanager
    def import_paths(self, paths):
        old = list(sys.path)
        try:
            sys.path[:0] = [str(p) for p in paths]
            yield
        finally:
            sys.path[:] = old

    def callable(self):
        function = self.stage['function_ref']
        module = importlib.import_module(function['module'])
        need(Path(module.__file__).resolve() == pinned(self.stage_ref).resolve(),
             'stage module imported from another checkout')
        need(module.STAGE_VERSION == function['stage_version'], 'stage version drift')
        result = getattr(module, function['function'])
        need(callable(result), 'stage function absent')
        # Legacy factories can import a sibling only during the stage call.
        # The directories are explicit spec data; restore them even on STOP.
        def invoke(context, request):
            need(context is self, 'stage context replaced')
            with self.import_paths(self.stage.get('python_paths', ())):
                return result(context, request)
        return invoke
