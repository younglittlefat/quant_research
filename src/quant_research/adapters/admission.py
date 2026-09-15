"""I/O boundary for the bundled, versioned projection of published decisions."""
from importlib.resources import files
import json
from pathlib import Path

from quant_research.core.admission import memory_admission
from quant_research.core.experiment import EvidenceError
from .storage import file_hash


def assess_feasibility(card, *, workspace='.'):
    """Validate a return-blind research judgement, never infer statistical power."""
    required = ['parent_mechanism', 'history_refs', 'source_status', 'coverage',
                'publication_frequency', 'effective_events', 'vintage_status',
                'question', 'decision', 'reason', 'next_step']
    missing = [key for key in required if key not in card or card[key] is None and key != 'effective_events']
    if missing:
        raise EvidenceError('research_feasibility', 'feasibility fields missing', fields=missing)
    for key in ['parent_mechanism', 'coverage', 'publication_frequency', 'question', 'reason', 'next_step']:
        if not isinstance(card[key], str) or not card[key].strip():
            raise EvidenceError('research_feasibility', 'feasibility explanation missing', field=key)
    if card['source_status'] not in ['available', 'bounded_gap', 'unavailable', 'unknown']:
        raise EvidenceError('research_feasibility', 'unknown source readiness')
    if card['vintage_status'] not in ['verified', 'conditional', 'unknown']:
        raise EvidenceError('research_feasibility', 'unknown vintage qualification')
    if card['decision'] not in ['proceed_historical', 'bounded_probe', 'stop']:
        raise EvidenceError('research_feasibility', 'unknown feasibility decision')
    count = card['effective_events']
    if count is not None and (type(count) is not int or count < 0):
        raise EvidenceError('research_feasibility', 'effective events must be a count or unknown')
    if card['decision'] == 'proceed_historical' and (card['source_status'] != 'available' or not count):
        raise EvidenceError('research_feasibility', 'complete inputs and actual events required before replay')
    if not isinstance(card['history_refs'], list) or not card['history_refs']:
        raise EvidenceError('research_feasibility', 'historical lookup evidence required')
    for ref in card['history_refs']:
        path = Path(workspace)/ref['path']
        if not path.is_file() or file_hash(path) != ref['sha256']:
            raise EvidenceError('research_feasibility', 'historical lookup evidence changed')
    return {**card, 'schema': 1, 'returns_computed_by_check': False, 'deployment_qualified': False,
            'scope': 'Researcher-supplied feasibility judgement; formal activity, power and source gates remain required'}


def admit_research(designs, sources, reopening=None, *, adapter=None):
    from .central import published_memory
    memory = published_memory()
    for item, proposal in (reopening or {}).items():
        for ref in proposal.get('evidence_refs', []):
            if not isinstance(ref, dict) or not ref.get('path') or not ref.get('sha256'):
                raise EvidenceError('research_memory', 'evidence needs path and hash', item=item)
            path = Path(ref['path'])
            if not path.is_file() or file_hash(path) != ref['sha256']:
                raise EvidenceError('research_memory', 'reopening evidence missing or changed', item=item, file=str(path))
    from .source_change import verify_source_changes
    changes=verify_source_changes(adapter,memory['decisions'],reopening) if adapter is not None and reopening else {}
    result = memory_admission(designs, memory['decisions'], sources=sources, reopening=reopening,verified_changes=changes)
    from ..core.knowledge import search_memory
    related={d.item_id:search_memory(memory,query=d.formula_key.split(':')[1] if ':' in d.formula_key else d.formula_key,limit=5) for d in designs}
    return {**result, 'memory_source': memory['source'], 'memory_sha256': memory['source_sha256'],
            'related_evidence':related,'related_evidence_is_approval':False}
