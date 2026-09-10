"""I/O boundary for the bundled, versioned projection of published decisions."""
from importlib.resources import files
import json
from pathlib import Path

from quant_research.core.admission import memory_admission
from quant_research.core.experiment import EvidenceError
from .storage import file_hash


def admit_research(designs, sources, reopening=None):
    memory = json.loads(files('quant_research').joinpath('data/research_memory.json').read_text(encoding='utf-8'))
    for item, proposal in (reopening or {}).items():
        for ref in proposal.get('evidence_refs', []):
            if not isinstance(ref, dict) or not ref.get('path') or not ref.get('sha256'):
                raise EvidenceError('research_memory', 'evidence needs path and hash', item=item)
            path = Path(ref['path'])
            if not path.is_file() or file_hash(path) != ref['sha256']:
                raise EvidenceError('research_memory', 'reopening evidence missing or changed', item=item, file=str(path))
    result = memory_admission(designs, memory['decisions'], sources=sources, reopening=reopening)
    return {**result, 'memory_source': memory['source'], 'memory_sha256': memory['source_sha256']}
