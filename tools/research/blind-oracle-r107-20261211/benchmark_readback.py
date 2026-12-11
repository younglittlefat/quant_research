"""Read-only ABBA: original/optimized R107 full-book audits and table decode.

The baseline directory contains the frozen original review_r107_continuous.py,
review_a_accounts.py and r107_o2_account_review.py. It is evidence, not a checkout.
"""
import argparse
import gc
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import sys
from time import perf_counter, process_time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]
import pandas as pd
from quant_research.adapters.placement import apply, process_memory
from quant_research.adapters.readback import FrozenReadback


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def fingerprint(result):
    """All decoded values/dtypes/ordering and financial summaries, outside timing."""
    h = sha256()
    for receipt, accounts, refs in result:
        h.update(json.dumps([receipt, refs], sort_keys=True).encode())
        for key, account in accounts.items():
            h.update(str(key).encode())
            h.update(json.dumps(account['summary'], sort_keys=True, default=str).encode())
            for name, frame in account['tables'].items():
                h.update(name.encode())
                h.update(str([(str(c), str(d)) for c,d in zip(frame.columns,frame.dtypes)]).encode())
                h.update(pd.util.hash_pandas_object(frame, index=True).to_numpy().tobytes())
    return h.hexdigest()


def run(args):
    placement = apply()
    if placement['status'] not in ('applied', 'homogeneous'):
        raise RuntimeError(f'Uncontrolled CPU placement: {placement}')
    baseline = module('original_review', args.baseline/'review_r107_continuous.py')
    current = module('current_review', Path(__file__).with_name('review_r107_continuous.py'))
    old_o2 = module('original_o2', args.baseline/'r107_o2_account_review.py')
    new_o2 = module('current_o2', ROOT/'ops/blind_oracle/r107_o2_account_review.py')
    paths = sorted((args.evidence/'o3/continuous-accounts').glob('*/verified.json'))
    assert len(paths) == 9
    receipts = [json.loads(p.read_bytes()) for p in paths]
    tables = [t for r in receipts for a in r['accounts'] for t in a['tables']]
    source_paths = [args.baseline/n for n in ('review_r107_continuous.py','review_a_accounts.py','r107_o2_account_review.py')]
    source_paths += [Path(__file__), Path(__file__).with_name('review_r107_continuous.py'), ROOT/'src/quant_research/adapters/readback.py', ROOT/'ops/blind_oracle/r107_o2_account_review.py', ROOT/'src/quant_research/continuity/account_summary.py']
    report = dict(placement=placement, python=sys.version, pandas=pd.__version__,
                  cache='OS/NAS cache warm; fresh operation reader for every arm; no persistent result cache',
                  receipts=[dict(path=str(p),sha256=sha256(p.read_bytes()).hexdigest()) for p in paths],
                  sources={str(p):sha256(p.read_bytes()).hexdigest() for p in source_paths},
                  workload=dict(receipts=9, accounts=sum(len(r['accounts']) for r in receipts),
                                table_refs=len(tables), distinct_paths=len({t['path'] for t in tables})), samples=[])
    # Symmetric unmeasured file warming; do not flush production caches.
    for path in {t['path'] for t in tables}: Path(path).read_bytes()
    reference = None
    for block in range(args.blocks if 'full_review' in args.stages else 0):
        for arm in 'ABBA':
            gc.collect()
            reads = [0]; original_read = Path.read_bytes
            def observed_read(path):
                reads[0] += 1
                return original_read(path)
            session = FrozenReadback(lambda ref: ref['path'])
            Path.read_bytes = observed_read
            start, cpu = perf_counter(), process_time()
            try:
                if arm == 'A': result = [baseline.receipt_record(p.parent) for p in paths]
                else: result = [current.receipt_record(p.parent, session) for p in paths]
            finally:
                elapsed, used = perf_counter()-start, process_time()-cpu
                Path.read_bytes = original_read
            output = fingerprint(result)
            if reference is None: reference = output
            assert reference == output, (block, arm, 'full audit output differs')
            row = dict(block=block,arm=arm,stage='full_review',wall_seconds=elapsed,cpu_seconds=used,
                       reads=reads[0],output_sha256=output,memory=process_memory(os.getpid()))
            report['samples'].append(row)
            print(json.dumps(row),flush=True)
            del result, session
    # Decode stage and existing O2 audit have their own ABBA; not stacked into full-review time.
    for stage in [s for s in args.stages if s != 'full_review']:
        if stage == 'o2_audit':
            # Warm this workload's receipts, handoff and directory metadata too.
            for m in (old_o2, new_o2):
                m.audit(args.evidence/'o2/account-stage',ROOT/'reports/blind-oracle-r107-20261211/allocation')
        expected = None
        for block in range(args.blocks):
            for arm in 'ABBA':
                session = FrozenReadback(lambda ref: ref['path'])
                start,cpu=perf_counter(),process_time()
                if stage == 'decode':
                    frames = [baseline.checked_parquet(t) if arm == 'A' else current.checked_parquet(t,session) for t in tables]
                else:
                    m=old_o2 if arm=='A' else new_o2
                    value=m.audit(args.evidence/'o2/account-stage',ROOT/'reports/blind-oracle-r107-20261211/allocation')
                elapsed,used=perf_counter()-start,process_time()-cpu
                if stage == 'decode':
                    h=sha256()
                    for f in frames:
                        h.update(str(f.dtypes).encode());h.update(pd.util.hash_pandas_object(f,index=True).to_numpy().tobytes())
                    output=h.hexdigest();del frames
                else: output=sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()
                if expected is None:expected=output
                assert output==expected
                row=dict(block=block,arm=arm,stage=stage,wall_seconds=elapsed,cpu_seconds=used,output_sha256=output)
                report['samples'].append(row);print(json.dumps(row),flush=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',type=Path,required=True)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--blocks',type=int,default=3)
    parser.add_argument('--stages',nargs='+',choices=['full_review','decode','o2_audit'],
                        default=['full_review','decode','o2_audit'])
    run(parser.parse_args())
