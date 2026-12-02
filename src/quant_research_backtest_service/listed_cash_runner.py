"""Engineering adapter for admitted, archived listed-market target and data snapshots."""

from dataclasses import fields
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256

from quant_research.adapters.storage import write_json
from quant_research.core.experiment import canonical_hash

from .protocol import ACCOUNT_KEY, account_matrix, digest, exact_fields, parse_json, require, token
from .markets.listed_cash import (CashDividend, CashReplay, CashTarget, Instrument, OpenQuote, Slippage, StockSplit,
                                  replay_cash, verify_cash)
from .markets.listed_cash_rules import BrokerTerms, CashProfile, VenueFee
from .qualification import listed_cash_qualification


TABLES = ('daily', 'orders', 'fills', 'fees', 'positions', 'actions', 'tax_lots', 'journal', 'targets')
IDENTITY = ('profile_id', 'broker_id', 'currency', 'account_id')


def _read_object(ref, archive):
    exact_fields(ref, ('sha256', 'bytes'), 'invalid_listed_cash_input_ref')
    require(digest(ref['sha256']) and type(ref['bytes']) is int and ref['bytes'] > 0, 'invalid_listed_cash_input_ref')
    raw = archive.resolve(ref['sha256']).read_bytes()
    require(len(raw) == ref['bytes'] and sha256(raw).hexdigest() == ref['sha256'], 'listed_cash_input_ref_changed')
    return parse_json(raw)


def _decimal(value):
    require(isinstance(value, str), 'listed_cash_decimal_string_required')
    result = Decimal(value)
    require(result.is_finite(), 'listed_cash_decimal_not_finite')
    return result


def _make(cls, item, *, dates=(), decimals=(), timestamps=()):
    require(isinstance(item, dict) and set(item) <= {f.name for f in fields(cls)}, 'invalid_listed_cash_row')
    values = dict(item)
    for key in dates:
        if values.get(key) is not None:
            values[key] = date.fromisoformat(values[key])
    for key in decimals:
        if values.get(key) is not None:
            values[key] = _decimal(values[key])
    for key in timestamps:
        if values.get(key) is not None:
            value = values[key]
            values[key] = datetime.fromisoformat(value.removesuffix('Z') + '+00:00' if value.endswith('Z') else value)
    return cls(**values)


def _market_inputs(data):
    quotes = {}
    for item in data['quotes']:
        row = dict(item)
        key = (date.fromisoformat(row.pop('day')), row.pop('instrument_id'))
        require(key not in quotes, 'duplicate_listed_cash_quote')
        quotes[key] = _make(OpenQuote, row, decimals=('open_price', 'close_price', 'lower_limit', 'upper_limit', 'tick'))
    return {'sessions': [date.fromisoformat(x) for x in data['sessions']],
            'instruments': [_make(Instrument, x, dates=('listed_from', 'last_trade_day')) for x in data['instruments']],
            'quotes': quotes, 'splits': [_make(StockSplit, x, dates=('ex_day',), timestamps=('available_at',))
                                        for x in data['splits']]}


def generate_native_signal(packet):
    from .markets.listed_cash_signal import generate_targets
    targets, evidence = generate_targets(packet['definition'], packet['history'], **_market_inputs(packet['market']))
    return {'targets': [{'target_id': item.target_id, 'instrument_id': item.instrument_id,
                         'day': item.day.isoformat(), 'formed_on': item.formed_on.isoformat(), 'weight': str(item.weight)}
                        for item in targets], 'signal_evidence': _encoded(evidence)}


def _load_account(ref, archive, *, expected_definition, native, log):
    data = _read_object(ref, archive)
    exact_fields(data, ('schema', 'signal_ref', 'profile', 'initial_cash', 'sessions', 'settlement_sessions', 'instruments',
                        'quotes', 'slippage', 'dividends', 'splits', 'max_stale_sessions', 'account_id'),
                 'invalid_listed_cash_input')
    require(data['schema'] == 'qr-listed-cash-input-v1' and token(data['account_id']), 'invalid_listed_cash_input')

    signal = _read_object(data['signal_ref'], archive)
    if native:
        from .child import call
        exact_fields(signal, ('schema', 'definition_ref', 'history_ref'), 'invalid_native_signal_source')
        require(signal['schema'] == 'qr-listed-cash-native-source-v1', 'invalid_native_signal_source')
        require(all(isinstance(event, dict) and isinstance(event.get('available_at'), str)
                    and bool(event['available_at'].strip()) for event in data['dividends']),
                'native_dividend_publication_missing')
        definition = _read_object(signal['definition_ref'], archive)
        require(canonical_hash(definition) == expected_definition, 'approved_target_definition_differs')
        history = _read_object(signal['history_ref'], archive)
        computed = call('native-signal', {'definition': definition, 'history': history,
                        'market': {key: data[key] for key in ('sessions', 'instruments', 'quotes', 'splits')}}, log)
        signal = {**signal, **computed, 'definition_sha256': expected_definition, 'history': history}
    else:
        exact_fields(signal, ('schema', 'definition_sha256', 'source_ref', 'targets'), 'invalid_listed_cash_signal')
        require(signal['schema'] == 'qr-listed-cash-targets-v1' and signal['definition_sha256'] == expected_definition
                and isinstance(signal['source_ref'], str) and bool(signal['source_ref']), 'invalid_listed_cash_signal')

    profile = dict(data['profile'])
    broker = dict(profile['broker'])
    broker['venue_fees'] = tuple(_make(VenueFee, x, decimals=('per_share', 'notional_rate')) for x in broker['venue_fees'])
    if 'commission_share_tiers' in broker:
        broker['commission_share_tiers'] = tuple((limit, _decimal(rate)) for limit, rate in broker['commission_share_tiers'])
    profile.update(broker=_make(BrokerTerms, broker, dates=('valid_from', 'valid_through'),
                                decimals=('commission_rate', 'commission_per_share', 'commission_minimum',
                                          'commission_maximum_rate')))
    profile = _make(CashProfile, profile, dates=('treaty_valid_from', 'treaty_valid_through'))
    args = dict(initial_cash=_decimal(data['initial_cash']),
                settlement_sessions=[date.fromisoformat(x) for x in data['settlement_sessions']],
                targets=[_make(CashTarget, x, dates=('day', 'formed_on'), decimals=('weight',)) for x in signal['targets']],
                slippage=_make(Slippage, data['slippage'], decimals=('half_spread_bps', 'impact_bps', 'participation')),
                dividends=[_make(CashDividend, x, dates=('record_day', 'ex_day', 'pay_day'), decimals=('per_share',),
                                 timestamps=('available_at',))
                           for x in data['dividends']],
                max_stale_sessions=data['max_stale_sessions'], account_id=data['account_id'], **_market_inputs(data))
    return data, signal, profile, args


def _accounts(execution):
    exact_fields(execution, ('schema', 'accounts'), 'invalid_listed_cash_group')
    require(execution['schema'] == 'qr-listed-cash-group-v1', 'invalid_listed_cash_group')
    accounts = execution['accounts']
    account_matrix(accounts, bare=False)
    for item in accounts:
        exact_fields(item, (*ACCOUNT_KEY, 'input_ref', 'signal_definition_sha256'), 'invalid_listed_cash_group_account')
        require(digest(item['signal_definition_sha256']), 'invalid_listed_cash_signal_binding')
    return accounts


def _encoded(value):
    if isinstance(value, Decimal):
        return {'$decimal': str(value)}
    if isinstance(value, date):
        return {'$date': value.isoformat()}
    if isinstance(value, dict):
        return {k: _encoded(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_encoded(v) for v in value]
    return value


def _decoded(value):
    if isinstance(value, dict):
        if set(value) == {'$decimal'}:
            return _decimal(value['$decimal'])
        if set(value) == {'$date'}:
            return date.fromisoformat(value['$date'])
        return {k: _decoded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_decoded(v) for v in value]
    return value


def _account_run(item, archive, build, *, native, log):
    data, signal, profile, args = _load_account(item['input_ref'], archive, expected_definition=item['signal_definition_sha256'],
                                               native=native, log=log)
    computation_id = canonical_hash({'schema': 'qr-listed-cash-computation-v1', 'inputs': item['input_ref'], 'build': build})
    return data, signal, profile, args, computation_id


def replay_cash_group(execution, output, archive, build, *, native=False):
    account_runs = []
    for index, item in enumerate(_accounts(execution)):
        path = output / f'account-{index:04d}'
        path.mkdir()
        data, signal, profile, args, computation_id = _account_run(item, archive, build, native=native, log=path / 'signal-replay.log')
        result = replay_cash(profile, **args)
        write_json(path / 'market_inputs.json', data)
        write_json(path / 'approved_targets.json', signal)
        write_json(path / 'account.json', {key: getattr(result, key) for key in IDENTITY})
        for table in TABLES:
            write_json(path / f'{table}.json', _encoded(getattr(result, table)), compact=True)
        account_runs.append(computation_id)
    return {'computations': account_runs}


def verify_cash_group(execution, output, receipt, archive, build, *, native=False):
    accounts, summaries, sources = [], [], []
    for index, item in enumerate(_accounts(execution)):
        path = output / f'account-{index:04d}'
        data, signal, profile, args, computation_id = _account_run(item, archive, build, native=native, log=path / 'signal-verify.log')
        require(parse_json((path / 'market_inputs.json').read_bytes()) == data
                and parse_json((path / 'approved_targets.json').read_bytes()) == signal, 'saved_listed_cash_input_differs')
        identity = parse_json((path / 'account.json').read_bytes())
        exact_fields(identity, IDENTITY, 'invalid_saved_listed_cash_identity')
        result = CashReplay(**identity, **{table: tuple(_decoded(parse_json((path / f'{table}.json').read_bytes())))
                                         for table in TABLES})
        review = verify_cash(result, profile, **args)
        require(review.get('passed') is True, 'listed_cash_verification_failed')
        write_json(path / 'independent_audit.json', _encoded(review))
        refs = [f'{path.name}/{name}' for name in ('market_inputs.json', 'approved_targets.json', 'account.json',
                                                   'independent_audit.json', *(f'{table}.json' for table in TABLES))]
        role = {key: item[key] for key in ACCOUNT_KEY}
        accounts.append({**role, 'computation_id': computation_id, 'evidence': refs})
        summaries.append({**role, 'currency': result.currency, 'initial_cash': str(args['initial_cash']),
                          'ending_nav': str(result.daily[-1]['nav']), 'sessions': len(result.daily), 'fills': len(result.fills)})
        from .stress_reference import observe_listed
        observe_listed(role, result, args['initial_cash'], lambda fault: replay_cash(profile, **args, execution_fault=fault))
        source = {**role, 'profile_id': profile.profile_id, 'tax_status': profile.tax_status,
                  'market_input_sha256': item['input_ref']['sha256'], 'signal_input_sha256': data['signal_ref']['sha256']}
        if native:
            source.update(signal_definition_input_sha256=signal['definition_ref']['sha256'],
                          signal_history_sha256=signal['history_ref']['sha256'])
        sources.append(source)
    require(receipt == {'computations': [account['computation_id'] for account in accounts]}, 'listed_cash_replay_differs')
    return {'accounts': accounts, 'audit_version': 'listed_cash_independent_v1',
            'evaluation': {'scope': 'listed_cash_native' if native else 'engineering_listed_cash', 'accounts': summaries,
                           'qualification': listed_cash_qualification(sources, native=native)}}
