"""Bounded replay process used by the continuity controller."""
import argparse
from pathlib import Path

from .execution import compute, evaluate
from ..adapters.storage import read_json, write_json
from ..core.experiment import EvidenceError


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--request', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--workspace', type=Path, required=True)
    args = p.parse_args()
    try:
        request = read_json(args.request)
        compute(request, args.out, args.workspace)
        write_json(args.out/'evaluation.json', evaluate(request, args.out, args.workspace))
    except Exception as exc:
        kind = 'implementation'
        if isinstance(exc, EvidenceError):
            if exc.layer in ['source','timing','research_memory','execution_feasibility']: kind = 'data'
            elif exc.layer in ['accounting','audit','persistence','identity']: kind = 'accounting'
        elif isinstance(exc, (TimeoutError, ConnectionError)): kind = 'transient'
        write_json(args.out/'failure.json', {'kind':kind,'reason':str(exc)})
        raise


if __name__ == '__main__': main()
