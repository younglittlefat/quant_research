"""Check a frozen provider through the same boundary used by research run.

This command produces engineering evidence, never task/publication authority.
Formal dispatch still uses quant_research.cli research task/continue/run.
"""
import argparse
import json
from pathlib import Path
import sys
import time

from quant_research.adapters.storage import write_json
from quant_research.adapters.central import CentralStore
from quant_research.core.nas_paths import resolved_nas_unc
from quant_research.continuity.execution import prepare
from quant_research.continuity.session import verify_workspace_runtime
from quant_research.runner import frame_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider', type=Path, required=True)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, default=Path.cwd())
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    archive = resolved_nas_unc(CentralStore().archive_root/'quant_research')
    output = resolved_nas_unc(args.output)
    if archive is None or output is None or not output.is_relative_to(archive/'tests'):
        parser.error('engineering output must be under the actual NAS archive tests directory')
    relative = output.relative_to(archive/'tests')
    if len(relative.parts) < 2 or not relative.parts[0].startswith('signal-'):
        parser.error('use an independent tests/signal-* engineering output root')
    if args.output.exists():
        parser.error('output already exists; keep the earlier attempt')
    started = time.perf_counter()
    result = {'status': 'failed', 'scope': 'provider engineering check; no research dispatch or account replay'}
    try:
        result['installation'] = verify_workspace_runtime(args.workspace)
        provider = json.loads(args.provider.read_bytes())
        request = json.loads(args.request.read_bytes())
        prepared = prepare(provider, request, args.workspace, role=provider['config']['role'])
        result.update(status='passed', provider=provider['entrypoint'],
            targets=frame_identity(prepared['targets']), receipt=frame_identity(prepared['details']['receipt']),
            decisions=[str(d.date()) for d in prepared['details']['decisions']],
            implementation=prepared['details'].get('_implementation_check'),
            dependency_receipt=prepared['_dependency_receipt'], preparation=prepared['signal_preparation'])
    except Exception as error:
        result['error'] = {'type': type(error).__name__, 'message': str(error)}
    result['seconds'] = time.perf_counter()-started
    write_json(args.output, result)
    print(json.dumps({'status': result['status'], 'output': str(args.output), 'seconds': result['seconds']}))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
