"""Admitted FSTA execution and valuation inputs, independent of legacy scripts.

This module changes neither the account engine nor source permission. The
original source admission functions still verify units, witnesses and scope.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes.fsta import FSTAResearch


def board_execution_marks(prices, events, history, *, end):
    """Preserve the original causal board marks; every such quote is nontrading.

    Before release use the known old raw anchor. After release an observed open
    and close may differ; a missing observation carries the prior known close.
    That carry is a descriptive mark, never evidence of a halt or liquidity.
    """
    out = prices.copy(deep=True)
    out.trade_date = pd.to_datetime(out.trade_date)
    dates = pd.DatetimeIndex(sorted(out.trade_date.unique()))
    adds, notes = [], []
    require(not out.duplicated(['trade_date', 'ts_code']).any(), 'duplicate execution quote')
    # (session, symbol) keys are unique: locate rows once instead of two full-frame masks per
    # session (EP-3). Writes keep the same values and are applied per event, in order.
    row_of = dict(zip(zip(out.trade_date, out.ts_code), range(len(out))))
    for event in events:
        if event['kind'] != 'board':
            continue
        bars = history.loc[history.successor_code.eq(event['new_symbol'])].copy()
        bars.trade_date = pd.to_datetime(bars.trade_date)
        bars = bars.loc[bars.trade_date.le(end)].sort_values('trade_date')
        require(len(bars) > 0 and not bars.trade_date.duplicated().any(), 'missing or duplicate board history')
        require(bars.trade_date.iloc[0] == pd.Timestamp(event['release_date']), 'board release witness differs')
        prints = dict(zip(bars.trade_date, zip(bars.open_cny_raw_share.tolist(), bars.close_cny_raw_share.tolist())))
        last = float(event['last_known_old_raw_close'])
        source = pd.Timestamp(event['last_known_old_raw_date'])
        ratio = float(event['old_factor'])*float(event['ratio'])/float(event['new_factor'])
        rows, opens, closes = [], [], []
        for day in dates[dates >= pd.Timestamp(event['effective_date'])]:
            old = row_of.get((day, event['old_symbol']))
            require(old is not None, 'old board quote must be unique', symbol=event['old_symbol'], day=str(day))
            exists = (day, event['new_symbol']) in row_of
            require(not exists, 'incumbent successor requires separate exact identity')
            if day < pd.Timestamp(event['release_date']):
                op = cl = last
                grade = 'explicit_old_locked_anchor'
            else:
                if day in prints:
                    op, cl = (float(value) for value in prints[day])
                    require(op > 0 and cl > 0 and pd.notna(op) and pd.notna(cl), 'invalid board print')
                    last, source, grade = cl, day, 'same_day_actual_vendor_print'
                else:
                    op = cl = last
                    grade = 'causal_last_known_print_not_halt_evidence'
                adds.append({'trade_date': day, 'ts_code': event['new_symbol'], 'open': op, 'close': cl,
                    'is_suspended': True, 'is_delisted': False, 'up_limit': float('inf'),
                    'down_limit': -float('inf'), 'adv20': float('nan')})
            rows.append(old)
            opens.append(op*ratio)
            closes.append(cl*ratio)
            notes.append({'trade_date': day, 'old_symbol': event['old_symbol'], 'new_symbol': event['new_symbol'],
                'source_date': source, 'grade': grade, 'execution_allowed': False,
                'amount_capacity_confirmation_tax_cash': 'unknown'})
        if rows:
            selected = np.zeros(len(out), dtype=bool)
            selected[rows] = True
            out.iloc[rows, out.columns.get_loc('open')] = opens
            out.iloc[rows, out.columns.get_loc('close')] = closes
            out.loc[selected, 'is_suspended'] = True
            out.loc[selected, 'is_delisted'] = False
    if adds:
        out = pd.concat([out, pd.DataFrame(adds)], ignore_index=True)
    return out, pd.DataFrame(notes)


def install_market(account, reference, *, definition_id, cohort, approved_policy_ref=None):
    """Install one frozen market view and execute the original source checks.

    Full market preparation precedes cohort slicing, exactly as in the admitted
    annual path. Account holdings/cash never enter this input operation.
    """
    workspace = Path.cwd()
    body = read_json(verify_ref(reference, workspace))
    require(body.get('schema') == 'signal_fsta_market_v1', 'unknown FSTA market view')
    selected = body['cohorts'].get(cohort)
    require(selected is not None and selected['window'] == account.account_window,
            'market view leaves frozen cohort')
    locked_source = (selected['locked_source_refs'].get(definition_id)
                     if 'locked_source_refs' in selected else selected['locked_source_ref'])
    require(locked_source is not None, 'definition absent from frozen market source')
    verify_ref(locked_source, workspace)
    preparation = body['preparation_window']
    require(preparation['start'] <= selected['window']['start'] <= selected['window']['end'] <= preparation['end'],
            'cohort leaves market preparation window')
    # The original continuous input window also fixes row identity. Prepare
    # that complete panel first, then slice annual inputs without rebasing it.
    dates = pd.to_datetime(account.prices.trade_date)
    account.prices = account.prices.loc[dates.between(preparation['start'], preparation['end'])].copy()
    original = read_json(verify_ref(body['board_source_ref'], workspace))
    for event in original['events']:
        for ref in event.get('official_and_vendor_refs', []):
            verify_ref(ref, workspace)
    for ref in original['evidence_refs']:
        verify_ref(ref, workspace)
    history = pd.read_parquet(verify_ref(body['board_history_ref'], workspace))
    account.prices, _ = board_execution_marks(account.prices, original['events'], history,
                                              end=account.prices.trade_date.max())
    FSTAResearch.admit_share_exchange_source(account, body['share_exchange_source_ref'])
    dates = pd.to_datetime(account.prices.trade_date)
    account.prices = account.prices.loc[dates.between(
        account.account_window['start'], account.account_window['end'])].copy()
    # Passing a new definition to a legacy finite source must continue to fail.
    FSTAResearch.admit_locked_valuation_source(account, locked_source,
        definition_id=definition_id, cohort=cohort, approved_policy_ref=approved_policy_ref)
    require(not {event.old_symbol for event in account.share_exchanges} &
            {event.old_symbol for event in account.valuation_rights}, 'overlapping exchange and locked rights')
    account.sources['signal_market_view'] = reference['sha256']


def _read_source(ref):
    return read_json(verify_ref(ref, Path.cwd()))


def assemble_market(config, output):
    """Freeze an explicitly reviewed finite source using the existing admission checks."""
    from copy import deepcopy
    import shutil
    from quant_research.adapters.storage import Snapshot, RunStore, file_hash
    from quant_research.adapters.locked_valuation_admission import primary_prices, validate_extension
    from quant_research.continuity.session import reference
    from quant_research_signal_runtime.provider import reference as provider_reference
    from quant_research.markets.weight_account import ShareExchange, prepare_share_exchange_prices
    from quant_research.runner import frame_identity

    output = Path(output)
    require(not output.exists(), 'do not replace an earlier frozen source attempt')
    store = RunStore(output)
    store.freeze('config.json', config)
    store.freeze('implementation.json', {'code_ref': reference(Path(__file__))})
    review = _read_source(config['review_ref'])
    require(review['scope'] == 'descriptive_research_only', 'finite source needs an explicit descriptive review')
    original = Snapshot(config['snapshot_root'])
    tail = _read_source(config['tail_result_ref'])
    require(tail['old_prefix_exact'] and not tail['unresolved_gaps'] and tail['cutoff'] == review['cutoff'],
            'source tail lacks exact prefix, complete inputs or the reviewed cutoff')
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
    previous = _read_source(config['market_ref'])
    retained = _read_source(config['retained_market_ref']) if config.get('retained_market_ref') else None
    board = _read_source(previous['board_source_ref'])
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
    require(not extended_history.duplicated(['successor_code', 'trade_date']).any(), 'duplicate board history')
    pd.testing.assert_frame_equal(extended_history.iloc[:len(history)][history.columns], history)
    history_path = output/'board-history.parquet'; extended_history.to_parquet(history_path, index=False)
    exchange = _read_source(previous['share_exchange_source_ref'])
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
    original_source = _read_source(previous['cohorts']['continuous']['locked_source_ref'])
    parent_ref = original_source['parent_policy_ref']; parent = _read_source(parent_ref)
    raw = pd.DataFrame([{'trade_date': pd.Timestamp(day), 'ts_code': code, 'open': op, 'close': cl}
        for code, ref in config['locked_primary_refs'].items()
        for day, op, cl in primary_prices(ref, code, review['cutoff'])])
    raw = raw.sort_values(['trade_date', 'ts_code']).reset_index(drop=True)
    raw_path = output/'locked-raw.parquet'; raw.to_parquet(raw_path, index=False)
    market = {**previous, 'preparation_window': window, 'share_exchange_source_ref': exchange_ref,
              'board_history_ref': reference(history_path), 'cohorts': {
                  name: {'window': span, 'locked_source_refs': {}} for name, span in review['cohorts'].items()}}
    policies = {}
    reused_definitions = []
    for item in review['definitions']:
        if retained and all(item in retained['cohorts'].get(cohort, {}).get('locked_source_refs', {})
                            for cohort in review['cohorts']):
            for cohort, span in review['cohorts'].items():
                prior_ref = retained['cohorts'][cohort]['locked_source_refs'][item]
                prior_source = _read_source(prior_ref)
                prior_policy_ref = prior_source['parent_policy_ref']
                prior_policy = _read_source(prior_policy_ref)
                require(retained['cohorts'][cohort]['window'] == span and
                        prior_policy['cutoff'] == review['cutoff'] and prior_source['scope']['definition'] == item,
                        'retained source leaves the requested definition, cutoff or cohort')
                require(prior_source['raw_quotes_ref']['sha256'] == reference(raw_path)['sha256'] and
                        prior_source['execution_panel_identity'] == frame_identity(prices.loc[
                            pd.to_datetime(prices.trade_date).between(span['start'], span['end'])]),
                        'retained source market inputs differ')
                validate_extension(prior_source, prior_policy, prior_policy_ref,
                                   legacy_policy_hashes={parent_ref['sha256']})
                require(item not in policies or policies[item] == prior_policy_ref,
                        'retained cohorts have different valuation policies')
                policies[item] = prior_policy_ref
                market['cohorts'][cohort]['locked_source_refs'][item] = prior_ref
            reused_definitions.append(item)
            continue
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
              'market_ref': provider_reference(output/'market.json'), 'valuation_policy_refs': policies,
              'source_review_ref': config['review_ref'], 'source_checks_pending': True,
              'exchange_events': len(events), 'locked_raw_rows': len(raw), 'cohorts': review['cohorts'],
              'reused_definition_sources': reused_definitions}
    store.freeze('result.json', result)
    return result
