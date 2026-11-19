"""Check public batch inputs before task, account or central work.

The checks add no financial rule. They call the same validators used by the
batch operations and move the input mistakes seen in research rounds ahead
of data loading: wrong argument names, file references whose SHA is a
canonical content hash, missing bytes, empty review sections and reference
accounts from another cohort. Every finding names the field and the fix.
"""
import argparse
import difflib
import importlib
import inspect
import json
from pathlib import Path
import sys

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.core.experiment import EvidenceError, canonical_hash

REF_KEYS = {'path', 'sha256', 'bytes'}
NESTED = ('input_ref', 'plan_ref', 'request_ref', 'collection_ref')
FREEZE_KEYS = {'base_metadata', 'base_config', 'output_root', 'account_cache', 'item_ids', 'feasibility_refs',
               'references', 'formats', 'limitations', 'specifications', 'snapshot_root', 'scope', 'source_refs'}
REVIEW_KEYS = {'comparison_id', 'classification', 'result_ref', 'analysis', 'evidence_refs', 'output'}


def operations():
    """The single action table used by the research CLI."""
    from quant_research_signal_runtime import workflow
    return {'batch-base-stream': workflow.prepare_base_stream, 'batch-market': workflow.assemble_batch_market, 'batch-freeze': workflow.freeze_batch,
            'batch-validate': workflow.validate_batch, 'batch-run': workflow.run_batch,
            'batch-inspect': workflow.inspect_batch, 'batch-collect': workflow.collect_batch,
            'batch-review': workflow.register_reviews, 'batch-review-template': workflow.review_template,
            'batch-representative-template': workflow.representative_template,
            'batch-freeze-template': workflow.freeze_template}


def reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


class Report:
    def __init__(self, action):
        self.action, self.errors, self.warnings, self.refs = action, [], [], 0

    def error(self, where, message):
        self.errors.append(f'{where}: {message}')

    def warning(self, where, message):
        self.warnings.append(f'{where}: {message}')

    def result(self):
        return {'action': self.action, 'status': 'failed' if self.errors else 'passed',
                'errors': self.errors, 'warnings': self.warnings, 'checked_refs': self.refs}


def _local(ref, workspace):
    return Path(workspace)/ref['path']


def _check_ref(ref, where, workspace, report, *, need_bytes=False):
    """Return the local path when the reference names this exact file."""
    report.refs += 1
    extra = set(ref) - REF_KEYS
    if extra:
        report.error(where, f'reference has unknown keys {sorted(extra)}; use path/sha256/bytes only')
    path = _local(ref, workspace)
    if not path.is_file():
        report.warning(where, 'not a local file; the operation will try the central evidence store')
        return None
    actual = file_hash(path)
    if actual != ref['sha256']:
        semantic = None
        if path.suffix.lower() == '.json':
            try:
                semantic = canonical_hash(read_json(path))
            except (ValueError, OSError):
                semantic = None
        if semantic == ref['sha256']:
            report.error(where, 'sha256 is the canonical content hash returned by RunStore.freeze, not the file '
                         'hash; build the reference from the file (python -m quant_research_signal_runtime.batch_inputs ref PATH)')
        else:
            report.error(where, 'sha256 differs from the file; the file changed or the reference names another file')
        return None
    size = path.stat().st_size
    if 'bytes' not in ref:
        message = 'reference lacks bytes; fill it with the resolve command'
        report.error(where, message) if need_bytes else report.warning(where, message)
    elif ref['bytes'] != size:
        report.error(where, f'bytes {ref["bytes"]} differ from file size {size}')
        return None
    return path


def _walk(value, where):
    if isinstance(value, dict):
        if 'path' in value and 'sha256' in value:
            yield where, value
            return
        for key, item in value.items():
            yield from _walk(item, f'{where}.{key}')
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _walk(item, f'{where}[{index}]')


def _check_all_refs(value, where, workspace, report, *, need_bytes=()):
    for location, ref in _walk(value, where):
        _check_ref(ref, location, workspace, report, need_bytes=any(location.startswith(p) for p in need_bytes))


def _arguments(action, data, report):
    function = operations()[action]
    parameters = list(inspect.signature(function).parameters.values())[1:]
    names = [p.name for p in parameters]
    if not isinstance(data, dict):
        report.error('input', 'batch input must be a JSON object of keyword arguments')
        return False
    for key in sorted(set(data) - set(names)):
        close = difflib.get_close_matches(key, names, n=3, cutoff=0.5)
        close += [name for name in names if name not in close and (name.endswith('_'+key) or key.endswith(name))]
        hint = f'; did you mean {" / ".join(close)}' if close else ''
        report.error(key, f'{action} does not accept this argument{hint}; accepted: {", ".join(names)}')
    for parameter in parameters:
        if parameter.default is inspect.Parameter.empty and parameter.name not in data:
            report.error(parameter.name, f'{action} requires this argument')
    return not report.errors


def _load(data, key, workspace, report):
    ref = data.get(key)
    if not (isinstance(ref, dict) and {'path', 'sha256'} <= set(ref)):
        if key in data:
            report.error(key, 'expected a file reference with path/sha256/bytes')
        return None
    path = _check_ref(ref, key, workspace, report)
    if path is None:
        return None
    try:
        return read_json(path)
    except ValueError as error:
        report.error(key, f'referenced file is not JSON: {error}')
        return None


def _freeze(config, data, workspace, report):
    from . import role_batch
    if config.get('schema') == role_batch.SCHEMA:
        try:
            role_batch.validate(config)
        except (ValueError, KeyError, TypeError) as error:
            report.error('input_ref', str(error))
        return
    from quant_research.adapters.admission import assess_feasibility
    from quant_research_signal_runtime import provider
    missing = sorted(FREEZE_KEYS - set(config))
    if missing:
        report.error('input_ref', f'freeze configuration lacks {missing}')
    unknown = sorted(set(config) - FREEZE_KEYS - {'required_instruments', 'market_ref'})
    if unknown:
        report.warning('input_ref', f'freeze ignores keys {unknown}; check their spelling')
    if not set(config.get('base_metadata', {})) <= {'strategy_id', 'reference_refs'}:
        report.error('input_ref.base_metadata', 'only strategy_id/reference_refs are allowed')
    base = config.get('base_config', {})
    if not (set(base) <= {'item_id', 'role', 'match_experiment'} and base.get('role') == 'control'
            and base.get('match_experiment') is True):
        report.error('input_ref.base_config', 'Base must bind role=control and match_experiment=true only')
    items = config.get('item_ids') or []
    if not items or len(items) != len(set(items)):
        report.error('input_ref.item_ids', 'a nonempty list of distinct items is required')
    cards = config.get('feasibility_refs', {})
    if set(cards) != set(items):
        report.error('input_ref.feasibility_refs', f'keys must equal item_ids; missing {sorted(set(items)-set(cards))}, '
                     f'extra {sorted(set(cards)-set(items))}')
    for item, ref in cards.items():
        path = _check_ref(ref, f'input_ref.feasibility_refs.{item}', workspace, report)
        if path is None:
            continue
        card = dict(read_json(path))
        if card.get('decision') == 'proceed_historical' and card.get('effective_events') is None:
            card['decision'] = 'bounded_probe'
        try:
            assess_feasibility(card, workspace=workspace)
        except ValueError as error:
            report.error(f'input_ref.feasibility_refs.{item}', str(error))
    if set(config.get('references', {})) != set(config.get('formats', {})):
        report.error('input_ref.formats', 'reader formats must name exactly the input references')
    declared = set()
    for index, spec in enumerate(config.get('specifications', [])):
        where = f'input_ref.specifications[{index}]'
        definition = spec.get('definition') if isinstance(spec, dict) else None
        if not isinstance(definition, dict) or 'item_id' not in definition:
            report.error(where, 'specification needs definition.item_id')
            continue
        declared.add(definition['item_id'])
        for field in ('mechanism', 'preparation'):
            name = spec.get(field)
            if name is None and field == 'preparation':
                continue
            try:
                module = str(name).rsplit('.', 1)[0]
                if module.startswith('quant_research_signals.') or module == 'quant_research_signal_runtime.adapter':
                    importlib.import_module(module)
                provider._function(name)
            except (ValueError, ImportError, AttributeError) as error:
                report.error(f'{where}.{field}', f'{name!r} is not a frozen signal function: {error}')
    if set(items) - declared:
        report.error('input_ref.specifications', f'missing specifications for {sorted(set(items)-declared)}')
    destination = data.get('destination')
    if destination is not None and Path(destination).exists():
        report.error('destination', 'batch destination already exists; keep the earlier attempt and choose a new directory')


def _validate(plan, data, workspace, report):
    request = _load(data, 'request_ref', workspace, report)
    account = data.get('reference_account') or {}
    identity = account.get('identity', {}) if isinstance(account, dict) else {}
    if request is None:
        return
    if identity.get('account_window') != request.get('window'):
        report.error('reference_account', f'reference cohort {identity.get("account_window")} differs from request '
                     f'window {request.get("window")}; choose the saved representative of the same cohort')
    if identity.get('initial_cash') != request.get('execution', {}).get('initial_cash'):
        report.error('reference_account', 'reference capital differs from the request')


def _reviews(request, data, report):
    from quant_research.continuity.delivery import ANALYSIS_FIELDS
    if request.get('run_id') != data.get('run_id'):
        report.error('input_ref.run_id', 'review input belongs to another task')
    reviews = request.get('reviews')
    if not isinstance(reviews, list) or not reviews:
        report.error('input_ref.reviews', 'a nonempty review list is required')
        return
    seen = set()
    report_path = request.get('report_path')
    if report_path and not all(str(request.get(key, '')).strip() for key in ('title', 'introduction')):
        report.error('input_ref', 'a generated report needs title and introduction')
    for index, entry in enumerate(reviews):
        where = f'input_ref.reviews[{index}]'+(f' ({entry.get("label")})' if entry.get('label') else '')
        missing = sorted(REVIEW_KEYS - set(entry))
        if missing:
            report.error(where, f'missing {missing}')
        status = entry.get('status', 'completed')
        if status not in ('completed', 'blocked'):
            report.error(where, 'status must be completed or blocked')
        key = (entry.get('comparison_id'), status)
        if key in seen:
            report.error(where, 'repeated comparison/status')
        seen.add(key)
        analysis = entry.get('analysis', {})
        if set(analysis) != set(ANALYSIS_FIELDS):
            report.error(where, f'analysis sections must be exactly {list(ANALYSIS_FIELDS)}')
        empty = [field for field in ANALYSIS_FIELDS if not str(analysis.get(field, '')).strip()]
        if empty:
            report.error(where, f'write the researcher analysis for {empty}')
        if not entry.get('evidence_refs'):
            report.error(where, 'evidence_refs needs at least one reference')
        if report_path and not str(entry.get('label', '')).strip():
            report.error(where, 'a generated report needs a label for every review')
        if bool(report_path) == ('report_ref' in entry):
            report.error(where, 'choose exactly one report source: report_path for the input or report_ref per review')


def check(action, data, workspace='.'):
    """Return every finding at once; nothing is dispatched or written."""
    report = Report(action)
    if action not in operations():
        report.error('action', f'unknown batch action; choose from {", ".join(operations())}')
        return report.result()
    if not _arguments(action, data, report):
        return report.result()
    nested = {key: _load(data, key, workspace, report) for key in NESTED if key in data}
    _check_all_refs({k: v for k, v in data.items() if k not in NESTED}, 'input', workspace, report)
    if action == 'batch-freeze' and nested.get('input_ref') is not None:
        config = {k: v for k, v in nested['input_ref'].items() if k != 'feasibility_refs'}
        _check_all_refs(config, 'input_ref', workspace, report,
                        need_bytes=('input_ref.references',))
        _freeze(nested['input_ref'], data, workspace, report)
    elif action == 'batch-validate' and nested.get('plan_ref') is not None:
        _validate(nested['plan_ref'], data, workspace, report)
    elif action == 'batch-run' and nested.get('plan_ref') is not None:
        selected = data.get('item_ids') or nested['plan_ref'].get('item_ids', [])
        if len(set(selected)) != len(selected) or not set(selected) <= set(nested['plan_ref'].get('item_ids', [])):
            report.error('item_ids', 'unknown or repeated items for this frozen batch plan')
    elif action == 'batch-review' and nested.get('input_ref') is not None:
        _check_all_refs(nested['input_ref'], 'input_ref', workspace, report)
        _reviews(nested['input_ref'], data, report)
    elif action == 'batch-review-template' and data.get('destination') and Path(data['destination']).exists():
        report.error('destination', 'review draft already exists; keep the researcher-edited file')
    elif action == 'batch-freeze-template':
        for key in ('destination', 'batch_destination'):
            if data.get(key) and Path(data[key]).exists():
                report.error(key, 'directory already exists; keep the earlier attempt and choose a new directory')
        draft = nested.get('input_ref')
        if draft is not None:
            _check_all_refs(draft, 'input_ref', workspace, report)
            if not str(draft.get('scope', {}).get('budget_basis', '')).strip():
                report.error('input_ref.scope.budget_basis', 'freeze this round budget before targets are generated')
    elif action == 'batch-representative-template':
        if data.get('destination') and Path(data['destination']).exists():
            report.error('destination', 'representative input directory already exists; keep the earlier attempt')
        if not str(data.get('reason', '')).strip():
            report.error('reason', 'write why this provider revision is requested')
    elif action in ('batch-market',) and nested.get('input_ref') is not None:
        _check_all_refs(nested['input_ref'], 'input_ref', workspace, report)
    return report.result()


def require_valid(action, data, workspace='.'):
    result = check(action, data, workspace)
    if result['errors']:
        raise EvidenceError('batch_input', 'batch input rejected before dispatch', errors=result['errors'])
    return result


def resolve(value, workspace='.'):
    """Fill missing bytes only where the SHA already names the local file."""
    def fill(item, where):
        if isinstance(item, dict):
            if 'path' in item and 'sha256' in item:
                path = _local(item, workspace)
                if not path.is_file() or file_hash(path) != item['sha256']:
                    raise EvidenceError('batch_input', 'cannot resolve a reference that does not name this file',
                                        location=where)
                return {**item, 'bytes': path.stat().st_size}
            return {key: fill(child, f'{where}.{key}') for key, child in item.items()}
        if isinstance(item, list):
            return [fill(child, f'{where}[{i}]') for i, child in enumerate(item)]
        return item
    return fill(value, 'input')


def build_input(pairs, workspace='.'):
    """Build a command input from KEY=VALUE pairs; @PATH becomes a file reference, other values parse as JSON."""
    data = {}
    for pair in pairs:
        key, separator, value = pair.partition('=')
        if not separator or not key or key in data:
            raise EvidenceError('batch_input', 'arguments must be distinct KEY=VALUE pairs', pair=pair)
        if value.startswith('@'):
            path = Path(value[1:])
            data[key] = reference(path if path.is_absolute() else Path(workspace)/path)
        else:
            try:
                data[key] = json.loads(value)
            except ValueError:
                data[key] = value
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    checking = commands.add_parser('check', help='check one batch action input; nothing is dispatched')
    checking.add_argument('--action', required=True)
    checking.add_argument('--input', type=Path, required=True)
    checking.add_argument('--workspace', type=Path, default=Path('.'))
    ref = commands.add_parser('ref', help='print path/sha256/bytes references for files')
    ref.add_argument('paths', type=Path, nargs='+')
    resolving = commands.add_parser('resolve', help='copy a JSON input with missing bytes filled')
    resolving.add_argument('--input', type=Path, required=True)
    resolving.add_argument('--output', type=Path, required=True)
    resolving.add_argument('--workspace', type=Path, default=Path('.'))
    writing = commands.add_parser('input', help='write a command input from KEY=VALUE pairs (@PATH is a file '
                                  'reference); with --action it must pass that check')
    writing.add_argument('--output', type=Path, required=True)
    writing.add_argument('--action')
    writing.add_argument('--workspace', type=Path, default=Path('.'))
    writing.add_argument('pairs', nargs='+')
    args = parser.parse_args(argv)
    if args.command == 'input':
        if args.output.exists():
            parser.error('output already exists; keep the earlier file')
        data = build_input(args.pairs, args.workspace)
        result = check(args.action, data, args.workspace) if args.action else None
        if result and result['errors']:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 1
        write_json(args.output, data)
        print(json.dumps({'input_ref': reference(args.output), 'check': result}, ensure_ascii=False, indent=2))
        return 0
    if args.command == 'check':
        result = check(args.action, read_json(args.input), args.workspace)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result['errors'] else 0
    if args.command == 'ref':
        refs = [reference(path) for path in args.paths]
        print(json.dumps(refs[0] if len(refs) == 1 else refs, ensure_ascii=False, indent=2))
        return 0
    if args.output.exists():
        parser.error('output already exists; keep the earlier file')
    write_json(args.output, resolve(read_json(args.input), args.workspace))
    print(json.dumps(reference(args.output), ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
