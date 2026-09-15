"""Bounded replay process used by the continuity controller."""
import argparse
from pathlib import Path

from .execution import compute, evaluate
from ..adapters.storage import read_json, write_json, ResearchTiming, timing_context, RunStore
import os
from ..core.experiment import EvidenceError


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--request', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--workspace', type=Path, required=True)
    args = p.parse_args()
    try:
        request = read_json(args.request)
        timer = ResearchTiming(args.out/f'timing-{os.getpid()}.jsonl',
            run_id=timing_context().get('run_id', request['trial']['trial_id']),
            lane=request['lane'], trial_id=request['trial']['trial_id'])
        with timer.stage('worker_compute'):
            compute(request, args.out, args.workspace)
        with timer.stage('worker_evaluation'):
            write_json(args.out/'evaluation.json', evaluate(request, args.out, args.workspace))
            RunStore(args.out).event('evidence_available', trial_id=request['trial']['trial_id'],
                                    evidence_path=str(args.out/'evaluation.json'))
    except Exception as exc:
        kind = 'implementation'
        if isinstance(exc, EvidenceError):
            if exc.layer in ['source','timing','research_memory','execution_feasibility']: kind = 'data'
            elif exc.layer in ['accounting','audit','persistence','identity']: kind = 'accounting'
        elif isinstance(exc, (TimeoutError, ConnectionError)): kind = 'transient'
        write_json(args.out/'failure.json', {'kind':kind,'reason':str(exc)})
        raise


if __name__ == '__main__': main()
