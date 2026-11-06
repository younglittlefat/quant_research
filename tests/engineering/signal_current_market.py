"""Historical engineering CLI over the public finite-source assembler."""
import argparse
from pathlib import Path

from quant_research.adapters.storage import read_json
from quant_research_signal_runtime.market import assemble_market as assemble


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = assemble(read_json(args.config), args.output)
    print({key: result[key] for key in ('snapshot_identity', 'exchange_events', 'locked_raw_rows')})
