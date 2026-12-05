//! Cash/share execution for the v2 trend contract using frozen close targets or formed orders.
use crate::error::{Error, Result};
use chrono::NaiveDate;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    initial_cash: f64,
    delay: usize,
    slippage_bps: f64,
    sessions: Vec<String>,
    quotes: BTreeMap<String, BTreeMap<String, Quote>>,
    orders: Option<BTreeMap<String, Vec<Order>>>,
    targets: Option<BTreeMap<String, BTreeMap<String, f64>>>,
    corporate_actions: Vec<Action>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Quote {
    open: f64,
    close: f64,
    high: f64,
    low: f64,
    pre_close: f64,
    volume: f64,
    valuation_only: bool,
    up_limit: Option<f64>,
    down_limit: Option<f64>,
}

#[derive(Clone, Copy, Deserialize, Serialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(rename_all = "snake_case")]
enum Side {
    Sell,
    Buy,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Order {
    symbol: String,
    side: Side,
    shares: i64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Basis {
    ratio: String,
    rounding: String,
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Action {
    Split {
        symbol: String,
        ex_date: String,
        basis: Basis,
    },
    CashDividend {
        symbol: String,
        ex_date: String,
        record_date: String,
        pay_date: String,
        cash_per_share: f64,
        entitlement_basis: Option<Basis>,
    },
}

#[derive(Serialize)]
struct Daily<'a> {
    trade_date: &'a str,
    cash_before: f64,
    signed_fill_notional: f64,
    cost: f64,
    settlement_cashflow: f64,
    cash_after: f64,
    receivables: f64,
    market_value: f64,
    reported_nav: f64,
    nav: f64,
    position_count: usize,
}

#[derive(Serialize)]
struct Fill<'a> {
    trade_date: &'a str,
    formation_date: &'a str,
    order_id: String,
    ts_code: &'a str,
    side: Side,
    requested_quantity: i64,
    fill_quantity: i64,
    cancelled_quantity: i64,
    open: f64,
    execution_price: f64,
    fill_notional: f64,
    cost: f64,
    slippage_cost: f64,
    reason: &'static str,
    status: &'static str,
}

#[derive(Serialize)]
struct Position<'a> {
    trade_date: &'a str,
    ts_code: &'a str,
    position_before: i64,
    position_adjustment: i64,
    fill_quantity: i64,
    position_after: i64,
    close: f64,
    market_value: f64,
}

#[derive(Serialize)]
struct Posting<'a> {
    trade_date: &'a str,
    ts_code: &'a str,
    kind: &'static str,
    quantity_before: i64,
    quantity_after: i64,
    position_adjustment: i64,
    share_ratio: f64,
    rounding: &'a str,
    cash_paid: f64,
    receivable_delta: f64,
}

#[derive(Default, Serialize)]
struct Book<'a> {
    daily_account: Vec<Daily<'a>>,
    fills: Vec<Fill<'a>>,
    positions: Vec<Position<'a>>,
    corporate_actions: Vec<Posting<'a>>,
}

fn invalid() -> Error {
    Error::bad("invalid_trend_v2_replay_input")
}

fn date(raw: &str) -> bool {
    NaiveDate::parse_from_str(raw, "%Y-%m-%d")
        .is_ok_and(|d| d.format("%Y-%m-%d").to_string() == raw)
}

fn positive(value: f64) -> bool {
    value.is_finite() && value > 0.0
}

fn add(left: i64, right: i64) -> Result<i64> {
    left.checked_add(right).ok_or_else(invalid)
}

impl Basis {
    fn shares(&self, shares: i64) -> Result<i64> {
        let (digits, exponent) = self
            .ratio
            .split_once(['e', 'E'])
            .unwrap_or((&self.ratio, "0"));
        let (whole, fraction) = digits.split_once('.').unwrap_or((digits, ""));
        let power = exponent.parse::<i32>().map_err(|_| invalid())?;
        let scale = i32::try_from(fraction.len())
            .map_err(|_| invalid())?
            .checked_sub(power)
            .ok_or_else(invalid)?;
        let coefficient: i128 = format!("{whole}{fraction}")
            .parse()
            .map_err(|_| invalid())?;
        let factor = 10_i128
            .checked_pow(scale.unsigned_abs())
            .ok_or_else(invalid)?;
        if coefficient <= 0 || shares < 0 {
            return Err(invalid());
        }
        let mut product = i128::from(shares)
            .checked_mul(coefficient)
            .ok_or_else(invalid)?;
        let denominator = if scale < 0 {
            product = product.checked_mul(factor).ok_or_else(invalid)?;
            1
        } else {
            factor
        };
        let (whole, remainder) = (product / denominator, product % denominator);
        let result = match self.rounding.as_str() {
            "floor" | "floor_integer" => whole,
            "ceil" | "ceiling_integer" | "ceiling_integer_after_decimal_multiplication" => {
                whole + i128::from(remainder != 0)
            }
            "exact_integer" if remainder == 0 => whole,
            _ => return Err(invalid()),
        };
        result.try_into().map_err(|_| invalid())
    }
}

type Holdings<'a> = Vec<(&'a str, i64)>;

fn quantity(holdings: &Holdings, symbol: &str) -> i64 {
    holdings
        .iter()
        .find_map(|(name, qty)| (*name == symbol).then_some(*qty))
        .unwrap_or(0)
}

fn hold<'a>(holdings: &mut Holdings<'a>, symbol: &'a str, qty: i64) -> Result<()> {
    if qty < 0 {
        return Err(invalid());
    }
    match holdings.iter().position(|(name, _)| *name == symbol) {
        Some(index) if qty == 0 => {
            holdings.remove(index);
        }
        Some(index) => holdings[index].1 = qty,
        None if qty != 0 => holdings.push((symbol, qty)),
        None => {}
    }
    Ok(())
}

// Preserve Python's floating-point floor division at whole lot boundaries.
fn board_lots(numerator: f64) -> i64 {
    if numerator <= 0.0 {
        return 0;
    }
    let quotient = (numerator - numerator % 100.0) / 100.0;
    (quotient.round() as i64).saturating_mul(100)
}

fn declared_orders(
    weights: &BTreeMap<String, f64>,
    quotes: &BTreeMap<String, Quote>,
    holdings: &Holdings,
    nav: f64,
) -> Result<Vec<Order>> {
    let universe: BTreeSet<_> = weights
        .keys()
        .map(String::as_str)
        .chain(holdings.iter().map(|(symbol, _)| *symbol))
        .collect();
    let mut orders = Vec::new();
    for symbol in universe {
        let weight = weights.get(symbol).copied().unwrap_or(0.0);
        let old = quantity(holdings, symbol);
        if weight == 0.0 && old == 0 {
            continue;
        }
        let price = quotes.get(symbol).ok_or_else(invalid)?.close;
        if !positive(price) {
            return Err(invalid());
        }
        let wanted = board_lots(weight * nav / price);
        let delta = wanted - old;
        let exit = weight == 0.0 && old > 0;
        if delta != 0 && (exit || delta.abs() as f64 * price >= 500.0) {
            orders.push(Order {
                symbol: symbol.to_owned(),
                side: if delta > 0 { Side::Buy } else { Side::Sell },
                shares: delta.abs(),
            });
        }
    }
    Ok(orders)
}

fn fill<'a>(
    day: &'a str,
    formation: &'a str,
    index: usize,
    symbol: &'a str,
    order: &Order,
    quote: &Quote,
    cash: f64,
    held: i64,
    bps: f64,
    split_since: bool,
) -> Result<Fill<'a>> {
    let opening = quote.open;
    if !positive(opening) || !positive(quote.pre_close) || order.shares <= 0 {
        return Err(invalid());
    }
    let buy = order.side == Side::Buy;
    let sign = if buy { 1 } else { -1 };
    let price = opening * (1.0 + sign as f64 * bps / 10_000.0);
    let (units, reason) = if split_since {
        (0, "cancel_pre_split_quantity")
    } else if quote.valuation_only
        || quote.volume <= 0.0
        || quote.high == quote.low
        || (opening / quote.pre_close - 1.0).abs() >= 0.095
    {
        (0, "conservative_daily_bar_guard")
    } else if (buy && quote.up_limit.is_some_and(|limit| opening >= limit - 1e-9))
        || (!buy
            && quote
                .down_limit
                .is_some_and(|limit| opening <= limit + 1e-9))
    {
        (0, "opening_price_at_limit")
    } else {
        let capacity = if buy {
            board_lots((cash - 5.0) / (price * 1.0003))
        } else {
            held
        };
        let mut units = order.shares.min(capacity);
        if buy || units != held {
            units = units / 100 * 100;
        }
        let reason = if units == order.shares {
            "filled"
        } else {
            "cash_position_or_lot_limited"
        };
        (units, reason)
    };
    let signed = sign * units;
    let notional = signed as f64 * price;
    let cost = if units == 0 {
        0.0
    } else {
        5.0_f64.max(notional.abs() * 0.0003)
    };
    Ok(Fill {
        trade_date: day,
        formation_date: formation,
        order_id: format!("{day}-{index}"),
        ts_code: symbol,
        side: order.side,
        requested_quantity: sign * order.shares,
        fill_quantity: signed,
        cancelled_quantity: sign * (order.shares - units),
        open: opening,
        execution_price: price,
        fill_notional: notional,
        cost,
        slippage_cost: units as f64 * (price - opening).abs(),
        reason,
        status: if units == order.shares {
            "filled"
        } else {
            "partial_or_cancelled"
        },
    })
}

fn validate(input: &Input) -> Result<()> {
    let sessions: BTreeSet<_> = input.sessions.iter().map(String::as_str).collect();
    let formation_valid = match (input.schema.as_str(), &input.orders, &input.targets) {
        ("qr-trend-v2-formed-orders-v1", Some(orders), None) => {
            orders.iter().all(|(day, orders)| {
                sessions.contains(day.as_str())
                    && orders.iter().all(|o| o.shares > 0 && !o.symbol.is_empty())
            })
        }
        ("qr-trend-v2-close-targets-v1", None, Some(targets)) => {
            targets.iter().all(|(day, weights)| {
                sessions.contains(day.as_str())
                    && weights.values().all(|&w| w.is_finite() && w >= 0.0)
                    && weights.values().sum::<f64>() <= 1.0 + 1e-9
            })
        }
        _ => false,
    };
    if !formation_valid
        || !positive(input.initial_cash)
        || !matches!(input.delay, 1 | 2)
        || !(0.0..10_000.0).contains(&input.slippage_bps)
        || input.sessions.len() < 2
        || !input.sessions.windows(2).all(|s| s[0] < s[1])
        || !sessions.iter().all(|d| date(d))
    {
        return Err(invalid());
    }
    for action in &input.corporate_actions {
        let valid = match action {
            Action::Split {
                symbol,
                ex_date,
                basis,
            } => !symbol.is_empty() && date(ex_date) && basis.shares(0).is_ok(),
            Action::CashDividend {
                symbol,
                ex_date,
                record_date,
                pay_date,
                cash_per_share,
                entitlement_basis,
            } => {
                !symbol.is_empty()
                    && [ex_date, record_date, pay_date]
                        .into_iter()
                        .all(|d| date(d))
                    && pay_date >= ex_date
                    && cash_per_share.is_finite()
                    && *cash_per_share >= 0.0
                    && entitlement_basis
                        .as_ref()
                        .is_none_or(|b| b.shares(0).is_ok())
            }
        };
        if !valid {
            return Err(invalid());
        }
    }
    Ok(())
}

fn replay(input: &Input) -> Result<Book<'_>> {
    validate(input)?;
    let mut book = Book::default();
    let mut holdings = Holdings::new();
    let mut due = BTreeMap::<(&str, &str), f64>::new();
    let mut queued = BTreeMap::<usize, Vec<Order>>::new();
    let mut cash = input.initial_cash;
    for (i, day) in input.sessions.iter().map(String::as_str).enumerate() {
        let quotes = input.quotes.get(day).ok_or_else(invalid)?;
        let previous = holdings.clone();
        let mut changes = BTreeMap::new();
        let mut fill_quantities = BTreeMap::new();
        let cash_before = cash;
        let (mut flows, mut notional, mut fees) = (0.0, 0.0, 0.0);
        for action in &input.corporate_actions {
            match action {
                Action::Split {
                    symbol,
                    ex_date,
                    basis,
                } if i != 0 && ex_date == day => {
                    let old = quantity(&holdings, symbol);
                    let new = basis.shares(old)?;
                    changes.insert(symbol.as_str(), new - old);
                    hold(&mut holdings, symbol, new)?;
                    book.corporate_actions.push(Posting {
                        trade_date: day,
                        ts_code: symbol,
                        kind: "split",
                        quantity_before: old,
                        quantity_after: new,
                        position_adjustment: new - old,
                        share_ratio: basis.ratio.parse().map_err(|_| invalid())?,
                        rounding: &basis.rounding,
                        cash_paid: 0.0,
                        receivable_delta: 0.0,
                    });
                }
                Action::CashDividend {
                    symbol,
                    ex_date,
                    pay_date,
                    ..
                } if day == ex_date || day == pay_date => {
                    let amount = *due.get(&(symbol, ex_date)).unwrap_or(&0.0);
                    for kind in ["dividend_ex", "dividend_pay"] {
                        let accrued = kind == "dividend_ex";
                        if (accrued && day != ex_date) || (!accrued && day != pay_date) {
                            continue;
                        }
                        let paid = if accrued { 0.0 } else { amount };
                        if !accrued {
                            cash += paid;
                            flows += paid;
                        }
                        book.corporate_actions.push(Posting {
                            trade_date: day,
                            ts_code: symbol,
                            kind,
                            quantity_before: 0,
                            quantity_after: 0,
                            position_adjustment: 0,
                            share_ratio: 1.0,
                            rounding: "none",
                            cash_paid: paid,
                            receivable_delta: if accrued { amount } else { -amount },
                        });
                    }
                }
                _ => {}
            }
        }
        if let Some(j) = i.checked_sub(input.delay) {
            let formation = input.sessions[j].as_str();
            let generated = queued.remove(&i);
            let incoming = if let Some(orders) = &input.orders {
                orders.get(formation)
            } else {
                generated.as_ref()
            };
            let mut orders: Vec<_> = incoming.into_iter().flatten().collect();
            orders.sort_by_key(|o| (o.side, o.symbol.as_str()));
            for (index, order) in orders.into_iter().enumerate() {
                let (symbol, quote) = quotes.get_key_value(&order.symbol).ok_or_else(invalid)?;
                let held = quantity(&holdings, &order.symbol);
                let split = input.corporate_actions.iter().any(|action| {
                    matches!(action, Action::Split { symbol, ex_date, .. }
                        if symbol == &order.symbol && formation < ex_date.as_str() && ex_date.as_str() <= day)
                });
                let deal = fill(
                    day,
                    formation,
                    index,
                    symbol,
                    order,
                    quote,
                    cash,
                    held,
                    input.slippage_bps,
                    split,
                )?;
                cash -= deal.fill_notional + deal.cost;
                if !cash.is_finite() || cash < -1e-8 {
                    return Err(invalid());
                }
                hold(&mut holdings, symbol, add(held, deal.fill_quantity)?)?;
                let total = fill_quantities.entry(symbol.as_str()).or_insert(0);
                *total = add(*total, deal.fill_quantity)?;
                notional += deal.fill_notional;
                fees += deal.cost;
                book.fills.push(deal);
            }
        }
        let mut receivables = 0.0;
        for action in &input.corporate_actions {
            if let Action::CashDividend {
                symbol,
                ex_date,
                record_date,
                pay_date,
                cash_per_share,
                entitlement_basis,
            } = action
            {
                let key = (symbol.as_str(), ex_date.as_str());
                if record_date == day {
                    let held = quantity(&holdings, symbol);
                    let shares = entitlement_basis
                        .as_ref()
                        .map_or(Ok(held), |basis| basis.shares(held))?;
                    due.insert(key, shares as f64 * cash_per_share);
                }
                if ex_date.as_str() <= day && day < pay_date.as_str() {
                    receivables += due.get(&key).copied().unwrap_or(0.0);
                }
            }
        }
        let mut market_value = 0.0;
        for (symbol, qty) in &holdings {
            let price = quotes.get(*symbol).ok_or_else(invalid)?.close;
            if !positive(price) {
                return Err(invalid());
            }
            market_value += *qty as f64 * price;
        }
        let marked: BTreeSet<_> = previous
            .iter()
            .chain(&holdings)
            .map(|(symbol, _)| *symbol)
            .chain(changes.keys().copied())
            .chain(fill_quantities.keys().copied())
            .collect();
        for symbol in marked {
            let close = quotes.get(symbol).ok_or_else(invalid)?.close;
            if !positive(close) {
                return Err(invalid());
            }
            let after = quantity(&holdings, symbol);
            book.positions.push(Position {
                trade_date: day,
                ts_code: symbol,
                position_before: quantity(&previous, symbol),
                position_adjustment: changes.get(symbol).copied().unwrap_or(0),
                fill_quantity: fill_quantities.get(symbol).copied().unwrap_or(0),
                position_after: after,
                close,
                market_value: after as f64 * close,
            });
        }
        let nav = cash + market_value + receivables;
        if !nav.is_finite() {
            return Err(invalid());
        }
        if i + input.delay < input.sessions.len() {
            if let Some(weights) = input.targets.as_ref().and_then(|targets| targets.get(day)) {
                queued.insert(
                    i + input.delay,
                    declared_orders(weights, quotes, &holdings, nav)?,
                );
            }
        }
        book.daily_account.push(Daily {
            trade_date: day,
            cash_before,
            signed_fill_notional: notional,
            cost: fees,
            settlement_cashflow: flows,
            cash_after: cash,
            receivables,
            market_value,
            reported_nav: nav,
            nav: nav / input.initial_cash,
            position_count: holdings.len(),
        });
    }
    Ok(book)
}

pub fn from_frozen_input(raw: &[u8], digest: &str) -> Result<Value> {
    if !crate::wire::digest(digest) || crate::wire::sha256(raw) != digest {
        return Err(Error::bad("trend_replay_input_digest_differs"));
    }
    let input: Input = serde_json::from_value(crate::wire::parse(raw)?).map_err(|_| invalid())?;
    let book = replay(&input)?;
    serde_json::to_value(book).map_err(|_| invalid())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exact_trend_rounding_and_order_lot_edges() {
        let mut basis = Basis {
            ratio: "1.1".into(),
            rounding: "exact_integer".into(),
        };
        assert_eq!(basis.shares(900), Ok(990));
        assert!(basis.shares(1).is_err());
        basis.rounding = "ceiling_integer".into();
        assert_eq!(basis.shares(1), Ok(2));
        basis.rounding = "floor".into();
        assert_eq!(basis.shares(1), Ok(1));
        assert_eq!(board_lots(-1.0), 0);
        assert_eq!(board_lots(100.1), 100);
    }
}
