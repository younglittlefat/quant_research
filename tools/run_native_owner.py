"""Single owner launcher for the existing main-workspace batch entries."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import runpy
import sys
import time
import traceback

from quant_research.adapters.storage import write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import nas_output
from quant_research.continuity.owner_lock import exclusive_owner


def main(entry, input_path):
    entry, input_path = entry.resolve(strict=True), input_path.resolve(strict=True)
    workspace = Path(__file__).resolve().parents[1]
    assert Path.cwd().resolve() == workspace
    assert entry.parent == workspace/'tools' and entry.name in {
        'run_native_aer_batch.py', 'run_native_fire_batch.py'}
    q = json.loads(input_path.read_bytes())
    assert q['author'] == '/root'
    lock_path = nas_output(q['owner_lock_path'])
    output = nas_output(q['output_root'])
    if q.get('purpose') == 'engineering_fixture':
        private = nas_output(q['parameters']['fixture_root']).resolve()
        assert lock_path.resolve().is_relative_to(private)
        assert output.resolve().is_relative_to(private)
    inputs = dict(input_ref=reference(input_path), entry_ref=reference(entry),
                  workspace=str(workspace), output_root=str(output))
    # Acquire before creating any per-owner output or touching a ledger.
    with exclusive_owner(lock_path, metadata=inputs) as identity:
        os.environ['QUANT_RESEARCH_OWNER_PID'] = str(os.getpid())
        os.environ['QUANT_RESEARCH_OWNER_LOCK'] = str(lock_path.resolve())
        control = output.with_name(output.name+'-owner-control')
        assert not control.exists()
        control.mkdir(parents=True)
        (control/'owner-start.json').write_text(json.dumps(identity, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
        (control/'executed-launcher.py').write_bytes(Path(__file__).read_bytes())
        tick = time.perf_counter()
        outcome = dict(status='completed', financial_outcome='Read the original entry result; launcher never infers closure.')
        try:
            assert reference(input_path) == inputs['input_ref'] and reference(entry) == inputs['entry_ref']
            sys.argv = [str(entry), '--input', str(input_path)]
            runpy.run_path(str(entry), run_name='__main__')
        except BaseException:
            outcome = dict(status='STOP', error=traceback.format_exc(), automatic_retry=False,
                           financial_outcome='Unknown; preserve stages and inspect original authoritative state.')
            raise
        finally:
            outcome.update(wall_seconds=time.perf_counter()-tick,
                           ended_at=datetime.now(timezone.utc).isoformat())
            write_json(control/'owner-end.json', outcome)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--entry', type=Path, required=True)
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args()
    main(args.entry, args.input)
