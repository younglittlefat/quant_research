"""Compare the actual frozen finite constructor with the src selection entry."""
from copy import deepcopy
import json
import math
from pathlib import Path
import time

import numpy as np
import pandas as pd

from quant_research import runner
from quant_research.adapters.storage import json_value, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.delivery import candidate_identity
from quant_research.continuity.execution import prepare as original_prepare
from quant_research.continuity.models import period_aer_selection


def exact(a, b, path='$', counts=None, seen=None):
    counts = counts if counts is not None else dict(nodes=0, leaves=0, frames=0)
    seen = seen if seen is not None else set()
    counts['nodes'] += 1
    assert type(a) is type(b) or (type(a).__name__ == type(b).__name__ and hasattr(a, '__dict__')), ('type', path)
    if a is b:
        return counts
    pair = id(a), id(b)
    if pair in seen:
        return counts
    if isinstance(a, pd.DataFrame):
        pd.testing.assert_frame_equal(a, b, check_exact=True, check_flags=True)
        counts['frames'] += 1
        counts['leaves'] += a.size
    elif isinstance(a, pd.Series):
        pd.testing.assert_series_equal(a, b, check_exact=True)
        counts['leaves'] += a.size
    elif isinstance(a, pd.Index):
        pd.testing.assert_index_equal(a, b, exact=True)
        counts['leaves'] += len(a)
    elif isinstance(a, np.ndarray):
        assert a.dtype == b.dtype and a.shape == b.shape, ('array', path)
        np.testing.assert_array_equal(a, b, strict=True)
        counts['leaves'] += a.size
    elif isinstance(a, dict):
        assert a.keys() == b.keys(), ('keys', path)
        seen.add(pair)
        for key in a:
            exact(a[key], b[key], path+'.'+str(key), counts, seen)
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b), ('length', path)
        seen.add(pair)
        for index, (left, right) in enumerate(zip(a, b)):
            exact(left, right, path+'['+str(index)+']', counts, seen)
    elif hasattr(a, '__dict__'):
        seen.add(pair)
        exact(vars(a), vars(b), path+'.__dict__', counts, seen)
    else:
        counts['leaves'] += 1
        assert (a == b) or (isinstance(a, float) and math.isnan(a) and math.isnan(b)), ('value', path)
    return counts


def qualify(*, template_request, mandate, legacy_selector_ref, output, guard):
    """One regression pair per saved cohort, no accounts, all fields compared."""
    output = Path(output)
    output.mkdir(exist_ok=False)
    benchmark = mandate['benchmarks'][mandate['target']]
    results, types = [], {}
    for item, cohort in [('AER234-05', 'continuous'), ('AER235-01', 'cash_start_2020')]:
        guard()
        route = next(row for row in benchmark['config']['finite_routes']
                     if row['item_id'] == item and row['cohort'] == cohort)
        catalog = json.loads(verify_ref(route['config']['catalog_ref'], Path.cwd()).read_bytes())
        experiment = catalog['items'][item]['experiment']
        assert candidate_identity(experiment) == route['candidate_id']
        request = {**deepcopy(template_request), 'experiment':experiment,
                   'window':route['window'], 'mandate':mandate, 'execution':mandate['execution']}
        scope = dict(cases=[dict(item=item, candidate_id=route['candidate_id'], cohort=cohort,
                                window=route['window'], experiment=experiment)])
        folder = output/(item+'-'+cohort)
        folder.mkdir()
        write_json(folder/'scope.json', scope)
        request['config'] = dict(schema='original_PeriodAER_selection_v1',
                                original_benchmark=benchmark, scope_ref=reference(folder/'scope.json'))
        tick = time.perf_counter()
        base = original_prepare(benchmark, deepcopy(request), Path.cwd(), role='benchmark')
        original = base['adapter']
        cls = type(original)
        assert cls.__name__ == 'FiniteC889PeriodAER'
        adapter = cls(original.period_config, request['window'], item_id=item, cohort=cohort)
        targets, details = adapter.targets(item, 0)
        adapter.preflight(targets, details)
        left = {**base, '_original_benchmark_dependency_receipt':deepcopy(base['_dependency_receipt']),
                'adapter':adapter, 'targets':targets, 'details':details, 'sessions':adapter.sessions}
        a_seconds = time.perf_counter()-tick
        tick = time.perf_counter()
        right = period_aer_selection.prepare(deepcopy(request))
        b_seconds = time.perf_counter()-tick
        counts = exact(left, right)
        native = []
        for role, target, cost, delay, withdrawal in adapter.account_jobs:
            values = []
            for branch in (left, right):
                ad = branch['adapter']
                frame, info = ad.targets(ad.keys[0], ad.target_directions[target])
                preflight = ad.preflight(frame, info)
                values.append(dict(identity=runner.account_identity(ad, frame, info,
                    cost=cost, delay=delay, withdrawal=withdrawal), preflight=preflight,
                    targets=frame, details=info))
            exact(values[0], values[1], counts=counts)
            native.append(dict(role=role, identity=json_value(values[0]['identity'])))
        # Cached direction frames and every adapter field must still agree.
        exact(vars(left['adapter']), vars(right['adapter']), counts=counts)
        types[cls.__module__+'.'+cls.__qualname__] = cls.__bases__[0].__module__+'.'+cls.__bases__[0].__qualname__
        write_json(folder/'full-NI.json', native)
        row = dict(item=item, cohort=cohort, all_fields_exact=True, comparison_counts=counts,
            A_seconds=a_seconds, B_seconds=b_seconds, B_over_A=b_seconds/a_seconds,
            A_entry='actual frozen benchmark prepare + its original selected constructor/targets/preflight',
            B_entry=reference(period_aer_selection.__file__), full_NI_ref=reference(folder/'full-NI.json'),
            financial_calls=0, production_writes=0)
        write_json(folder/'comparison.json', row)
        results.append(row)
    write_json(output/'comparison.json', results)
    ratio = max(row['B_over_A'] for row in results)
    result = dict(schema='original_AER_selection_full_field_admission_v1', author='/root',
        status='passed' if ratio <= 1.10 else 'timing_regression_requires_AB_BA_AB',
        all_fields_exact=True, financial_calls=0, production_writes=0, B_over_A=ratio,
        selector_ref=reference(period_aer_selection.__file__), legacy_selector_ref=legacy_selector_ref,
        finite_constructor_sha256=period_aer_selection.FINITE_SHA,
        original_constructor_type_mapping=types, actual_comparison_ref=reference(output/'comparison.json'),
        scope='Original finite constructor, all prepared-return/adapter/target/detail/preflight fields and every full native NI; no pool account dispatch.')
    write_json(output/'result.json', result)
    return reference(output/'result.json')
