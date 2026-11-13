"""Measure real read-only refreshes without HTTP observer polling.

Run with PYTHONPATH pointing at the version under test. Each process warms its
own service once, then times complete refreshes. Never creates research records.
Protocol bytes exclude TCP overhead; verified file bytes are logical reads.
"""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import time

import pymysql

import quant_research_observatory.app as app
import quant_research_observatory.benchmark_evidence as evidence


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False).encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--repeats', type=int, default=3)
    args = parser.parse_args()
    counters = {}
    read = pymysql.connections.Connection._read_bytes
    write = pymysql.connections.Connection._write_bytes
    original_object = evidence._object

    def counted_read(self, size):
        raw = read(self, size)
        counters['mysql_received_bytes'] += len(raw)
        return raw

    def counted_write(self, raw):
        counters['mysql_sent_bytes'] += len(raw)
        return write(self, raw)

    def counted_object(store, ref):
        path = original_object(store, ref)
        counters['evidence_verified_bytes'] += ref['byte_size']
        counters['evidence_verified_files'] += 1
        return path

    pymysql.connections.Connection._read_bytes = counted_read
    pymysql.connections.Connection._write_bytes = counted_write
    evidence._object = counted_object
    service = app.DashboardService(refresh_seconds=0)
    samples = []
    try:
        for i in range(args.repeats + 1):
            counters.update(mysql_received_bytes=0, mysql_sent_bytes=0,
                            evidence_verified_bytes=0, evidence_verified_files=0)
            wall, cpu = time.perf_counter(), time.process_time()
            service._refresh()
            elapsed, used = time.perf_counter() - wall, time.process_time() - cpu
            assert not service._error, service._error
            snap = service.snapshot()
            economic = {key: snap[key] for key in ('comparisons', 'strategies', 'stats')}
            economic['rankings'] = {lane: service.lane(lane)['lane']['rankings'] for lane in app.LANE_NAMES}
            sample = dict(phase='cold_start' if i == 0 else 'warm_refresh', wall_seconds=elapsed,
                          cpu_seconds=used, **counters, economic_sha256=digest(economic),
                          source_revision=snap['source_revision'], benchmark_revision=service.benchmarks.source['revision'])
            samples.append(sample)
            print(json.dumps(sample), flush=True)
        assert len({s['economic_sha256'] for s in samples}) == 1
        report = dict(module=app.__file__, samples=samples,
                      source_files={str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                                    for p in Path(app.__file__).parent.glob('*.py')},
                      wall_median=statistics.median(s['wall_seconds'] for s in samples[1:]),
                      cpu_median=statistics.median(s['cpu_seconds'] for s in samples[1:]))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding='utf8')
    finally:
        service.close()


if __name__ == '__main__':
    main()
