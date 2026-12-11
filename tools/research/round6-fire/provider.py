"""Pinned provider for the actual deployed FIRE strategy's historical targets."""
from pathlib import Path
from quant_research.core.experiment import EvidenceError
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_reference import FIREReference

BASE_ID = 'bank_fire_i9a3_exdiv_reentry_margin_veto'


def prepare(request):
    config = request['config']
    if request['lane'] != 'bank_fire_cashflow' or config['strategy_id'] != BASE_ID:
        raise EvidenceError('continuity', 'unknown FIRE deployed Base identity')
    path = Path(config['snapshot_root'])
    if not path.is_absolute():
        raise EvidenceError('source', 'FIRE snapshot root must be explicit and absolute')
    adapter = FIREReference(Context(path, initial_cash=request['execution']['initial_cash']),
                            **request['window'])
    if adapter.snapshot.identity != config['source_identity']:
        raise EvidenceError('source', 'FIRE snapshot differs from frozen Base source')
    targets, details = adapter.base_targets()
    return {'adapter': adapter, 'targets': targets, 'details': details,
            'sessions': adapter.evaluation_sessions}
