"""Run only frozen src and admitted data. Invoke with python -s -B after restore.

This is an engineering verifier, not a second production recipe dispatcher.
Specification functions must already exist in the explicitly loaded src modules.
"""
import argparse
import builtins
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent


def source_violation(filename, module, root):
    path = filename.replace('\\', '/').lower()
    if '/objects/sha256/' in path or ('/tools/' in path and '/site-packages/' not in path):
        return 'legacy source execution forbidden'
    project = module == 'quant_research' or module.startswith(('quant_research.', 'quant_research_signals', 'quant_research_signal_runtime'))
    if path.endswith('.py') and project and not path.startswith(root.replace('\\', '/').lower().rstrip('/')+'/src/'):
        return 'import escaped frozen source'
    return None


class SourceGuard:
    def __init__(self, root):
        self.root = str(root)
        self.executed, self.refused, self.checked, self.generated = set(), [], {}, set()

    def __call__(self, frame, event, arg):
        if event != 'call' or id(frame.f_code) in self.checked:
            return
        module = frame.f_globals.get('__name__', '')
        violation = source_violation(frame.f_code.co_filename, module, self.root)
        if violation:
            self.refused.append(frame.f_code.co_filename)
            raise AssertionError(violation)
        # Retain each code object, preventing id reuse. Hashing code objects on
        # every Python call recursively hashes constants and distorts verification.
        self.checked[id(frame.f_code)] = frame.f_code
        if module == 'quant_research' or module.startswith(('quant_research.', 'quant_research_signals', 'quant_research_signal_runtime')):
            if frame.f_code.co_filename == '<string>':
                factory = frame.f_back is not None and frame.f_back.f_globals.get('__name__') == 'dataclasses'
                method = frame.f_code.co_name in ('__init__', '__repr__', '__eq__', '__setattr__', '__delattr__', '__hash__')
                assert factory or method, 'undeclared generated project computation'
                self.generated.add(module+'.'+frame.f_code.co_name)
            else:
                self.executed.add(frame.f_code.co_filename)


def main():
    sys.path[:] = [str(ROOT/'src')]+[p for p in sys.path if p and
        (Path(p).resolve().is_relative_to(Path(sys.prefix)) or Path(p).resolve().is_relative_to(Path(sys.base_prefix)))]
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    assert not sys.flags.ignore_environment, 'keep the frozen startup hash seed; isolate paths rather than using -I/-E'
    target = Path(args.output)
    assert not target.exists() and (ROOT/'src').is_dir() and not (ROOT/'tools').exists()
    guard = SourceGuard(ROOT)
    original_import = builtins.__import__
    def guarded_import(name, *a, **kw):
        if name == 'tools' or name.startswith('tools.'):
            guard.refused.append(name)
            raise AssertionError('tools import forbidden')
        return original_import(name, *a, **kw)
    builtins.__import__ = guarded_import
    sys.setprofile(guard)
    from quant_research_signal_runtime import adapter
    from quant_research_signals import model, native, aer, equity, fire, sector, trend, preparation, holdouts
    from quant_research.continuity import execution
    def forbidden(*a, **kw):
        raise AssertionError('old provider execution forbidden')
    execution.provider_call = forbidden
    execution.provider_dependencies = forbidden
    manifest = json.loads((ROOT/'specifications.json').read_bytes())
    shared = manifest.get('shared_preparation', True)
    assert isinstance(shared, bool), 'invalid preparation identity scope'
    assert adapter.source_identity(shared_preparation=shared) == manifest['code_files']
    records = []
    try:
        for identity in dict.fromkeys(s['view'] for s in manifest['samples']):
            samples = [s for s in manifest['samples'] if s['view'] == identity]
            sample = samples[0]
            view = adapter.read_inputs(sample['references'], sample['formats'], sample['limitations'])
            specs, owners = [], []
            for sample in samples:
                for entry in sample['specs']:
                    body = dict(entry['spec'])
                    for field in ('mechanism', 'preparation'):
                        module, function = body[field].rsplit('.', 1)
                        assert (module.startswith('quant_research_signals.') or module == 'quant_research_signal_runtime.adapter') and module in sys.modules
                        body[field] = getattr(sys.modules[module], function)
                    body['roles'], body['limitations'] = tuple(body['roles']), tuple(body['limitations'])
                    specs.append(model.SignalSpec(**body))
                    owners.append((sample['item_id'], entry['role']))
            started = time.perf_counter()
            bundles = adapter.build_signals(specs, view)
            for (item, original_role), bundle in zip(owners, bundles):
                records.append({'item_id': item, 'view': identity, 'original_role': original_role,
                    'signatures': {r: {k: adapter.fingerprint(v) for k, v in
                        [('targets', bundle.targets[r]), ('receipt', bundle.receipts[r]), ('decisions', bundle.decisions),
                         ('implementation', adapter.legacy_output(bundle, r)[1].get('implementation', {}))]}
                         for r in bundle.targets}})
            print(','.join(s['item_id'] for s in samples), 'src-only passed', round(time.perf_counter()-started, 3), flush=True)
            del bundles, view
        expected = manifest.get('expected_definitions', 50)
        assert isinstance(expected, int) and expected > 0, 'invalid frozen definition count'
        assert len({r['item_id'] for r in records}) == expected, 'frozen definition count differs'
        status, error = 'passed', None
    except Exception:
        status, error = 'failed', traceback.format_exc()
        print(error, flush=True)
    finally:
        sys.setprofile(None)
        builtins.__import__ = original_import
    result = {'status': status, 'error': error, 'definitions': len({r['item_id'] for r in records}),
        'records': records, 'refused_calls': guard.refused, 'legacy_executions': 0 if not guard.refused else None,
        'source_root': str(ROOT/'src'), 'code_files': manifest['code_files'],
        'generated_dataclass_methods': sorted(guard.generated),
        'executed_source': {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in sorted(guard.executed)}}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
    print(status, error or '', flush=True)
    raise SystemExit(0 if status == 'passed' else 1)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        sys.setprofile(None)
        output = Path(sys.argv[sys.argv.index('--output')+1])
        if not output.exists():
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps({'status': 'failed', 'phase': 'bootstrap', 'error': traceback.format_exc()}, indent=2), encoding='utf8')
        raise
