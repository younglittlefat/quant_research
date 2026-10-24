"""Select a frozen original AER class; never implement targets or accounting.

The original annual selector is retained verbatim in the ordinary branch.
The finite branch accepts one reviewed immutable constructor, and verifies
that its financial methods are the identical inherited original functions.
"""
from copy import deepcopy
from pathlib import Path

ANNUAL_SHA = '724f805c0d60539010fa3b58a8648c08c92175f619803073d7e96d2d482b7112'
FINITE_SHA = '87b1fa242ec436d38e5d93e99275a25e88bc8bac606592e63ba57c1e9112e6e4'
STAGE_VERSION = 1


def require_original_class(adapter):
    from quant_research.adapters.storage import file_hash
    from quant_research.continuity.contracts import require
    cls = type(adapter)
    initializer = cls.__dict__.get('__init__')
    require(initializer is not None, 'original AER constructor is required')
    digest = file_hash(initializer.__code__.co_filename)
    if cls.__name__ == 'PeriodAER':
        require(digest == ANNUAL_SHA, 'original PeriodAER source changed')
    else:
        require(cls.__name__ == 'FiniteC889PeriodAER' and digest == FINITE_SHA,
                'unknown original AER class')
        parent = cls.__bases__[0]
        require(parent.__name__ == 'PeriodAER' and
                file_hash(parent.__init__.__code__.co_filename) == ANNUAL_SHA,
                'finite AER has another financial parent')
        for name in ('preflight', 'replay', 'audit', 'targets', 'base_targets'):
            require(getattr(cls, name) is getattr(parent, name),
                    'finite AER financial function was overridden', method=name)
    return cls


def prepare(request):
    from quant_research.adapters.storage import read_json
    from quant_research.continuity.contracts import require, verify_ref
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.continuity.execution import prepare as original_prepare

    workspace = Path.cwd()
    config = request['config']
    require(set(config) == {'schema', 'original_benchmark', 'scope_ref'},
            'unknown original PeriodAER adapter configuration')
    require(config['schema'] == 'original_PeriodAER_selection_v1',
            'unknown native adapter selection')
    scope = read_json(verify_ref(config['scope_ref'], workspace))
    experiment = request['experiment']
    item = experiment['item_id']
    cells = [c for c in scope['cases'] if c['item'] == item
             and c['candidate_id'] == candidate_identity(experiment)
             and c['window'] == request['window']]
    require(len(cells) == 1, 'job must select one exact frozen definition/cohort')
    cell = cells[0]
    require(cell['experiment'] == experiment and request['window'] == cell['window'],
            'original complete definition/cohort changed')
    require(request['lane'] == 'adaptive_etf_rotation'
            and request['execution']['initial_cash'] == 50000
            and not request['execution']['initial_positions'],
            'original AER capital or execution changed')
    benchmark = config['original_benchmark']
    mandate = request['mandate']
    require(benchmark == mandate['benchmarks'][mandate['target']],
            'native selection changed the real contract Base')
    base = original_prepare(benchmark, deepcopy(request), workspace, role='benchmark')
    original = base['adapter']
    original_class = require_original_class(original)
    require(original.item_id is None, 'original AER benchmark class required')
    adapter = original_class(original.period_config, request['window'],
                             item_id=item, cohort=cell['cohort'])
    controls = list(adapter.row['controls'])
    if len(controls) == 1:
        controls.append('deployed_base')
    require(adapter.specs[0].to_dict() == experiment
            and adapter.sources == original.sources
            and adapter.sessions.equals(original.sessions)
            and adapter.role_names == ['candidate', *controls]
            and len(adapter.account_jobs) == 3*len(adapter.role_names),
            'original financial class, sources, calendar or complete roles changed')
    targets, details = adapter.targets(item, 0)
    adapter.preflight(targets, details)
    return {**base,
            '_original_benchmark_dependency_receipt': deepcopy(base['_dependency_receipt']),
            'adapter': adapter, 'targets': targets,
            'details': details, 'sessions': adapter.sessions}
