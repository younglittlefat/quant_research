"""Assemble a finite reviewed FSTA market from frozen primary inputs.

No data fetching, strategy logic, ledger mutation or old-code loading. This
integration harness leaves original source bytes and historical prices intact.
"""
import argparse
from copy import deepcopy
from pathlib import Path
import shutil

import pandas as pd

from quant_research.adapters.storage import Snapshot, RunStore, read_json, file_hash
from quant_research.adapters.locked_valuation_admission import primary_prices, validate_extension
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.session import reference
from quant_research.markets.weight_account import ShareExchange, prepare_share_exchange_prices
from quant_research.runner import frame_identity
from quant_research_signal_runtime.market import board_execution_marks


def read(ref):
    return read_json(verify_ref(ref, Path.cwd()))


def assemble(config, output):
    assert not output.exists(), 'do not replace an earlier frozen source attempt'
    store = RunStore(output)
    store.freeze('config.json', config)
    store.freeze('implementation.json', {'code_ref': reference(Path(__file__))})
    review = read(config['review_ref'])
    assert review['scope'] == 'descriptive_research_only'
    original = Snapshot(config['snapshot_root'])
    tail = read(config['tail_result_ref'])
    assert tail['old_prefix_exact'] and not tail['unresolved_gaps'] and tail['cutoff'] == review['cutoff']
    root = output/'snapshot'; root.mkdir()
    manifest = deepcopy(original.manifest)
    for name, entry in manifest['entries'].items():
        source = (verify_ref(tail['refs'][name], Path.cwd()) if name in tail['refs']
                  else original.root/entry['file'])
        target = root/entry['file']; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        entry.update(sha256=file_hash(target), bytes=target.stat().st_size)
        if name in tail['refs']:
            entry['rows'] = tail['refs'][name]['rows']
    manifest.update(parent_snapshot=original.identity, source_admission_ref=config['review_ref'],
                    source_extension_ref=config['tail_result_ref'])
    manifest['limitations'] += review['limitations']
    RunStore(root).freeze('manifest.json', manifest)
    snapshot = Snapshot(root)
    previous = read(config['market_ref'])
    board = read(previous['board_source_ref'])
    history = pd.read_parquet(verify_ref(previous['board_history_ref'], Path.cwd()))
    history.trade_date = pd.to_datetime(history.trade_date)
    additions = []
    for code, ref in config['board_tail_refs'].items():
        for date, opening, close in primary_prices(ref, code, review['cutoff']):
            if pd.Timestamp(date) > pd.Timestamp(previous['preparation_window']['end']):
                additions.append(dict(successor_code=code, trade_date=pd.Timestamp(date),
                    open_cny_raw_share=opening, close_cny_raw_share=close,
                    source_sha256=ref['sha256'], historical_source='retained_raw_vendor_capture',
                    execution_admission=False))
    extended_history = pd.concat([history, pd.DataFrame(additions)], ignore_index=True)
    assert not extended_history.duplicated(['successor_code', 'trade_date']).any()
    pd.testing.assert_frame_equal(extended_history.iloc[:len(history)][history.columns], history)
    history_path = output/'board-history.parquet'; extended_history.to_parquet(history_path, index=False)
    exchange = read(previous['share_exchange_source_ref'])
    exchange['events'] += config['new_exchanges']
    exchange['evidence_refs'] += [config['review_ref']]
    exchange['new_finite_scope_ref'] = config['review_ref']
    store.freeze('share-exchanges.json', exchange)
    exchange_ref = reference(output/'share-exchanges.json')
    events = [ShareExchange(**row, source_sha256=exchange_ref['sha256']) for row in exchange['events']]
    prices = snapshot.table('prices')
    window = review['cohorts']['continuous']
    prices = prices.loc[pd.to_datetime(prices.trade_date).between(window['start'], window['end'])].copy()
    prices, _ = board_execution_marks(prices, board['events'], extended_history, end=window['end'])
    prices = prepare_share_exchange_prices(prices, events)
    original_source = read(previous['cohorts']['continuous']['locked_source_ref'])
    parent_ref = original_source['parent_policy_ref']; parent = read(parent_ref)
    raw = pd.DataFrame([{'trade_date': pd.Timestamp(day), 'ts_code': code, 'open': op, 'close': cl}
        for code, ref in config['locked_primary_refs'].items()
        for day, op, cl in primary_prices(ref, code, review['cutoff'])])
    raw = raw.sort_values(['trade_date', 'ts_code']).reset_index(drop=True)
    raw_path = output/'locked-raw.parquet'; raw.to_parquet(raw_path, index=False)
    market = {**previous, 'preparation_window': window, 'share_exchange_source_ref': exchange_ref,
              'board_history_ref': reference(history_path), 'cohorts': {
                  name: {'window': span, 'locked_source_refs': {}} for name, span in review['cohorts'].items()}}
    policies = {}
    for item in review['definitions']:
        policy = deepcopy(parent)
        policy.update(previous_policy_ref=parent_ref, source_review_ref=config['review_ref'], cutoff=review['cutoff'])
        policy['scope'].update(definition=item, cohorts=list(review['cohorts']))
        for anchor in policy['anchors']:
            anchor['price_ref'] = config['locked_primary_refs'][anchor['successor']]
        name = item+'-valuation-policy.json'; store.freeze(name, policy)
        policies[item] = reference(output/name)
        for cohort, span in review['cohorts'].items():
            source = deepcopy(original_source)
            source.update(scope=policy['scope'], parent_policy_ref=policies[item], raw_quotes_ref=reference(raw_path),
                execution_panel_identity=frame_identity(prices.loc[
                    pd.to_datetime(prices.trade_date).between(span['start'], span['end'])]),
                evidence_refs=[*original_source['evidence_refs'], config['review_ref'], policies[item]])
            validate_extension(source, policy, policies[item], legacy_policy_hashes={parent_ref['sha256']})
            name = item+'-'+cohort+'-locked-source.json'; store.freeze(name, source)
            market['cohorts'][cohort]['locked_source_refs'][item] = reference(output/name)
    store.freeze('market.json', market)
    result = {'snapshot_root': str(root), 'snapshot_identity': snapshot.identity,
              'market_ref': reference(output/'market.json'), 'valuation_policy_refs': policies,
              'source_review_ref': config['review_ref'], 'source_checks_pending': True,
              'exchange_events': len(events), 'locked_raw_rows': len(raw), 'cohorts': review['cohorts']}
    store.freeze('result.json', result)
    print({k: result[k] for k in ('snapshot_identity', 'exchange_events', 'locked_raw_rows')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assemble(read_json(args.config), args.output)
