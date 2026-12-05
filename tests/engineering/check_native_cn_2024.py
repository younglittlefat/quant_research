"""Read back a signed native two-bank ledger and independently check its money and quantities."""

import argparse
from calendar import monthrange
from collections import Counter, defaultdict, deque
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import perf_counter

from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import verify_attestation


D = Decimal
ZERO, CENT = D(0), D('0.01')
ROOT = Path('//FNOS/backtesting_archive/quant_research/tests/independent-service-20261128/native-cn-real-2024-two-banks-v1')
PREFLIGHT_SHA = '524a606322dab4d0662af76a026925c84d5a51ddf23daaba344d797577cc6ea4'
SOURCE_SHA = '93ac3fa1914e94f9089d587ebddcb9cf4a790a83fef3c1e0aacd2d284ada75cb'
DIVIDENDS = {'600036.SH': ('2024-07-10', '2024-07-11', '1.972', '2024-07-05T00:00:00+08:00'),
             '601398.SH': ('2024-07-15', '2024-07-16', '0.3064', '2024-07-10T00:00:00+08:00')}
REGULATORY_RATES = {'exchange_handling': D('0.0000341'), 'securities_management': D('0.00002'),
                    'transfer': D('0.00001'), 'stamp': D('0.0005')}
JOURNAL_PHASE = {
    'initial_capital': 'before_open', 'trade_settlement': 'before_open', 'deferred_tax_collection': 'before_open',
    'dividend_entitlement': 'before_open', 'withholding_liability': 'before_open', 'fill': 'open', 'trade_fee': 'open',
    'tax_lot_acquisition': 'close', 'tax_lot_disposition': 'close', 'deferred_tax_accrual': 'close',
    'dividend_payment': 'close', 'dividend_withholding': 'close',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def yuan(number):
    return number.quantize(CENT, rounding=ROUND_HALF_UP)


def statutory_rate(acquired, removed):
    start, end = date.fromisoformat(acquired), date.fromisoformat(removed)
    month = start.month % 12 + 1
    next_year = start.year + (month == 1)
    one_month = date(next_year, month, min(start.day, monthrange(next_year, month)[1]))
    anniversary = start.replace(year=start.year + 1, day=min(start.day, monthrange(start.year + 1, start.month)[1]))
    return D('.20') if end <= one_month else D('.10') if end <= anniversary else ZERO


def group(rows, field):
    by_key = defaultdict(list)
    for row in rows:
        by_key[row[field]].append(row)
    return by_key


def index(rows, *fields):
    keyed = {tuple(row[field] for field in fields): row for row in rows}
    require(len(keyed) == len(rows), f'Duplicate signed entries for {fields}')
    return keyed


def decode(value):
    if isinstance(value, list):
        return [decode(item) for item in value]
    if isinstance(value, dict):
        if set(value) == {'$decimal'}:
            return D(value['$decimal'])
        if set(value) == {'$date'}:
            return value['$date']
        return {k: decode(item) for k, item in value.items()}
    return value


def verified(ref):
    data = Path(ref['path']).read_bytes()
    require(len(data) == ref.get('bytes', len(data)) and sha256(data).hexdigest() == ref['sha256'],
            f'Input bytes differ at {ref["path"]}')
    return json.loads(data)


def sources():
    preflight = verified({'path': ROOT / 'preflight.json', 'sha256': PREFLIGHT_SHA})
    retained = verified({'path': ROOT / 'evidence/mysql-source-snapshot.json', 'sha256': SOURCE_SHA})
    documents = verified(preflight['source_downloads'])
    actual_drafts = {name: verified(ref) for name, ref in preflight['drafts'].items()}
    market = actual_drafts['market-input']
    require(not market['splits'] and not retained['rows']['suspend_d'] and preflight['execution_days'] == len(market['sessions']) == 64,
            'Audit supports only the frozen no-halt two-bank calendar')
    quote_archive = preflight['original_quotes']
    raw_quotes = Path(quote_archive['path']).read_bytes()
    require(len(raw_quotes) == quote_archive['bytes'] and sha256(raw_quotes).hexdigest() == quote_archive['sha256'],
            'Original independently verified price archive no longer matches its source identity')
    calendar = verified(preflight['calendar'])
    admitted = sorted(date.fromisoformat(f'{day[:4]}-{day[4:6]}-{day[6:]}').isoformat()
                      for row in calendar['rows'] if row['is_open'] == 1 and row['exchange'] == 'SSE'
                      for day in [row['cal_date']])
    require(market['settlement_sessions'] == [day for day in admitted if '2024-05-20' <= day <= '2024-09-03']
            and market['sessions'] == [day for day in admitted if '2024-06-03' <= day <= '2024-08-30'],
            'Independent official exchange calendar differs')
    raw = {(day, code): (D(op), D(close), int(volume)) for day, code, op, close, volume, _ in retained['rows']['instrument_daily']}
    bounds = {(day, code): (D(lo), D(hi)) for day, code, hi, lo in retained['rows']['stk_limit']}
    for quote in market['quotes']:
        k = quote['day'].replace('-', ''), quote['instrument_id']
        prior = admitted[admitted.index(quote['day']) - 1].replace('-', ''), quote['instrument_id']
        require((D(quote['open_price']), D(quote['close_price']), D(quote['lower_limit']), D(quote['upper_limit']), quote['lagged_shares'])
                == (*raw[k][:2], *bounds[k], 100 * raw[prior][2]) and not quote.get('halted'),
                f'Frozen quote differs from independent price, limits or strictly lagged shares {k}')
    require(len(market['dividends']) == 2 and {r['instrument_id'] for r in market['dividends']} == set(DIVIDENDS),
            'Unexpected corporate action inventory')
    for event in market['dividends']:
        code = event['instrument_id']
        record, ex, amount, available = DIVIDENDS[code]
        name = {'600036.SH': '600036-dividend-20240704.pdf', '601398.SH': '601398-dividend-20240709.pdf'}[code]
        notice = documents[name]
        payload = Path(notice['path']).read_bytes()
        require(payload.startswith(b'%PDF-') and len(payload) == notice['bytes'] and sha256(payload).hexdigest() == notice['sha256']
                and (event['record_day'], event['ex_day'], event['pay_day'], event['per_share'], event['available_at'], event['source_ref'])
                == (record, ex, ex, amount, available, 'sha256:' + notice['sha256']), f'Issuer announcement changed for {code}')
    return actual_drafts, preflight


def fee_rows(notional, sell):
    commission = yuan(max(D(5), notional * D('0.0003')))
    result = {'commission': (commission, commission, D('0.0003'), 'charged')}
    for key, rate in REGULATORY_RATES.items():
        if key == 'stamp' and not sell:
            continue
        included = key in ('exchange_handling', 'securities_management')
        assessed = notional * rate
        result[key] = (ZERO if included else yuan(assessed), assessed, rate, 'included_in_commission' if included else 'charged')
    return result


def reconcile(drafts, books):
    """Compute the economics from external inputs and use the displayed ledgers only as comparison oracles."""
    market, definition = drafts['market-input'], drafts['definition']
    require(definition == {'schema': 'qr-listed-cash-definition-v1', 'mechanism': 'trailing_rank_v1',
                           'lookback_sessions': 5, 'pick_count': 2, 'rebalance_every': 5, 'gross_weight': '0.70'},
            'Result lies outside the frozen two-stock signal')
    broker = market['profile']['broker']
    require(D(broker['commission_rate']) == D('.0003') and D(broker['commission_minimum']) == D(5)
            and broker['includes_cn_handling'] is True
            and D(broker['commission_per_share']) == ZERO and broker['commission_maximum_rate'] is None and not broker['venue_fees']
            and D(market['slippage']['half_spread_bps']) == 2 and D(market['slippage']['impact_bps']) == 0
            and D(market['slippage']['participation']) == D('.01'), 'Different broker/slippage assumptions')
    days, settlement = market['sessions'], market['settlement_sessions']
    codes = sorted(DIVIDENDS)
    quotes = index(market['quotes'], 'day', 'instrument_id')
    close_on = {day: settlement[settlement.index(day) - 1] for day in days}
    due_on = {day: settlement[settlement.index(day) + 1] for day in days}
    entitlements = {event['ex_day']: event for event in market['dividends']}
    approved = [{**row, 'weight': D(row['weight'])} for row in books['approved_targets']['targets']]
    expected_weights = [dict(target_id=f'{day}:{code}', instrument_id=code, day=day, formed_on=close_on[day], weight=D('.35'))
                        for day in days[::definition['rebalance_every']] for code in codes]
    require(set(codes) == {i['instrument_id'] for i in market['instruments']} and approved == expected_weights,
            'The disclosed trailing rank has a different eligible two-stock target stream')
    targets = group(expected_weights, 'day')
    paid_lots, position = {code: deque() for code in codes}, Counter()
    pending, pending_tax = [], []
    cash = previous_nav = D(market['initial_cash'])
    orders, fills, fees = index(books['orders'], 'order_id'), index(books['fills'], 'order_id'), group(books['fees'], 'order_id')
    expected_orders, expected_fills = set(), set()
    expected_positions, expected_lots, target_sizes = [], [], []
    derived_actions, journal, daily = [], Counter(), []
    charges = defaultdict(Decimal)
    total_tax, accrued_tax, dividends_paid = ZERO, ZERO, ZERO
    taxable_events = []

    def post(day, kind, *, code=None, order=None, action=None, lot=None, quantity=None, amount=ZERO, effective=None, fee=None):
        journal[day, kind, code, order, action, lot, quantity, amount, JOURNAL_PHASE[kind], effective or day, fee] += 1

    def remaining():
        credit = sum((amount for _, _, _, amount in pending if amount > 0), ZERO)
        debit = -sum((amount for _, _, _, amount in pending if amount < 0), ZERO)
        tax = sum((amount for _, _, _, amount in pending_tax), ZERO)
        return credit, debit, tax

    post(days[0], 'initial_capital', amount=cash)
    for day in days:
        for settle, code, oid, amount in pending:
            require(settle == day, f'{day}: nonconsecutive unhandled settlement')
            cash += amount
            post(day, 'trade_settlement', code=code, order=oid, amount=amount)
        pending.clear()
        still_due = []
        for sale_day, code, action, tax in pending_tax:
            if cash >= tax:
                cash -= tax
                total_tax += tax
                post(day, 'deferred_tax_collection', code=code, action=action, amount=-tax, effective=sale_day)
            else:
                still_due.append((sale_day, code, action, tax))
        pending_tax = still_due
        actions_due = []
        if event := entitlements.get(day):
            code, action = event['instrument_id'], event['action_id']
            units, per_share = position[code], D(event['per_share'])
            gross = yuan(units * per_share)
            if units:
                for lot in paid_lots[code]:
                    lot['per_share'][action] = per_share
                box = dict(day=day, action_id=action, instrument_id=code, quantity=units, gross=gross,
                           withholding=ZERO, net=gross, rate=ZERO, record_day=event['record_day'], effective_day=day,
                           source_ref=event['source_ref'], information_at=event['available_at'])
                derived_actions.append({**box, 'type': 'entitlement'})
                actions_due.append(box)
                post(day, 'dividend_entitlement', code=code, action=action, quantity=units, amount=gross)
                post(day, 'withholding_liability', code=code, action=action)
        held_at_open = dict(position)
        directions = []
        for target in targets[day]:
            code = target['instrument_id']
            formation_quote = quotes[target['formed_on'], code]
            prior = D(formation_quote['close_price'])
            desired = int(Fraction(previous_nav * target['weight']) / Fraction(prior))
            distance = desired - position[code]
            signed = (1 if distance > 0 else -1) * (abs(distance) // 100 * 100)
            target_sizes.append({**target, 'formation_close': prior, 'formation_nav': previous_nav,
                                 'formation_quote_source': formation_quote['source_ref'],
                                 'target_shares_before_lot_rounding': desired, 'shares_before_order': position[code],
                                 'signed_order_quantity': signed})
            if signed:
                directions.append((signed, target))
        for signed, target in sorted(directions, key=lambda item: (item[0] >= 0, item[1]['target_id'])):
            code, oid = target['instrument_id'], target['target_id']
            expected_orders.add((oid,))
            row = orders[(oid,)]
            sell = signed < 0
            side = 'sell' if sell else 'buy'
            require((row['day'], row['formed_on'], row['instrument_id'], row['side'], row['quantity'], row['limit_price'])
                    == (day, target['formed_on'], code, side, abs(signed), None), f'{oid}: order sizing or instruction differs')
            quote = quotes[day, code]
            first = D(quote['open_price'])
            minimum, maximum = D(quote['lower_limit']), D(quote['upper_limit'])
            limit = quote['lagged_shares'] // 100
            price = (first * (D('0.9998') if sell else D('1.0002'))).quantize(CENT, rounding=ROUND_FLOOR if sell else ROUND_CEILING)
            allowed = minimum <= price <= maximum and first != (minimum if sell else maximum)
            quantity = (min(abs(signed), limit, position[code] if sell else abs(signed)) // 100 * 100) if allowed else 0
            credit, debit, tax = remaining()
            while quantity:
                notional = price * quantity
                assessment = fee_rows(notional, sell)
                cost = sum(item[0] for item in assessment.values())
                cash_change = (notional if sell else -notional) - cost
                if cash_change >= -max(ZERO, cash + credit - debit - tax):
                    break
                quantity -= 100
            status = 'filled' if quantity == abs(signed) else 'partial_expired' if quantity else 'expired'
            require((row['filled_quantity'], row['unfilled_quantity'], row['status']) == (quantity, abs(signed) - quantity, status),
                    f'{oid}: expected quantity {quantity}, recorded {row["filled_quantity"]}')
            if not quantity:
                continue
            expected_fills.add((oid,))
            fill = fills[(oid,)]
            effect = -quantity if sell else quantity
            expected_fill = dict(day=day, formed_on=target['formed_on'], instrument_id=code, side=side, quantity=quantity,
                                 signed_quantity=effect, price=price, reference_price=first, notional=notional,
                                 lagged_shares=quote['lagged_shares'], fees=cost, slippage=yuan((price - first) * effect),
                                 cash_effect=cash_change, settlement_day=due_on[day], source_ref=quote['source_ref'])
            require(expected_fill == {key: fill[key] for key in expected_fill}, f'{oid}: independent price, cost, fill or settlement differs')
            observed = {part['name']: (part['amount'], part['assessed_amount'], part['rate'], part['inclusion']) for part in fees[oid]}
            require(observed == assessment and len(observed) == len(fees[oid])
                    and all(part['charge_day'] == part['day'] == day and part['basis'] == notional for part in fees[oid]),
                    f'{oid}: independent fee breakdown differs')
            position[code] += effect
            pending.append((due_on[day], code, oid, cash_change))
            post(day, 'fill', code=code, order=oid, quantity=effect, amount=notional if sell else -notional)
            for fee, (amount, *_) in assessment.items():
                charges[fee] += amount
                post(day, 'trade_fee', code=code, order=oid, amount=-amount, fee=fee)
        for code in codes:
            net = position[code] - held_at_open.get(code, 0)
            if net > 0:
                lot = f'{code}:{day}'
                paid_lots[code].append(dict(lot_id=lot, acquired=day, quantity=net, per_share={}))
                post(day, 'tax_lot_acquisition', code=code, lot=lot, quantity=net)
            remaining_sale, sub = -net, defaultdict(Decimal)
            while remaining_sale > 0:
                lot = paid_lots[code][0]
                removed = min(lot['quantity'], remaining_sale)
                rate = statutory_rate(lot['acquired'], day)
                for action, price in lot['per_share'].items():
                    sub[action] += removed * price * rate
                    taxable_events.append(dict(disposition_day=day, code=code, action_id=action, acquired=lot['acquired'],
                                               shares=removed, gross_per_share=str(price), statutory_rate=str(rate)))
                post(day, 'tax_lot_disposition', code=code, lot=lot['lot_id'], quantity=-removed)
                remaining_sale -= removed
                lot['quantity'] -= removed
                if lot['quantity'] == 0:
                    paid_lots[code].popleft()
            for action, unrounded in sorted(sub.items()):
                tax = yuan(unrounded)
                accrued_tax += tax
                if tax:
                    pending_tax.append((day, code, action, tax))
                post(day, 'deferred_tax_accrual', code=code, action=action, amount=-tax)
        for box in actions_due:
            cash += box['gross']
            dividends_paid += box['gross']
            derived_actions.append({**box, 'type': 'payment'})
            code, action = box['instrument_id'], box['action_id']
            post(day, 'dividend_payment', code=code, action=action, amount=box['gross'])
            post(day, 'dividend_withholding', code=code, action=action)
        market_value, phantom = ZERO, ZERO
        for code in codes:
            units = position[code]
            if units:
                quote = quotes[day, code]
                close = D(quote['close_price'])
                value = yuan(units * close)
                market_value += value
                expected_positions.append(dict(day=day, instrument_id=code, quantity=units,
                    sellable_quantity=min(units, held_at_open.get(code, 0)), close_price=close, mark_day=day,
                    stale_sessions=0, market_value=value, source_ref=quote['source_ref']))
            by_action = defaultdict(Decimal)
            for lot in paid_lots[code]:
                basis = {action: lot['quantity'] * price for action, price in lot['per_share'].items()}
                expected_lots.append({k: lot[k] for k in ('lot_id', 'acquired', 'quantity')} | {
                    'day': day, 'instrument_id': code, 'dividend_basis': basis})
                for action, value in basis.items():
                    by_action[action] += value * statutory_rate(lot['acquired'], day)
            phantom += sum((yuan(value) for value in by_action.values()), ZERO)
        credit, debit, deferred = remaining()
        previous_nav = yuan(cash + credit - debit - deferred + market_value)
        daily.append(dict(day=day, settled_cash=cash, available_cash=max(ZERO, cash + credit - debit - deferred),
                          withdrawable_cash=max(ZERO, cash - debit - deferred), trade_receivable=credit, trade_payable=debit,
                          dividend_receivable=ZERO, withholding_payable=ZERO, deferred_tax_payable=deferred,
                          market_value=market_value, nav=previous_nav, hypothetical_liquidation_tax=phantom,
                          nav_after_hypothetical_liquidation_tax=previous_nav - phantom))
    require(set(orders) == expected_orders and set(fills) == expected_fills and set(fees) == {x[0] for x in expected_fills},
            'Unrecognized order, fill or fee evidence')
    for key, expected in [('daily', daily), ('positions', expected_positions), ('tax_lots', expected_lots),
                          ('actions', derived_actions), ('targets', target_sizes)]:
        actual = books[key]
        require(len(actual) == len(expected), f'{key}: expected {len(expected)}, recorded {len(actual)} rows')
        for wanted, record in zip(expected, actual):
            difference = {name: (value, record.get(name)) for name, value in wanted.items() if value != record.get(name)}
            require(not difference, f'{key} {wanted.get("day")}: independent differences {difference}')
    observed_journal = Counter()
    for number, row in enumerate(books['journal'], 1):
        require(row['event_id'] == number and row['posting_day'] == row['day'] and row['currency'] == 'CNY'
                and row['account_id'] == market['account_id'] and row['rule_version'] == market['profile']['profile_id'],
                f'Journal row {number} identity differs')
        observed_journal[tuple(row.get(k) for k in ('day', 'type', 'instrument_id', 'order_id', 'action_id', 'lot_id',
                                                    'quantity', 'amount', 'phase', 'effective_day', 'fee'))] += 1
    require(journal == observed_journal, f'Journal differences: missing={journal - observed_journal}; extra={observed_journal - journal}')
    return dict(orders=len(orders), fills=len(fills), fee_rows=sum(map(len, fees.values())), sessions=len(daily),
                position_rows=len(expected_positions), fifo_lot_rows=len(expected_lots), journal_rows=len(books['journal']),
                approved_targets=len(approved), dividend_entitlement_rows=len(derived_actions) // 2,
                total_fees_cny=str(sum(charges.values(), ZERO)), fee_amounts_cny={k: str(v) for k, v in charges.items()},
                dividend_paid_cny=str(dividends_paid), tax_accrued_cny=str(accrued_tax), tolerance_cny='0.00',
                tax_collected_cny=str(total_tax), tax_dispositions=taxable_events, ending_nav_cny=str(previous_nav),
                ending_cash_cny=str(cash), ending_hypothetical_liquidation_tax_cny=str(phantom), difference_total=0)


def account_readback(envelope, run_id, trial, definition_sha):
    from quant_research.adapters.central import CentralStore

    # Use the consumer's established plan and public-key trust selection.
    sys.path.insert(0, str(Path(__file__).parents[2] / 'ops' / 'backtest_service'))
    from verify import approved_release

    service = Path(os.environ['LOCALAPPDATA']) / 'QuantResearch' / 'BacktestEngineering'
    release = Path((service / 'active-release.txt').read_text(encoding='utf-8').strip())
    claimed = envelope['manifest']
    settings, plan = approved_release(release, claimed['build_sha256'], claimed['plan_sha256'], trial,
                                     definition_sha, claimed_key=claimed['key_id'])
    require(plan['runner'] == 'listed_cash_native', 'Signed plan is not the native listed-cash route')
    archive = CentralStore(archive_root=settings['archive_root'])

    def locate(digests):
        paths = {digest: archive.object_path(digest) for digest in digests}
        require(all(sha256(path.read_bytes()).hexdigest() == digest for digest, path in paths.items()),
                'Signed archive CAS object digest mismatch')
        return paths

    manifest = verify_attestation(envelope, {settings['key_id']: settings['public_key_hex']},
        environment=settings['environment'], trial_id=trial, task_id=plan['task_id'], lane=plan['lane'],
        definition_sha256=definition_sha, plan_revision=plan['plan_revision'], expected_accounts=plan['accounts'],
        resolve_many=locate, build_sha256=settings['build_sha256'], run_id=run_id, plan_sha256=canonical_hash(plan))
    account, = manifest['accounts']
    require((account['role'], account['cohort'], account['scenario']) == ('candidate', 'a-share-2024-two-banks', 'normal'),
            'Signed role or cohort differs')
    tables = {Path(item['path']).stem: {**item, 'path': archive.object_path(item['sha256'])} for item in account['evidence']}
    books = {name: decode(verified(ref)) for name, ref in tables.items()}
    require(books['independent_audit']['passed'] is True, 'Original service independent readback did not pass')
    return manifest, plan, tables, books


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('envelope', type=Path, help='Unmodified normal client result JSON')
    parser.add_argument('run_id')
    parser.add_argument('trial')
    parser.add_argument('definition_sha256')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    start, when = perf_counter(), datetime.now(timezone.utc)
    output = args.output.resolve()
    require(output.is_relative_to(ROOT.resolve()) and not output.exists(), 'Use fresh independent NAS evidence under the frozen engineering scope')
    raw = args.envelope.read_bytes()
    envelope = json.loads(raw)
    drafts, preflight = sources()
    require(args.definition_sha256 == preflight['definition_sha256'] == canonical_hash(drafts['definition']), 'Different approved definition')
    signed, plan, tables, books = account_readback(envelope, args.run_id, args.trial, args.definition_sha256)
    inputs = {'definition': args.definition_sha256, 'market_input': preflight['drafts']['market-input']['sha256'],
              'history': preflight['drafts']['history']['sha256'], 'preregistered_scope': preflight['scope']['sha256'],
              'source_snapshot': SOURCE_SHA, 'source_downloads': preflight['source_downloads']['sha256']}
    require({**books['market_inputs'], 'signal_ref': None} == drafts['market-input']
            and books['approved_targets']['history'] == drafts['history']
            and books['approved_targets']['signal_evidence']['definition'] == drafts['definition'], 'Signed native inputs differ from preregistration')
    market_ref, = plan['execution']['accounts']
    require(canonical_hash(books['market_inputs']) == market_ref['input_ref']['sha256']
            and signed['accounts'][0]['computation_id'] == canonical_hash({
                'schema': 'qr-listed-cash-computation-v1', 'inputs': market_ref['input_ref'], 'build': signed['build_sha256']})
            and market_ref['signal_definition_sha256'] == args.definition_sha256,
            'Signed market input, computation and approved definition do not bind together')
    require(books['account'] == {'profile_id': 'a_share_main_board_cash_v1', 'broker_id': 'engineering-hypothetical-cny-2024',
                                 'currency': 'CNY', 'account_id': 'cn-real-two-banks-2024'}, 'Signed market/tax profile differs')
    result = {'schema': 'qr-independent-native-cn-2024-journal-v1', 'run_id': args.run_id,
              'trial_id': args.trial, 'build_sha256': signed['build_sha256'], 'plan_sha256': signed['plan_sha256'],
              'bundle': signed['artifact_ref'], 'signature_and_full_bundle_readback': True, 'scope': signed['environment'],
              'envelope_sha256': sha256(raw).hexdigest(), 'approved_market_input_ref': market_ref['input_ref'],
              'tables': {name: {'sha256': ref['sha256'], 'bytes': ref['bytes']} for name, ref in tables.items()},
              'frozen_external_inputs': inputs, 'auditor_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
              'conventions': '2024 XSHG fixed two-bank conditions, exact cent-level reconciliation, model opening price and lagged participation'}
    try:
        summary = reconcile(drafts, books)
    except (ValueError, KeyError, IndexError) as exc:
        summary = {'difference_total': 1, 'first_difference': str(exc)}
    result.update(summary, started_at_utc=when.isoformat(), ended_at_utc=datetime.now(timezone.utc).isoformat(),
                  wall_seconds=perf_counter() - start)
    with output.open('x', encoding='utf-8') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write('\n')
    print(json.dumps({'path': str(output), 'sha256': sha256(output.read_bytes()).hexdigest(), **summary}))
    require(result['difference_total'] == 0, 'Independent cash/rights/financial reconciliation failed')


if __name__ == '__main__':
    main()
