"""Frozen batch descriptions and preflight; never grants financial authority."""
from pathlib import Path
import json
import re

from ..adapters.storage import file_hash, json_value
from ..core.experiment import EvidenceError
from ..core.nas_paths import resolved_nas_unc


def need(ok, message):
    if not ok:
        raise EvidenceError('cell_spec', message)


def pinned(ref):
    need(type(ref) is dict and set(ref) == {'path', 'sha256', 'bytes'}, 'strict three-field reference required')
    path = Path(ref['path'])
    need(path.is_absolute() and path.is_file(), 'missing absolute frozen input')
    need(type(ref['bytes']) is int and ref['bytes'] > 0 and
         bool(re.fullmatch('[0-9a-f]{64}', ref['sha256'])), 'invalid frozen input identity')
    need(path.stat().st_size == ref['bytes'] and file_hash(path) == ref['sha256'], 'frozen input changed')
    return path


def load_spec(ref):
    value = json.loads(pinned(ref).read_bytes())
    need(value.get('schema') in ('research_cell_batch_v1', 'research_cell_batch_v2') and value.get('author') == '/root', 'Root batch spec required')
    migrated = value['schema'] == 'research_cell_batch_v2'
    if migrated:
        need(type(value.get('dependencies')) is dict, 'spec-injected dependencies required')
        for entry in value['dependencies'].values():
            need(type(entry) is dict and set(entry) == {'module_ref', 'function'}, 'strict dependency contract required')
            pinned(entry['module_ref'])
            need(type(entry['function']) is str and entry['function'].isidentifier(), 'dependency function invalid')
    need(value.get('purpose') in ('research', 'engineering_fixture'), 'explicit batch purpose required')
    need(value.get('new_subagents') == 0 and type(value.get('max_workers')) is int and
         1 <= value['max_workers'] <= 8, 'single Root and at most eight workers required')
    if value['max_workers'] > 3:
        need(migrated and 'resource_control' in value['dependencies'] and
             value.get('parameters', {}).get('resource_control', {}).get('target_workers') == value['max_workers'],
             'expanded workers require the pinned resource-control dependency and matching target')
    need(value.get('automatic_retry') is False and value.get('Backtesting_imported75') == 'deferred', 'scope or retry differs')
    cells = value.get('cells')
    need(type(cells) is list and cells and len({c['cell_id'] for c in cells}) == len(cells), 'unique cells required')
    for cell in cells:
        need(bool(re.fullmatch(r'[A-Za-z0-9_-]{1,100}', cell['cell_id'])), 'cell path leaves batch')
        need(all(cell.get(k) for k in ('cell_id', 'lane', 'execution_model', 'cohort', 'roles', 'stages')), 'incomplete cell contract')
        names = [s['name'] for s in cell['stages']]
        need(len(set(names)) == len(names) and all(n in ('Source', 'Pure', 'M', 'N', 'review', 'PUBLIC', 'archive', 'close')
             for n in names), 'unknown or duplicate stage')
        for key in ('definition_ref', 'base_lineage_ref'):
            pinned(cell[key])
        for stage in cell['stages']:
            if 'saved_result_ref' in stage:
                pinned(stage['saved_result_ref'])
            else:
                if migrated:
                    function = stage.get('function_ref', {})
                    need(set(function) == {'module', 'function', 'stage_version'}, 'strict src function reference required')
                    need(type(function['module']) is str and bool(re.fullmatch(r'quant_research\.continuity\.models\.[a-z_]+', function['module'])), 'model module required')
                    need(type(function['function']) is str and function['function'].isidentifier(), 'invalid stage function')
                    need(type(function['stage_version']) is int and function['stage_version'] > 0, 'positive stage version required')
                    module_path = pinned(stage['module_ref'])
                    expected = Path(__file__).parent/'models'/(function['module'].split('.')[-1]+'.py')
                    need(module_path.resolve() == expected.resolve(), 'function/module path mismatch')
                else:
                    need(stage.get('call_style') in ('reference', 'namespace'), 'legacy call signature must be explicit')
                    need(pinned(stage['entrypoint_ref']).suffix == '.py', 'preserved Python module required')
                request = json.loads(pinned(stage['request_ref']).read_bytes())
                need(all(k in request for k in stage.get('request_required_fields', ())), 'required request field missing')
                need(all(request.get(k) is not None for k in stage.get('request_non_null_fields', ())),
                     'required request reference is NULL')
            if 'timing' in stage:
                timing = stage['timing']
                from .cell_clock import TOP_LEVEL
                need(set(timing) == {'cell_id', 'root', 'outer_span', 'rules'}, 'strict observation contract required')
                need(timing['outer_span'] in TOP_LEVEL and type(timing['cell_id']) is str, 'invalid clock span/cell')
                nas_output(timing['root'])
                for rule in timing['rules']:
                    pinned(rule['module_ref'])
                    need(type(rule['function']) is str and rule['function'].isidentifier(), 'invalid observer function')
                    need(rule['span'].split('.')[0] in TOP_LEVEL, 'invalid observer span')
                    if 'begin_phase' in rule:
                        need(rule['begin_phase'] in TOP_LEVEL, 'invalid observer phase')
                    if 'returned_function' in rule:
                        target = rule['returned_function']
                        pinned(target['module_ref'])
                        need(type(target['function']) is str and target['function'].isidentifier(), 'invalid observed factory function')
                        need(target['span'].split('.')[0] in TOP_LEVEL, 'invalid observed factory span')
            need(type(stage.get('accepted_status')) is str, 'original success status must be explicit')
    # Reject numpy/time/path serialization errors before any legacy callable.
    json.dumps(json_value(value), allow_nan=False)
    return value


def nas_output(root):
    root = Path(root)
    need(resolved_nas_unc(root) is not None, 'batch state/logs must be NAS; no D fallback')
    return root
