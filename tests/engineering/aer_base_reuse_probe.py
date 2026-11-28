"""Measure reuse of the two ETF strategies' admitted Base, including its real consumers."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import environment_identity, require
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime import aer_deployed


TASK = 'adaptive_etf_rotation/research-45033db8c56d4c69964c347c5d90aaf2'
REVISION = '3db189fc4d2e56f6f3b3f1b657f045cb55fda6733ccc7569dab20695b0e67862'
READBACK = '98991d7e46ee2c5b26d55955796e69819ad2fd03c73d34b1a78c6450c98a87ed'
FORMATION = '32bd7635bb6fd0bd19f50c50a0375e44a9fcc1d43740b97bdd3b03a32082422f'


def request():
    env = environment_identity()
    return dict(raw_source_calls='52750f2205f1834bf974948a5f3c97b81cbf8913a8826ee9b9c11e95fd456f90',
                calendar='1f8836ca7f1e9e1b1b46711c5ae0a4f9a346f98f3ffe78b68fb76fc63c83e165',
                policy=aer_deployed.C889_POLICY_SHA, window={'start': '2020-01-02', 'end': '2026-09-30'},
                cash=50000, positions={}, code=aer_deployed._native_code_hashes(),
                environment={k: env[k] for k in ('system', 'machine', 'python', 'packages')},
                threads=env['process']['numeric_threads'])


def match(wanted, receipt, policy, environment):
    actual = dict(raw_source_calls=receipt['raw_source_calls_ref']['sha256'],
                  calendar=receipt['calendar_ref']['sha256'], policy=receipt['policy_ref']['sha256'],
                  window=receipt['account_window'], cash=policy['initial_cash'], positions=policy['initial_positions'],
                  code=receipt['native_code_sha256'], environment={k: environment[k] for k in ('system', 'machine', 'python', 'packages')},
                  threads=environment['process']['numeric_threads'])
    require(actual == wanted, 'Historical Base request differs from its approved computation')


def resolve(store, refs):
    sizes = {r['sha256']: r['bytes'] for r in refs}
    return store.resolve_many(sizes, expected_sizes=sizes, io_workers=1)


def decode_stream(payload, reference):
    require(len(payload) == reference['bytes'] and sha256(payload).hexdigest() == reference['sha256'],
            'Base decision stream failed its published integrity check')
    return [json.loads(line) for line in payload.splitlines()]


def inspect(store, wanted):
    started = perf_counter()
    review, revision = store.get('operational_review', TASK, REVISION)
    require(revision == REVISION, 'Unexpected historical publication')
    evidence = read_json(store.resolve(review['result_ref']['sha256']))['evidence_refs']
    approved = {r['sha256'] for r in evidence}
    require({READBACK, FORMATION} <= approved, 'Historical publication lacks the required proofs')
    proof = read_json(store.resolve(READBACK))
    formation = read_json(store.resolve(FORMATION))
    receipt_sha = proof['receipt_ref']['sha256']
    require(receipt_sha in approved, 'Unbound Base reconstruction receipt')
    receipt = read_json(store.resolve(receipt_sha))
    policy = read_json(store.resolve(receipt['policy_ref']['sha256']))
    match(wanted, receipt, policy, formation['environment'])
    anchor_seconds = perf_counter() - started

    marker = perf_counter()
    refs = [receipt[k] for k in ('raw_source_calls_ref', 'calendar_ref', 'new_stream_ref', 'new_target_ref',
                                 'new_receipt_ref', 'historical_targets_ref', 'historical_receipt_ref')]
    refs.extend(x['verified_object'] for x in receipt['raw_tables'])
    paths = resolve(store, refs)
    def path(name):
        return paths[receipt[name]['sha256']]
    calls = read_json(path('raw_source_calls_ref'))
    require(calls == [x['call'] for x in receipt['raw_tables']] and len(calls) == proof['data_inputs_verified'] == 25
            and all(c['sha256'] == x['verified_object']['sha256'] for c, x in zip(calls, receipt['raw_tables'])),
            'Frozen raw sources differ')
    dates = aer_deployed._c889_sessions(dict(receipt['calendar_ref'], path=str(path('calendar_ref'))),
                                        wanted['window']['end'], Path.cwd())
    resolve_seconds = perf_counter() - marker

    marker = perf_counter()
    rows = decode_stream(path('new_stream_ref').read_bytes(), receipt['new_stream_ref'])
    target = pd.read_parquet(path('new_target_ref')).set_index('formation_date')
    original = pd.read_parquet(path('historical_targets_ref')).set_index('formation_date')
    pd.testing.assert_frame_equal(target, original, check_exact=True)
    old = pd.read_parquet(path('historical_receipt_ref'))
    generated = pd.read_parquet(path('new_receipt_ref'))
    fields = proof['common_receipt_fields_exact']
    pd.testing.assert_frame_equal(generated[fields], old[fields], check_exact=True)
    delta = generated.input_rows - old.input_rows
    differences = dict(zip(old.formation_date[delta.ne(0)].dt.strftime('%Y-%m-%d'), delta[delta.ne(0)]))
    expected = {x['date']: x['reformed_rows'] - x['original_rows'] for x in proof['receipt_input_row_differences']}
    require(differences == expected, 'Historical source count differences changed')
    require([x['as_of_date'] for x in rows] == dates == list(target.index.strftime('%Y-%m-%d'))
            and list(old.formation_date.dt.strftime('%Y-%m-%d')) == dates
            and [canonical_hash(x['decision']) if x['decision'] else None for x in rows]
            == old.original_decision_sha256.tolist(), 'Base decision stream differs')
    decoded = pd.DataFrame([x['decision']['target_weights'] if x['decision'] else {} for x in rows],
                           index=target.index).fillna(0.)
    require(set(decoded.columns) <= set(target.columns), 'Unexpected Base carrier')
    pd.testing.assert_frame_equal(decoded.reindex(columns=target.columns, fill_value=0.), target, check_exact=True)
    validation_seconds = perf_counter() - marker
    base_seconds = perf_counter() - started

    marker = perf_counter()
    manifests = resolve(store, formation['cells'])
    cells = [read_json(manifests[x['sha256']]) for x in formation['cells']]
    routes = resolve(store, [c['roles']['deployed']['targets_ref'] for c in cells])
    consumers = {}
    for c in cells:
        route = pd.read_parquet(routes[c['roles']['deployed']['targets_ref']['sha256']]).set_index('formation_date')
        calendar = target.index if c['cohort'] == 'continuous' else target.index[target.index.year == int(c['cohort'][-4:])]
        view = target.loc[calendar]
        require(view.index.equals(route.index) and set(view.columns) <= set(route.columns), 'Cohort routing changed')
        pd.testing.assert_frame_equal(view.reindex(columns=route.columns, fill_value=0.), route, check_exact=True)
        consumers.setdefault(c['item'], []).append(c['cohort'])
    require(len(consumers) == 2 and all(len(set(v)) == 8 for v in consumers.values()), 'Incomplete cohort coverage')
    result = dict(base_seconds=base_seconds, publication_and_identity_seconds=anchor_seconds,
                  source_and_output_hash_checks_seconds=resolve_seconds, decision_and_target_check_seconds=validation_seconds,
                  route_check_seconds=perf_counter()-marker, total_seconds=perf_counter()-started,
                  decisions=len(rows), actual=sum(x['decision'] is not None for x in rows), target_cells=target.size,
                  source_row_exceptions=len(differences), consumer_cells=len(cells), key=canonical_hash(wanted))
    return result, receipt, policy, formation['environment']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), 'Choose a new engineering evidence file')
    wanted = request()
    timings = []
    for _ in range(3):
        observation, receipt, policy, environment = inspect(CentralStore(), wanted)
        timings.append(observation)
    rejected = []
    for k in wanted:
        altered = dict(wanted)
        if k == 'environment':
            altered[k] = dict(wanted[k], python='different')
        else:
            altered[k] = 'different'
        try:
            match(altered, receipt, policy, environment)
        except ValueError:
            rejected.append(k)
    require(set(rejected) == set(wanted), 'Changed input was accepted')
    try:
        decode_stream(b'{}', receipt['new_stream_ref'])
    except ValueError:
        pass
    else:
        raise AssertionError('Truncated output was accepted')
    write_json(args.output, dict(timings=timings, rejected=rejected, damaged_stream_rejected=True, publication=REVISION, readback=READBACK,
                                 source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(), request=wanted))


if __name__ == '__main__':
    main()
