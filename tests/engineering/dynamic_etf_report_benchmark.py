"""Compare one verified round's uncached and cached reports under an isolated output root."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from ops.backtest_service import dynamic_round_report as report
from ops.backtest_service.dynamic_etf_round import read, sample_calendar, trend_market
from quant_research.adapters.central import CentralStore


def market_panels(spec):
    market = spec['market']
    source = CentralStore()
    files = {k:source.resolve(market[k]['sha256']) for k in ('packet','cash','payments','splits')}
    cash = {(r['symbol'],r['ex_date']):(r['record_date'],r['pay_date'],r['div_cash']) for r in read(files['cash'])}
    payments = {(r['symbol'],r['pay_date']):r for r in read(files['payments'])}
    return trend_market(files['packet'], market['packet'], read(files['splits'])['events'], cash,
                        {(r['symbol'],r['ex_date']) for r in market['post_split_cash']}, payment_terms=payments,
                        prefix_dates=lambda calendar:sorted(set.union(*sample_calendar(spec,calendar).values())))


def measure(root, spec, panels, output, cached):
    current = []
    requests, hashes, reads = Counter(), Counter(), Counter()
    panel_reads = []
    original_book, decode = report.book, report.pd.read_parquet

    def book(row, name):
        path, = [ref['path'] for ref in row['tables'] if ref['name'] == name+'.parquet']
        requests[path] += 1
        current.append(path)
        try:
            return original_book(row, name)
        finally:
            current.pop()

    def digest(raw):
        if current:
            hashes[current[-1]] += 1
        return sha256(raw)

    def parquet(source, *args, **kwargs):
        if current:
            reads[current[-1]] += 1
        elif isinstance(source, (str,Path)):
            panel_reads.append(str(source))
        return decode(source, *args, **kwargs)

    with patch.object(report,'book',book), patch.object(report,'sha256',digest), patch.object(report.pd,'read_parquet',parquet):
        start = perf_counter()
        if cached:
            report.write_report(root, spec, panels, report_dir=output)
        else:
            report._write_report(root, spec, panels, output)
        seconds = perf_counter() - start
    assert reads == hashes and set(reads) == set(requests) and not panel_reads
    if cached:
        assert max(reads.values()) == 1
    else:
        assert reads == requests
    return dict(seconds=seconds, requests=sum(requests.values()), table_files=len(reads),
                parquet_decodes=sum(reads.values()), sha256_checks=sum(hashes.values()),
                max_reads_per_file=max(reads.values()), panel_reads=len(panel_reads))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('round_root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    root, output = args.round_root.resolve(), args.output.resolve()
    if output.is_relative_to(REPO) or output.is_relative_to(root):
        parser.error('use a fresh engineering output directory outside the repository and the input round')
    output.mkdir(exist_ok=False, parents=True)
    spec = read(root/'protocol-freeze.json')
    panels = market_panels(spec)
    result = {mode:measure(root, spec, panels, output/mode, mode=='cached') for mode in ('uncached','cached')}
    def inventory(folder):
        return {p.relative_to(folder).as_posix():sha256(p.read_bytes()).hexdigest()
                for p in folder.rglob('*') if p.is_file()}
    result['exact_files'] = inventory(output/'cached')
    assert result['exact_files'] == inventory(output/'uncached') and 'scorecard.json' in result['exact_files']
    (output/'comparison.json').write_text(json.dumps(result, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
