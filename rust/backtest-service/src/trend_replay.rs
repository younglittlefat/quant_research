//! Cash/share execution for the v2 trend contract using frozen close targets or formed orders.
use crate::error::{Error, Result};
use chrono::NaiveDate;
use std::sync::Arc;

#[path = "trend_shared_market.rs"]
mod shared_market;
pub(crate) use shared_market::MarketCache;
#[cfg(test)]
pub(crate) fn market_decode_count() -> usize { shared_market::DECODES.get() }
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};
use crate::{trend_base, trend_signal, trend_signal_formation, trend_signal_source};

#[path = "trend_base_audit.rs"]
pub mod audit;
#[path = "trend_base_matrix.rs"]
pub mod matrix;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    initial_cash: f64,
    delay: usize,
    slippage_bps: f64,
    opening_policy: Option<OpeningPolicy>,
    opening_buy_allocation: Option<BuyAllocation>,
    #[serde(default)] sessions: Vec<String>,
    #[serde(default)] quotes: Arc<BTreeMap<String, BTreeMap<String, Quote>>>,
    #[serde(skip)] cash_target_marks: Option<BTreeMap<String, usize>>,
    #[serde(skip)] shared_market_ref: Option<Value>,
    #[serde(skip)] carriers: Option<BTreeSet<String>>,
    orders: Option<BTreeMap<String, Vec<Order>>>,
    targets: Option<BTreeMap<String, BTreeMap<String, f64>>>,
    native_source: Option<NativeSource>,
    engineering_vintage: Option<Value>,
    #[serde(default)] corporate_actions: Vec<Action>,
}

/// Engineering-only source locator. Bytes, projections, calendars and actions
/// are checked against fixed historical source identities before replay.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct NativeSource {
    quotes_path: String,
    events_path: String,
    runtime_path: String,
    cohort: String,
    scenario: String,
    role: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Quote {
    open: f64,
    close: f64,
    high: f64,
    low: f64,
    #[serde(default, deserialize_with = "optional_reference_price")]
    pre_close: f64,
    volume: f64,
    valuation_only: bool,
    up_limit: Option<f64>,
    down_limit: Option<f64>,
    observed_open: Option<f64>,
    opening_halt: Option<bool>,
    full_session_halt: Option<bool>,
}

fn optional_reference_price<'de, D: serde::Deserializer<'de>>(raw: D) -> std::result::Result<f64, D::Error> {
    Ok(Option::<f64>::deserialize(raw)?.unwrap_or(f64::NAN))
}

#[derive(Clone, Copy, Deserialize, PartialEq, Eq)]
enum OpeningPolicy {
    #[serde(rename = "trend_observed_open_v1")]
    Observed,
}

#[derive(Clone, Copy, Deserialize)]
enum BuyAllocation {
    #[serde(rename = "proportional_lots_after_sales_v1")]
    ProportionalLotsAfterSales,
}

/// Cash is measured after sell fills. One common scale applies to every executable
/// buy, including its minimum commission. Residual cash grants no code priority.
fn proportional_buys<'a>(basket: &[(&'a str, i64, f64)], cash: f64) -> BTreeMap<&'a str,i64> {
    let units = |request: i64, scale: f64| ((request / 100) as f64 * scale).floor() as i64 * 100;
    let fits = |scale: f64| {
        let mut debit: Vec<_> = basket.iter().filter_map(|(_,n,p)| {
            let value = units(*n,scale) as f64 * p;
            (value>0.).then(|| value+(value*0.0003).max(5.))
        }).collect();
        debit.sort_by(f64::total_cmp);
        debit.iter().sum::<f64>() <= cash
    };
    let mut scale=1.;
    if !fits(scale) {
        let (mut lo,mut hi)=(0.,1.);
        for _ in 0..56 {
            let mid=(lo+hi)*0.5;
            if fits(mid) { lo=mid; } else { hi=mid; }
        }
        scale=lo;
    }
    basket.iter().map(|(symbol,n,_)| (*symbol,units(*n,scale))).collect()
}

impl Quote {
    fn opening_rejection(&self, buy: bool, model_price: f64, policy: Option<OpeningPolicy>) -> Option<&'static str> {
        const EPS: f64 = 1e-9;
        if policy.is_none() {
            if self.valuation_only || self.volume <= 0.0 || self.high == self.low
                || (self.open / self.pre_close - 1.0).abs() >= 0.095 {
                return Some("conservative_daily_bar_guard");
            }
            return ((buy && self.up_limit.is_some_and(|limit| self.open >= limit - EPS))
                || (!buy && self.down_limit.is_some_and(|limit| self.open <= limit + EPS)))
                .then_some("opening_price_at_limit");
        }
        if self.opening_halt == Some(true) || self.full_session_halt == Some(true) {
            return Some("known_opening_halt");
        }
        if !self.observed_open.is_some_and(|opening| positive(opening) && (opening - self.open).abs() <= EPS) {
            return Some("observed_open_missing_or_mismatch");
        }
        let (Some(upper), Some(lower)) = (self.up_limit, self.down_limit) else {
            return Some("opening_price_band_missing_or_invalid");
        };
        if !positive(lower) || !upper.is_finite() || upper <= lower {
            return Some("opening_price_band_missing_or_invalid");
        }
        if self.open < lower - EPS || self.open > upper + EPS {
            return Some("observed_open_outside_price_band");
        }
        if !positive(self.pre_close) {
            return Some("opening_reference_price_missing_or_invalid");
        }
        if (self.open / self.pre_close - 1.0).abs() >= 0.095 {
            return Some("opening_gap_risk_guard");
        }
        if (buy && self.open >= upper - EPS) || (!buy && self.open <= lower + EPS) {
            return Some("opening_price_at_directional_limit");
        }
        (model_price > upper + EPS || model_price < lower - EPS).then_some("opening_model_price_outside_band")
    }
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

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct Basis {
    ratio: String,
    rounding: String,
}

#[derive(Clone, Deserialize)]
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

#[derive(Serialize)]
struct DailyEquity<'a> {
    trade_date: &'a str,
    equity: f64,
    daily_return: f64,
}

#[derive(Serialize)]
struct ExecutionContract {
    delay: usize,
    cost: f64,
    initial_cash: f64,
    engine_version: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    opening_guard: Option<&'static str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    slippage_bps: Option<u32>,
}

#[derive(Serialize)]
struct CompleteDecision<'a> {
    formation_date: &'a str,
    portfolio_json: String,
    result_json: String,
    execution_in_window: bool,
}

#[derive(Default, Serialize)]
struct Book<'a> {
    daily_account: Vec<Daily<'a>>,
    fills: Vec<Fill<'a>>,
    positions: Vec<Position<'a>>,
    corporate_actions: Vec<Posting<'a>>,
    /// Diagnostic native outputs. They are not a replacement for the original
    /// decision/formation receipt schema or an independent financial audit.
    #[serde(skip_serializing_if = "Option::is_none")]
    native_targets: Option<Vec<Value>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    native_decisions: Option<Vec<Value>>,
    // Only native engineering output has these additional original tables.
    // Independent audit, type/schema fidelity and service admission remain separate.
    #[serde(skip_serializing_if = "Option::is_none")]
    daily_equity: Option<Vec<DailyEquity<'a>>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    execution_contract: Option<Vec<ExecutionContract>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    decisions: Option<Vec<CompleteDecision<'a>>>,
}

fn invalid() -> Error {
    Error::bad("invalid_trend_v2_replay_input")
}

// The frozen decision records use Python json.dumps(sort_keys=True), whose
// default separators include one space. wire::canonical supplies the Python
// float spelling and sorted keys; add separator spaces only outside strings.
fn decision_json(value: &Value) -> Result<String> {
    let compact = crate::wire::canonical(value)?;
    let mut text = String::with_capacity(compact.len());
    let (mut in_string, mut escaped) = (false, false);
    for ch in compact.chars() {
        text.push(ch);
        if in_string {
            if escaped { escaped = false; }
            else if ch == '\\' { escaped = true; }
            else if ch == '"' { in_string = false; }
        } else if ch == '"' {
            in_string = true;
        } else if ch == ',' || ch == ':' {
            text.push(' ');
        }
    }
    Ok(text)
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
    opening_policy: Option<OpeningPolicy>,
    allocated_buy: Option<i64>,
) -> Result<Fill<'a>> {
    let opening = quote.open;
    if !positive(opening) || (opening_policy.is_none() && !positive(quote.pre_close)) || order.shares <= 0 {
        return Err(invalid());
    }
    let buy = order.side == Side::Buy;
    let sign = if buy { 1 } else { -1 };
    let price = opening * (1.0 + sign as f64 * bps / 10_000.0);
    let (units, reason) = if split_since {
        (0, "cancel_pre_split_quantity")
    } else if let Some(reason) = quote.opening_rejection(buy, price, opening_policy) {
        (0, reason)
    } else {
        let capacity = if let Some(units) = allocated_buy {
            units
        } else if buy {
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

fn native_role(source: &NativeSource) -> Result<Option<trend_signal::Role>> {
    Ok(match source.role.as_str() {
        "base" => None,
        "candidate" => Some(trend_signal::Role::ConsensusTransfer),
        "control:direct_parent" => Some(trend_signal::Role::DirectParent),
        "control:simple_transfer" => Some(trend_signal::Role::SimpleTransfer),
        "control:state_parent" => Some(trend_signal::Role::StateParent),
        "control:cash" => Some(trend_signal::Role::Cash),
        _ => return Err(Error::bad("unsupported_trend_native_engineering_role")),
    })
}

fn load_native(input: &mut Input) -> Result<(Vec<trend_signal_formation::ObservedSeries>, Option<trend_signal::Role>)> {
    if !input.sessions.is_empty() || !input.quotes.is_empty() || !input.corporate_actions.is_empty()
        || input.orders.is_some() || input.targets.is_some() || input.initial_cash != 100_000.0 {
        return Err(Error::bad("trend_native_untrusted_projection_rejected"));
    }
    let source = input.native_source.as_ref().ok_or_else(invalid)?;
    let role = native_role(source)?;
    let (delay, slippage) = match source.scenario.as_str() {
        "normal" => (1, 5.0), "cost" => (1, 10.0), "delay" => (2, 5.0),
        _ => return Err(Error::bad("unsupported_trend_native_scenario")),
    };
    if input.delay != delay || input.slippage_bps != slippage {
        return Err(Error::bad("trend_native_scenario_differs"));
    }
    let projection = trend_signal_source::load(std::path::Path::new(&source.quotes_path),
        std::path::Path::new(&source.events_path), std::path::Path::new(&source.runtime_path), &source.cohort)?;
    Ok((apply_projection(input, projection)?, role))
}

fn apply_projection(input: &mut Input, projection: trend_signal_source::SourceProjection)
    -> Result<Vec<trend_signal_formation::ObservedSeries>> {
    let mut actions = Vec::new();
    for event in projection.events.as_array().ok_or_else(invalid)? {
        let text = |name| event.get(name).and_then(Value::as_str).map(str::to_owned).ok_or_else(invalid);
        match text("kind")?.as_str() {
            "split" => {
                let ratio = event.get("share_ratio").and_then(Value::as_number).ok_or_else(invalid)?.to_string();
                actions.push(Action::Split { symbol: text("symbol")?, ex_date: text("ex_date")?,
                    basis: Basis { ratio, rounding: text("rounding")? } });
            }
            "cash_dividend" => actions.push(Action::CashDividend { symbol: text("symbol")?,
                ex_date: text("ex_date")?, record_date: text("record_date")?, pay_date: text("pay_date")?,
                cash_per_share: event.get("cash_per_share").and_then(Value::as_f64).ok_or_else(invalid)?,
                entitlement_basis: None }),
            _ => return Err(Error::bad("unsupported_trend_native_corporate_action")),
        }
    }
    input.sessions = projection.sessions;
    input.quotes = projection.quotes.into_iter().map(|(day, rows)| (day, rows.into_iter().map(|(s, q)| (s, Quote {
        open:q.open, close:q.close, high:q.high, low:q.low, pre_close:q.pre_close, volume:q.volume,
        valuation_only:q.valuation_only, up_limit:q.up_limit, down_limit:q.down_limit,
        observed_open:None, opening_halt:None, full_session_halt:None,
    })).collect())).collect::<BTreeMap<_,_>>().into();
    input.corporate_actions = actions;
    Ok(projection.series)
}

fn validate(input: &Input) -> Result<()> {
    let sessions: BTreeSet<_> = input.sessions.iter().map(String::as_str).collect();
    let formation_valid = match (input.schema.as_str(), &input.orders, &input.targets, &input.native_source) {
        ("qr-trend-v2-formed-orders-v1", Some(orders), None, None) => {
            orders.iter().all(|(day, orders)| {
                sessions.contains(day.as_str())
                    && orders.iter().all(|o| o.shares > 0 && !o.symbol.is_empty())
            })
        }
        ("qr-trend-v2-close-targets-v1", None, Some(targets), None) => {
            targets.iter().all(|(day, weights)| {
                sessions.contains(day.as_str())
                    && weights.values().all(|&w| w.is_finite() && w >= 0.0)
                    && weights.values().sum::<f64>() <= 1.0 + 1e-9
            })
        }
        ("qr-trend-v2-native-engineering-v1", None, None, Some(source)) => native_role(source).is_ok(),
        _ => false,
    };
    if !formation_valid
        || input.opening_buy_allocation.is_some() && input.opening_policy.is_none()
        || !positive(input.initial_cash)
        || !matches!(input.delay, 1 | 2)
        || !(0.0..10_000.0).contains(&input.slippage_bps)
        || input.sessions.len() < 2
        || !input.sessions.windows(2).all(|s| s[0] < s[1])
        || !sessions.iter().all(|d| date(d))
    {
        return Err(invalid());
    }
    if input.opening_policy.is_some() && (input.native_source.is_some()
        || !matches!((input.delay, input.slippage_bps), (1, 25.0 | 50.0) | (2, 25.0))
        || input.carriers.is_none() && input.sessions.iter().any(|day| input.quotes.get(day).is_none_or(|quotes| quotes.is_empty()
            || quotes.values().any(|quote| quote.opening_halt != Some(quote.valuation_only)
                || quote.full_session_halt.is_none()
                || (quote.full_session_halt == Some(true) && !quote.valuation_only))))) {
        return Err(Error::bad("invalid_trend_observed_open_contract"));
    }
    let event_session = |day: &str| day < input.sessions[0].as_str()
        || day > input.sessions.last().unwrap().as_str() || sessions.contains(day);
    let mut splits = BTreeSet::new();
    let mut dividend_terms = BTreeSet::new();
    for action in &input.corporate_actions {
        let valid = match action {
            Action::Split {
                symbol,
                ex_date,
                basis,
            } => !symbol.is_empty() && date(ex_date) && event_session(ex_date)
                && splits.insert((symbol, ex_date)) && basis.shares(0).is_ok(),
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
                    && record_date < ex_date && pay_date >= ex_date
                    && event_session(record_date) && event_session(ex_date)
                    && dividend_terms.insert((symbol, record_date, ex_date, pay_date, cash_per_share.to_bits()))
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

pub(crate) struct DeclaredPolicy {
    pub scenario: String,
    pub targets: BTreeMap<String, Vec<(String, f64)>>,
    pub rebalance: BTreeSet<String>,
}

fn replay<'a>(input: &'a Input, native: Option<(&[trend_signal_formation::ObservedSeries],
    Option<trend_signal::Role>, Option<&[trend_signal_formation::FormationDay]>)>,
    declared: Option<&DeclaredPolicy>) -> Result<Book<'a>> {
    replay_with_callback(input, native, declared, None)
}

type DecisionCallback<'a> = dyn FnMut(&Value) -> Result<Value> + 'a;

fn replay_with_callback<'a>(input: &'a Input, native: Option<(&[trend_signal_formation::ObservedSeries],
    Option<trend_signal::Role>, Option<&[trend_signal_formation::FormationDay]>)>,
    declared: Option<&DeclaredPolicy>, mut decide: Option<&mut DecisionCallback<'_>>) -> Result<Book<'a>> {
    replay_with_records(input,native,declared,decide,true)
}

fn replay_with_records<'a>(input: &'a Input, native: Option<(&[trend_signal_formation::ObservedSeries],
    Option<trend_signal::Role>, Option<&[trend_signal_formation::FormationDay]>)>,
    declared: Option<&DeclaredPolicy>, mut decide: Option<&mut DecisionCallback<'_>>, record_decisions: bool) -> Result<Book<'a>> {
    validate(input)?;
    if usize::from(native.is_some()) + usize::from(declared.is_some()) + usize::from(decide.is_some()) > 1 {
        return Err(invalid());
    }
    let complete = native.is_some() || declared.is_some() || decide.is_some();
    let mut book = Book::default();
    if complete {
        book.native_targets = Some(Vec::new());
        book.native_decisions = Some(Vec::new());
        book.daily_equity = Some(Vec::new());
        let scenario = if decide.is_some() {
            match (input.delay, input.slippage_bps) { (1, 25.0) => "normal", (1, 50.0) => "cost", (2, 25.0) => "delay", _ => return Err(invalid()) }
        } else if let Some(policy) = declared { policy.scenario.as_str() }
            else { input.native_source.as_ref().ok_or_else(invalid)?.scenario.as_str() };
        let cost = match scenario {
            "normal" | "delay" => 1.0,
            "cost" => 2.0,
            _ => return Err(Error::bad("unsupported_trend_native_scenario")),
        };
        book.execution_contract = Some(vec![ExecutionContract {
            delay: input.delay, cost, initial_cash: input.initial_cash,
            engine_version: if input.opening_buy_allocation.is_some() {
                "trend_cash_share_v2_proportional_lots_after_sales"
            } else { "trend_cash_share_v2_decimal" },
            opening_guard: input.opening_policy.map(|_| "service_supplied"),
            slippage_bps: input.opening_policy.map(|_| input.slippage_bps as u32),
        }]);
        book.decisions = Some(Vec::new());
    }
    let mut holdings = Holdings::new();
    let mut costs = BTreeMap::<String, f64>::new();
    let mut entries = BTreeMap::<String, NaiveDate>::new();
    let mut due = vec![0.0; input.corporate_actions.len()];
    let mut queued = BTreeMap::<usize, Vec<Order>>::new();
    let mut cash = input.initial_cash;
    let mut previous_nav: Option<f64> = None;
    for (i, day) in input.sessions.iter().map(String::as_str).enumerate() {
        let quotes = input.quotes.get(day).ok_or_else(invalid)?;
        let previous = holdings.clone();
        let mut changes = BTreeMap::new();
        let mut fill_quantities = BTreeMap::new();
        let cash_before = cash;
        let (mut flows, mut notional, mut fees) = (0.0, 0.0, 0.0);
        for (event, action) in input.corporate_actions.iter().enumerate() {
            match action {
                Action::Split {
                    symbol,
                    ex_date,
                    basis,
                } if i != 0 && ex_date == day => {
                    let old = quantity(&holdings, symbol);
                    let new = basis.shares(old)?;
                    changes.insert(symbol.as_str(), new - old);
                    if complete && old > 0 {
                        let ratio: f64 = basis.ratio.parse().map_err(|_| invalid())?;
                        if !positive(ratio) { return Err(invalid()); }
                        *costs.get_mut(symbol).ok_or_else(invalid)? /= ratio;
                        if new == 0 { costs.remove(symbol); entries.remove(symbol); }
                    }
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
                } => {
                    let pay_now = day == pay_date || (i > 0 && input.sessions[i-1] < *pay_date && pay_date.as_str() < day);
                    let amount = due[event];
                    for kind in ["dividend_ex", "dividend_pay"] {
                        let accrued = kind == "dividend_ex";
                        if (accrued && day != ex_date) || (!accrued && !pay_now) {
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
            let mut buy_caps=None;
            for (index, &order) in orders.iter().enumerate() {
                if order.side==Side::Buy && input.opening_buy_allocation.is_some() && buy_caps.is_none() {
                    let mut basket=Vec::new();
                    for buy in &orders[index..] {
                        let quote=quotes.get(&buy.symbol).ok_or_else(invalid)?;
                        let price=quote.open*(1.+input.slippage_bps/10_000.);
                        let adjusted=input.corporate_actions.iter().any(|action|
                            matches!(action, Action::Split { symbol, ex_date, .. } if symbol==&buy.symbol
                                && formation<ex_date.as_str() && ex_date.as_str()<=day));
                        if !adjusted && quote.opening_rejection(true,price,input.opening_policy).is_none() {
                            basket.push((buy.symbol.as_str(),buy.shares,price));
                        }
                    }
                    buy_caps=Some(proportional_buys(&basket,cash));
                }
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
                    input.opening_policy,
                    buy_caps.as_ref().and_then(|caps|caps.get(order.symbol.as_str()).copied()),
                )?;
                cash -= deal.fill_notional + deal.cost;
                if !cash.is_finite() || cash < -1e-8 {
                    return Err(invalid());
                }
                let next_holding = add(held, deal.fill_quantity)?;
                if complete && deal.fill_quantity != 0 {
                    if deal.fill_quantity > 0 {
                        let previous_cost = costs.get(symbol).copied().unwrap_or(0.0);
                        let next_cost = (previous_cost * held as f64
                            + deal.fill_quantity as f64 * deal.execution_price) / next_holding as f64;
                        if !next_cost.is_finite() { return Err(invalid()); }
                        costs.insert(symbol.to_owned(), next_cost);
                        if !entries.contains_key(symbol.as_str()) {
                            let entry = NaiveDate::parse_from_str(day, "%Y-%m-%d").map_err(|_| invalid())?;
                            entries.insert(symbol.to_owned(), entry);
                        }
                    }
                    if next_holding == 0 { costs.remove(symbol); entries.remove(symbol); }
                }
                hold(&mut holdings, symbol, next_holding)?;
                let total = fill_quantities.entry(symbol.as_str()).or_insert(0);
                *total = add(*total, deal.fill_quantity)?;
                notional += deal.fill_notional;
                fees += deal.cost;
                book.fills.push(deal);
            }
        }
        let mut receivables = 0.0;
        for (event, action) in input.corporate_actions.iter().enumerate() {
            if let Action::CashDividend {
                symbol,
                ex_date,
                record_date,
                pay_date,
                cash_per_share,
                entitlement_basis,
            } = action
            {
                if record_date == day {
                    let held = quantity(&holdings, symbol);
                    let shares = entitlement_basis
                        .as_ref()
                        .map_or(Ok(held), |basis| basis.shares(held))?;
                    due[event] = shares as f64 * cash_per_share;
                }
                if ex_date.as_str() <= day && day < pay_date.as_str() {
                    receivables += due[event];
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
        if let Some(equity) = book.daily_equity.as_mut() {
            let daily_return = match previous_nav {
                None => 0.0,
                Some(value) if value != 0.0 => nav / value - 1.0,
                Some(_) => return Err(Error::bad("unsupported_trend_zero_previous_nav")),
            };
            if !daily_return.is_finite() { return Err(invalid()); }
            equity.push(DailyEquity { trade_date: day, equity: nav, daily_return });
            previous_nav = Some(nav);
        }
        if i + 1 < input.sessions.len() {
            if let Some(decide) = decide.as_mut() {
                let mut portfolio_holdings = serde_json::Map::new();
                for (symbol, shares) in &holdings {
                    let close = quotes.get(*symbol).ok_or_else(invalid)?.close;
                    portfolio_holdings.insert((*symbol).to_owned(), serde_json::json!({
                        "shares":shares, "cost_basis":costs.get(*symbol).ok_or_else(invalid)?,
                        "entry_date":entries.get(*symbol).ok_or_else(invalid)?.to_string(),
                        "value": *shares as f64 * close,
                    }));
                }
                let portfolio = serde_json::json!({"as_of_date":day,"cash":cash,"total_value":nav,
                    "holdings":portfolio_holdings,"cluster_assignments":{},
                    "metadata":{"initial_capital":input.initial_cash,"cash_source":"trade_history_ledger",
                                "ledger_scope":"trend_current_default_family_mix"}});
                let response = decide(&portfolio)?;
                let decision = &response["decision"];
                let mut requested = BTreeSet::new();
                let orders = decision["orders"].as_array().ok_or_else(invalid)?.iter().map(|order| {
                    let symbol = order["symbol"].as_str().filter(|symbol| quotes.contains_key(*symbol) && input.carriers.as_ref().is_none_or(|scope| scope.contains(*symbol))).ok_or_else(invalid)?;
                    let side = match order["action"].as_str() {
                        Some("buy") => Side::Buy, Some("sell") => Side::Sell, _ => return Err(invalid()),
                    };
                    let shares = order["shares"].as_i64().filter(|shares| *shares > 0).ok_or_else(invalid)?;
                    if !requested.insert((symbol, side)) { return Err(invalid()); }
                    Ok(Order { symbol: symbol.to_owned(), side, shares })
                }).collect::<Result<Vec<_>>>()?;
                if input.cash_target_marks.is_some() && (!orders.is_empty() || !holdings.is_empty() || nav != input.initial_cash) {
                    return Err(invalid());
                }
                let positions = decision["target_portfolio"]["target_positions"].as_object().ok_or_else(invalid)?;
                let order = response["target_order"].as_array().filter(|order| order.len() == positions.len()).ok_or_else(invalid)?;
                let mut seen = BTreeSet::new();
                let mut exposure = 0.0;
                for key in order {
                    let symbol = key.as_str().filter(|symbol| seen.insert(*symbol)).ok_or_else(invalid)?;
                    let target = positions.get(symbol).ok_or_else(invalid)?;
                    let weight = target.get("target_weight").or_else(|| target.get("weight"))
                        .map(|value| value.as_f64().ok_or_else(invalid)).transpose()?.unwrap_or(0.0);
                    let price_available = if let Some(marks) = &input.cash_target_marks {
                        weight * nav < 500. && marks.get(symbol).is_some_and(|first| *first <= i)
                    } else {
                        quotes.contains_key(symbol) && input.carriers.as_ref().is_none_or(|scope| scope.contains(symbol))
                    };
                    if (!price_available && weight > 0.0) || !weight.is_finite() || weight < 0.0 {
                        return Err(Error::bad("invalid_trend_close_target_weight"));
                    }
                    exposure += weight;
                    if record_decisions {
                        book.native_targets.as_mut().unwrap().push(serde_json::json!({
                            "formation_date":day,"ts_code":symbol,"target_weight":weight}));
                    }
                }
                if exposure > 1.0 + 1e-8 { return Err(invalid()); }
                let executes = i + input.delay < input.sessions.len();
                if record_decisions {
                    book.decisions.as_mut().unwrap().push(CompleteDecision { formation_date: day,
                        portfolio_json: decision_json(&portfolio)?, result_json: decision_json(decision)?,
                        execution_in_window: executes });
                }
                if executes { queued.insert(i+input.delay, orders); }
            } else if let Some((market, role, cached)) = native.as_ref() {
                let formation_day = NaiveDate::parse_from_str(day, "%Y-%m-%d").map_err(|_| invalid())?;
                let owned;
                let formed = if let Some(cache) = cached {
                    let value = cache.get(i).ok_or_else(invalid)?;
                    if value.as_of != formation_day { return Err(invalid()); }
                    value
                } else {
                    owned = trend_signal_formation::prepare_day(market, formation_day)
                        .map_err(|_| Error::bad("trend_native_formation_failed"))?;
                    &owned
                };
                let mut snapshot = Vec::with_capacity(holdings.len());
                for (symbol, shares) in &holdings {
                    snapshot.push(trend_base::Holding { symbol: (*symbol).to_owned(), shares: *shares,
                        cost_basis: *costs.get(*symbol).ok_or_else(invalid)?,
                        entry_date: *entries.get(*symbol).ok_or_else(invalid)?, stop_level: 0.0 });
                }
                let account = trend_base::Account { as_of: formation_day, cash, total_value: nav, holdings: snapshot };
                let (target_sequence, orders, diagnostic, base_result) = if let Some(role) = role {
                    let target = formed.candidate(*role).map_err(|_| Error::bad("trend_native_candidate_failed"))?;
                    let sequence: Vec<_> = formed.assets.iter().zip(&target.target)
                        .map(|(asset, value)| (asset.symbol.clone(), *value)).collect();
                    let weights: BTreeMap<_, _> = sequence.iter().cloned().collect();
                    let orders = declared_orders(&weights, quotes, &holdings, nav)?;
                    let diagnostics = serde_json::json!({"decision_mode":"declared_close_target_policy"});
                    (sequence, orders, diagnostics, None)
                } else {
                    let (decision, complete) = formed.deployed_base_complete(&account)
                        .map_err(|_| Error::bad("trend_native_base_failed"))?;
                    let sequence: Vec<_> = decision.target_positions.iter()
                        .map(|position| (position.symbol.clone(), position.weight)).collect();
                    let orders: Vec<_> = decision.orders.iter().map(|order| Order {
                        symbol: order.symbol.clone(),
                        side: if order.action == trend_base::Action::Buy { Side::Buy } else { Side::Sell },
                        shares: order.shares,
                    }).collect();
                    let items: Vec<_> = decision.orders.iter().map(|order| serde_json::json!({
                        "symbol":order.symbol, "action":if order.action == trend_base::Action::Buy {"buy"} else {"sell"},
                        "shares":order.shares, "reason":order.reason, "current_price":order.price,
                        "signal_strength":order.signal_strength, "momentum_score":order.momentum_score,
                        "target_weight":order.target_weight,
                    })).collect();
                    let diagnostics = serde_json::json!({"decision_mode":"stateful_native", "orders":items,
                                                         "deferred_count":decision.deferred_orders.len()});
                    (sequence, orders, diagnostics, Some(complete))
                };
                if target_sequence.iter().any(|(_, v)| !v.is_finite() || *v < 0.0)
                    || target_sequence.iter().map(|(_, v)| *v).sum::<f64>() > 1.0 + 1e-8 {
                    return Err(invalid());
                }
                for (symbol, value) in &target_sequence {
                    book.native_targets.as_mut().unwrap().push(serde_json::json!({
                        "formation_date":day, "ts_code":symbol, "target_weight":value,
                    }));
                }
                if let Some(decisions) = book.decisions.as_mut() {
                    let mut portfolio_holdings = serde_json::Map::new();
                    for holding in &account.holdings {
                        let close = quotes.get(&holding.symbol).ok_or_else(invalid)?.close;
                        portfolio_holdings.insert(holding.symbol.clone(), serde_json::json!({
                            "shares":holding.shares, "cost_basis":holding.cost_basis,
                            "entry_date":holding.entry_date.to_string(), "value":holding.shares as f64 * close,
                        }));
                    }
                    let portfolio = serde_json::json!({
                        "as_of_date":day, "cash":cash, "total_value":nav,
                        "holdings":portfolio_holdings, "cluster_assignments":{},
                        "metadata":{"initial_capital":input.initial_cash, "cash_source":"trade_history_ledger",
                                    "ledger_scope":"trend_current_default_family_mix"},
                    });
                    let result = if let Some(value) = base_result { value } else {
                        let weights: BTreeMap<_, _> = target_sequence.iter().cloned().collect();
                        let mut target_positions = serde_json::Map::new();
                        for (symbol, weight) in &target_sequence {
                            target_positions.insert(symbol.clone(), serde_json::json!({"target_weight":weight}));
                        }
                        let recorded_orders: Vec<_> = orders.iter().map(|order| {
                            let exit = weights.get(&order.symbol).copied().unwrap_or(0.0) == 0.0
                                && quantity(&holdings, &order.symbol) > 0;
                            serde_json::json!({"symbol":order.symbol,
                                "action":if order.side == Side::Buy {"buy"} else {"sell"},
                                "shares":order.shares,
                                "reason":if exit {"target_exit"} else {"declared_rebalance"}})
                        }).collect();
                        serde_json::json!({"orders":recorded_orders,
                            "target_portfolio":{"target_positions":target_positions},
                            "decision_model":"declared_close_target_policy", "decision_date":day})
                    };
                    decisions.push(CompleteDecision { formation_date:day,
                        portfolio_json:decision_json(&portfolio)?, result_json:decision_json(&result)?,
                        execution_in_window:i + input.delay < input.sessions.len() });
                }
                let account_holdings: Vec<_> = account.holdings.iter().map(|h| serde_json::json!({
                    "symbol":h.symbol, "shares":h.shares, "cost_basis":h.cost_basis,
                    "entry_date":h.entry_date.to_string(),
                })).collect();
                book.native_decisions.as_mut().unwrap().push(serde_json::json!({
                    "formation_date":day, "cash":cash, "total_value":nav, "holdings":account_holdings,
                    "result":diagnostic, "execution_in_window":i + input.delay < input.sessions.len(),
                }));
                if i + input.delay < input.sessions.len() { queued.insert(i + input.delay, orders); }
            } else if let Some(policy) = declared {
                let sequence = policy.targets.get(day).ok_or_else(invalid)?;
                let weights: BTreeMap<_,_> = sequence.iter().cloned().collect();
                if weights.len() != sequence.len() || input.targets.as_ref().and_then(|x| x.get(day)) != Some(&weights)
                    || sequence.iter().any(|(_,v)| !v.is_finite() || *v < 0.0)
                    || sequence.iter().map(|(_,v)| *v).sum::<f64>() > 1.0+1e-8 { return Err(invalid()); }
                let orders = if policy.rebalance.contains(day) {
                    declared_orders(&weights,quotes,&holdings,nav)?
                } else { Vec::new() };
                for (symbol,weight) in sequence {
                    book.native_targets.as_mut().unwrap().push(serde_json::json!({
                        "formation_date":day,"ts_code":symbol,"target_weight":weight}));
                }
                let mut portfolio_holdings = serde_json::Map::new();
                for (symbol,shares) in &holdings {
                    let close = quotes.get(*symbol).ok_or_else(invalid)?.close;
                    portfolio_holdings.insert((*symbol).to_owned(),serde_json::json!({
                        "shares":shares,"cost_basis":costs.get(*symbol).ok_or_else(invalid)?,
                        "entry_date":entries.get(*symbol).ok_or_else(invalid)?.to_string(),
                        "value":*shares as f64*close}));
                }
                let portfolio = serde_json::json!({"as_of_date":day,"cash":cash,"total_value":nav,
                    "holdings":portfolio_holdings,"cluster_assignments":{},
                    "metadata":{"initial_capital":input.initial_cash,"cash_source":"trade_history_ledger",
                                "ledger_scope":"trend_current_default_family_mix"}});
                let mut positions = serde_json::Map::new();
                for (symbol,weight) in sequence {
                    positions.insert(symbol.clone(),serde_json::json!({"target_weight":weight}));
                }
                let recorded_orders: Vec<_> = orders.iter().map(|order| {
                    let exit = weights.get(&order.symbol).copied().unwrap_or(0.0) == 0.0
                        && quantity(&holdings,&order.symbol) > 0;
                    serde_json::json!({"symbol":order.symbol,
                        "action":if order.side == Side::Buy {"buy"} else {"sell"},
                        "shares":order.shares,"reason":if exit {"target_exit"} else {"declared_rebalance"}})
                }).collect();
                let result = serde_json::json!({"orders":recorded_orders,
                    "target_portfolio":{"target_positions":positions},
                    "decision_model":"declared_close_target_policy","decision_date":day});
                book.decisions.as_mut().unwrap().push(CompleteDecision {formation_date:day,
                    portfolio_json:decision_json(&portfolio)?,result_json:decision_json(&result)?,
                    execution_in_window:i+input.delay < input.sessions.len()});
                book.native_decisions.as_mut().unwrap().push(serde_json::json!({"formation_date":day,
                    "cash":cash,"total_value":nav,"result":{"decision_mode":"declared_close_target_policy"},
                    "execution_in_window":i+input.delay < input.sessions.len()}));
                if i+input.delay < input.sessions.len() { queued.insert(i+input.delay,orders); }
            }
        }
        if native.is_none() && declared.is_none() && i + input.delay < input.sessions.len() {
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

fn response_orders(response: &Value) -> Result<Vec<Value>> {
    response["decision"]["orders"].as_array().ok_or_else(invalid)?.iter().map(|order| {
        let symbol = order["symbol"].as_str().ok_or_else(invalid)?;
        let action = order["action"].as_str().filter(|side| matches!(*side, "buy" | "sell")).ok_or_else(invalid)?;
        let shares = order["shares"].as_i64().filter(|&n| n > 0).ok_or_else(invalid)?;
        Ok(serde_json::json!({"symbol":symbol,"action":action,"shares":shares}))
    }).collect()
}

/// Engineering signal bridge. The callback sees the just-closed account only;
/// order formation cannot read subsequent account states from this interface.
pub(crate) fn decode_observed(raw: &[u8], digest: &str) -> Result<ObservedOrders> {
    if crate::wire::sha256(raw) != digest { return Err(Error::bad("trend_replay_input_digest_differs")); }
    let value = crate::wire::parse(raw)?;
    ObservedOrders::decode(if value["schema"] == "qr-trend-orders-v1" {
        if !crate::wire::fields(&value, &["schema", "account"]) { return Err(invalid()); }
        value["account"].clone()
    } else { value })
}

#[derive(Clone, Copy)]
pub(crate) struct FormationTrace<'a> {
    pub raw: &'a Value,
    pub grid: Option<&'a Value>,
}

impl<'a> FormationTrace<'a> {
    fn response(&self, day: &str, cutoff: &str) -> Result<std::borrow::Cow<'a,Value>> {
        use std::borrow::Cow;
        let Some(grid) = self.grid else {
            return self.raw.get(day).map(Cow::Borrowed).ok_or_else(invalid);
        };
        let entry = grid.get(day).filter(|_| day < cutoff);
        let mut symbols = Vec::new();
        let mut positions = serde_json::Map::new();
        if let Some(targets) = entry {
            for pair in targets.as_array().ok_or_else(invalid)? {
                let pair = pair.as_array().filter(|p|p.len()==2).ok_or_else(invalid)?;
                let symbol = pair[0].as_str().ok_or_else(invalid)?;
                if positions.insert(symbol.to_owned(),serde_json::json!({"target_weight":pair[1]})).is_some() {
                    return Err(invalid());
                }
                symbols.push(symbol);
            }
        }
        let orders = self.raw["orders"].get(day).cloned().unwrap_or_else(||serde_json::json!([]));
        Ok(Cow::Owned(serde_json::json!({"target_order":symbols, "decision":{"decision_date":day,
            "decision_model":"frozen_dynamic_etf_targets", "rebalance":entry.is_some(), "orders":orders,
            "target_portfolio":{"target_positions":positions}}})))
    }
}

impl ObservedOrders {
    pub(crate) fn observe_fills(&self, decide: &mut DecisionCallback<'_>) -> Result<Value> {
        let book = replay_with_records(&self.0,None,None,Some(decide),false)?;
        Ok(serde_json::json!({"fills":book.fills}))
    }

    pub(crate) fn form_grid(&self, grid: &BTreeMap<String,Vec<(String,f64)>>) -> Result<Value> {
        let cutoff = &self.0.sessions[self.0.sessions.len()-self.0.delay];
        let mut formed = BTreeMap::new();
        let book = self.observe_fills(&mut |portfolio| {
            let day = crate::wire::text(portfolio,"as_of_date");
            let targets = grid.get(day).filter(|_| day < cutoff.as_str());
            let mut orders = Vec::new();
            let mut target_order = Vec::new();
            let mut positions = serde_json::Map::new();
            if let Some(targets) = targets {
                let mut weights = BTreeMap::new();
                for (symbol,weight) in targets {
                    if weights.insert(symbol.clone(),*weight).is_some() { return Err(invalid()); }
                    target_order.push(symbol);
                    positions.insert(symbol.clone(),serde_json::json!({"target_weight":weight}));
                }
                let held: Holdings = portfolio["holdings"].as_object().ok_or_else(invalid)?.iter()
                    .map(|(code,row)| Ok((code.as_str(),row["shares"].as_i64().ok_or_else(invalid)?)))
                    .collect::<Result<_>>()?;
                let nav = portfolio["total_value"].as_f64().ok_or_else(invalid)?;
                if self.0.cash_target_marks.is_none() {
                    let quotes = self.0.quotes.get(day).ok_or_else(invalid)?;
                    for order in declared_orders(&weights,quotes,&held,nav)? {
                        let reason = if weights.get(&order.symbol).copied().unwrap_or(0.) == 0. {
                            "target_exit"
                        } else { "declared_rebalance" };
                        orders.push(serde_json::json!({"symbol":order.symbol,"action":order.side,
                            "shares":order.shares,"reason":reason}));
                    }
                }
            }
            if !orders.is_empty() { formed.insert(day.to_owned(),orders.clone()); }
            Ok(serde_json::json!({"target_order":target_order,"decision":{"decision_date":day,
                "decision_model":"frozen_dynamic_etf_targets","rebalance":targets.is_some(),"orders":orders,
                "target_portfolio":{"target_positions":positions}}}))
        })?;
        Ok(serde_json::json!({"book":book,"orders":formed}))
    }

    pub(crate) fn observe(&self, decide: &mut DecisionCallback<'_>) -> Result<Value> {
        let book = replay_with_callback(&self.0, None, None, Some(decide))?;
        serde_json::to_value(book).map_err(|_| invalid())
    }
}

/// The shared order worker selects this account contract by schema, regardless of lane.
pub(crate) struct ObservedOrders(Input);

impl ObservedOrders {
    pub(crate) fn engineering_vintage(&self) -> Option<&Value> {
        self.0.engineering_vintage.as_ref()
    }

    pub(crate) fn market_ref(&self) -> Option<&Value> { self.0.shared_market_ref.as_ref() }

    pub(crate) fn sessions(&self) -> &[String] { &self.0.sessions }

    pub(crate) fn engineering_trace(&self, targets: &BTreeMap<String,BTreeMap<String,f64>>,
        program: &str, source: &str) -> Result<Value> {
        // The retrospective source forms weights. Constant-price synthetic execution
        // keeps unresolved real opening and corporate-action evidence outside this contract.
        if !self.0.corporate_actions.is_empty() || self.0.quotes.values().flat_map(|r|r.values()).any(|q|
            q.close!=10. || q.open!=10. || q.pre_close!=10. || q.observed_open!=Some(10.)
            || q.up_limit!=Some(11.) || q.down_limit!=Some(9.) || q.opening_halt!=Some(false)
            || q.full_session_halt!=Some(false) || q.valuation_only) { return Err(invalid()); }
        let mut trace=serde_json::Map::new();
        let mut current=BTreeMap::new();
        replay_with_callback(&self.0,None,None,Some(&mut |portfolio| {
            let day=crate::wire::text(portfolio,"as_of_date");
            let mut orders=Vec::new();
            if let Some(weights)=targets.get(day) {
                current=weights.clone();
                let holdings=portfolio["holdings"].as_object().ok_or_else(invalid)?;
                let cash=portfolio["cash"].as_f64().ok_or_else(invalid)?;
                let nav=portfolio["total_value"].as_f64().ok_or_else(invalid)?;
                let symbols: BTreeSet<_>=weights.keys().chain(holdings.keys()).collect();
                let mut buys=Vec::new();
                for code in symbols {
                    let old=holdings.get(code).and_then(|r|r["shares"].as_i64()).unwrap_or(0);
                    let wanted=board_lots(weights.get(code).copied().unwrap_or(0.)*nav/10.);
                    if old>wanted {
                        orders.push(serde_json::json!({"symbol":code,"action":"sell","shares":old-wanted}));
                    } else if wanted>old { buys.push((code,wanted-old)); }
                }
                let fits=|scale:f64| {
                    let mut debits:Vec<_>=buys.iter().filter_map(|(_,n)| {
                        let lots=((*n/100) as f64*scale).floor();
                        let value=lots*1100.;
                        (lots>0.).then_some(value+(value*0.0003).max(5.))
                    }).collect();
                    debits.sort_by(f64::total_cmp);
                    debits.iter().sum::<f64>()<=cash
                };
                let mut scale=1.;
                if !fits(scale) {
                    let (mut lo,mut hi)=(0.,1.);
                    for _ in 0..54 { let mid=(lo+hi)/2.; if fits(mid){lo=mid;}else{hi=mid;} }
                    scale=lo;
                }
                for (code,n) in buys {
                    let shares=((n/100) as f64*scale).floor() as i64*100;
                    if shares>0 { orders.push(serde_json::json!({"symbol":code,"action":"buy","shares":shares})); }
                }
            }
            let positions:BTreeMap<_,_>=current.iter().map(|(c,w)|(c,serde_json::json!({"target_weight":w}))).collect();
            let response=serde_json::json!({"target_order":current.keys().collect::<Vec<_>>(),"decision":{
                "decision_date":day,"decision_model":"engineering_etf_provider_vintage_v1",
                "program_sha256":program,"source_sha256":source,"historical_pit_qualified":false,
                "target_portfolio":{"target_positions":positions},"orders":orders}});
            trace.insert(day.to_owned(),response.clone());
            Ok(response)
        }))?;
        Ok(Value::Object(trace))
    }
    pub(crate) fn last_session(&self) -> Option<&str> {
        self.0.sessions.last().map(String::as_str)
    }

    pub(crate) fn decode(value: Value) -> Result<Self> {
        Self::checked(serde_json::from_value(value).map_err(|_| invalid())?)
    }

    fn checked(input: Input) -> Result<Self> {
        if input.schema != "qr-trend-v2-close-targets-v1" || input.opening_policy != Some(OpeningPolicy::Observed)
            || input.targets.as_ref().is_none_or(|targets| !targets.is_empty()) || input.initial_cash != 100_000.0 {
            return Err(invalid());
        }
        validate(&input)?;
        Ok(Self(input))
    }

    pub(crate) fn scenario(&self) -> &'static str {
        match (self.0.delay, self.0.slippage_bps) {
            (1, 25.0) => "normal", (1, 50.0) => "cost", (2, 25.0) => "delay", _ => unreachable!(),
        }
    }

    pub(crate) fn delay(&self) -> usize { self.0.delay }

    pub(crate) fn slippage_bps(&self) -> f64 { self.0.slippage_bps }

    fn submitted(&self, orders: &[crate::strategy_order::StrategyOrder]) -> Result<BTreeMap<&str, Vec<Value>>> {
        use crate::strategy_order::OrderSide;
        let mut grouped = BTreeMap::<_, Vec<Value>>::new();
        let mut seen = BTreeSet::new();
        for order in orders {
            let execution = self.0.sessions.binary_search(&order.trade_date).map_err(|_| invalid())?;
            let formed = execution.checked_sub(self.0.delay).ok_or_else(invalid)?;
            let day = self.0.sessions[formed].as_str();
            let side = if order.side == OrderSide::Buy { "buy" } else { "sell" };
            if order.price.limit().is_some() || order.quantity <= 0
                || self.0.carriers.as_ref().is_some_and(|scope| !scope.contains(&order.ts_code))
                || !self.0.quotes[day].contains_key(&order.ts_code)
                || !self.0.quotes[&order.trade_date].contains_key(&order.ts_code)
                || !seen.insert((execution, &order.ts_code, side)) {
                return Err(invalid());
            }
            grouped.entry(day).or_default().push(serde_json::json!({"symbol":order.ts_code,"action":side,"shares":order.quantity}));
        }
        Ok(grouped)
    }

    pub(crate) fn validate_orders(&self, orders: &[crate::strategy_order::StrategyOrder]) -> Result<()> {
        self.submitted(orders).map(|_| ())
    }

    pub(crate) fn validate_formation(&self, orders: &[crate::strategy_order::StrategyOrder],
        formation: FormationTrace<'_>) -> Result<()> {
        let sessions = &self.0.sessions;
        if let Some(grid) = formation.grid {
            let is_date = |day: &String| sessions[..sessions.len()-1].binary_search(day).is_ok();
            if !crate::wire::fields(formation.raw,&["grid_role","orders"])
                || !grid.as_object().is_some_and(|m| m.keys().all(is_date))
                || !formation.raw["orders"].as_object().is_some_and(|m| m.keys().all(is_date)) { return Err(invalid()); }
        } else if !formation.raw.as_object().is_some_and(|days| days.len()==sessions.len()-1) {
            return Err(invalid());
        }
        let mut submitted = self.submitted(orders)?;
        for (i,day) in sessions.iter().take(sessions.len()-1).enumerate() {
            let formed = if formation.grid.is_some() {
                let rows = formation.raw["orders"].get(day).cloned().unwrap_or_else(||serde_json::json!([]));
                response_orders(&serde_json::json!({"decision":{"orders":rows}}))?
            } else {
                let response = formation.raw.get(day).ok_or_else(invalid)?;
                if !crate::wire::fields(response, &["decision", "target_order"]) { return Err(invalid()); }
                response_orders(response)?
            };
            if i + self.0.delay < self.0.sessions.len() && formed != submitted.remove(day.as_str()).unwrap_or_default() {
                return Err(Error::bad("trend_formation_orders_differ"));
            }
        }
        if !submitted.is_empty() { return Err(invalid()); }
        Ok(())
    }

    pub(crate) fn replay_orders(&self, orders: &[crate::strategy_order::StrategyOrder], formation: Option<FormationTrace<'_>>) -> Result<Value> {
        self.replay_orders_checked(orders, formation, None)
    }

    pub(crate) fn replay_orders_checked(&self, orders: &[crate::strategy_order::StrategyOrder],
        formation: Option<FormationTrace<'_>>, state: Option<&Value>) -> Result<Value> {
        if state.is_some_and(|s|s.as_object().is_none_or(|days|days.len()+1 != self.0.sessions.len())) {
            return Err(Error::bad("trend_order_feedback_clock_differs"));
        }
        let mut submitted = self.submitted(orders)?;
        let book = replay_with_callback(&self.0, None, None, Some(&mut |portfolio| {
            let day = crate::wire::text(portfolio, "as_of_date");
            if let Some(state) = state {
                if state[day] != crate::wire::hash(portfolio)? {return Err(Error::bad("trend_order_feedback_state_differs"));}
            }
            if let Some(trace) = formation { return Ok(trace.response(day,&self.0.sessions[self.0.sessions.len()-self.0.delay])?.into_owned()); }
            Ok(serde_json::json!({"target_order":[],"decision":{"decision_date":day,
                "decision_model":"submitted_orders","target_portfolio":{"target_positions":{}},
                "orders":submitted.remove(day).unwrap_or_default()}}))
        }))?;
        serde_json::to_value(book).map_err(|_| invalid())
    }

    pub(crate) fn audit_orders(&self, orders: &[crate::strategy_order::StrategyOrder], book: &Value,
        cohort: &str, formation: Option<FormationTrace<'_>>) -> Result<Value> {
        if let Some(trace) = formation { self.validate_formation(orders, trace)?; }
        let mut submitted = self.submitted(orders)?;
        let mut targets = book["native_targets"].as_array().ok_or_else(invalid)?.iter();
        for row in book["decisions"].as_array().ok_or_else(invalid)? {
            let day = crate::wire::text(row, "formation_date");
            let actual = crate::wire::parse(crate::wire::text(row, "result_json").as_bytes())?;
            let expected_orders = submitted.remove(day).unwrap_or_default();
            if let Some(trace) = formation {
                let frozen = trace.response(day,&self.0.sessions[self.0.sessions.len()-self.0.delay])?;
                if actual != frozen["decision"] { return Err(Error::bad("trend_formation_decision_differs")); }
                for key in frozen["target_order"].as_array().ok_or_else(invalid)? {
                    let row = targets.next().ok_or_else(invalid)?;
                    if row["formation_date"] != day || row["ts_code"] != *key { return Err(invalid()); }
                }
                continue;
            }
            let expected = serde_json::json!({"decision_date":day,"decision_model":"submitted_orders",
                "target_portfolio":{"target_positions":{}},"orders":expected_orders});
            if actual != expected { return Err(Error::bad("trend_submitted_orders_differ")); }
        }
        if !submitted.is_empty() || targets.next().is_some() { return Err(Error::bad("trend_submitted_orders_differ")); }
        let source = trend_signal_source::SourceProjection {
            sessions: self.0.sessions.clone(), series: Vec::new(),
            quotes: BTreeMap::new(),
            events: Value::Array(self.0.corporate_actions.iter().map(|event| match event {
                Action::Split { symbol, ex_date, basis } => serde_json::json!({"kind":"split","symbol":symbol,
                    "ex_date":ex_date,"share_ratio":basis.ratio,"rounding":basis.rounding}),
                Action::CashDividend { symbol, ex_date, record_date, pay_date, cash_per_share, entitlement_basis } =>
                    serde_json::json!({"kind":"cash_dividend","symbol":symbol,"ex_date":ex_date,"record_date":record_date,
                      "pay_date":pay_date,"cash_per_share":cash_per_share,"entitlement_basis":entitlement_basis.as_ref()
                        .map(|basis|serde_json::json!({"status":"confirmed","effective_date":ex_date,
                            "ratio":basis.ratio,"rounding":basis.rounding}))}),
            }).collect()),
        };
        audit::audit_observed(book, &source, &self.0, cohort, self.scenario())
    }
}

pub fn from_frozen_input(raw: &[u8], digest: &str) -> Result<Value> {
    if !crate::wire::digest(digest) || crate::wire::sha256(raw) != digest {
        return Err(Error::bad("trend_replay_input_digest_differs"));
    }
    let mut input: Input = serde_json::from_value(crate::wire::parse(raw)?).map_err(|_| invalid())?;
    let native = if input.schema == "qr-trend-v2-native-engineering-v1" {
        Some(load_native(&mut input)?)
    } else { None };
    let borrowed = native.as_ref().map(|(market, role)| (market.as_slice(), *role, None));
    let book = replay(&input, borrowed, None)?;
    serde_json::to_value(book).map_err(|_| invalid())
}

/// Internal adapter for a separately source-verified, 20-session declared
/// policy. A public service entry must construct this from pinned sources and
/// native signal formation, never from a caller's saved historical orders.
pub(crate) fn from_declared_policy(input: Value, policy: DeclaredPolicy) -> Result<Value> {
    let input: Input = serde_json::from_value(input).map_err(|_| invalid())?;
    let (delay,bps) = match policy.scenario.as_str() {
        "normal" => (1,5.0), "cost" => (1,10.0), "delay" => (2,5.0),
        _ => return Err(Error::bad("unsupported_trend_native_scenario")),
    };
    if input.schema != "qr-trend-v2-close-targets-v1" || input.initial_cash != 100_000.0
        || input.delay != delay || input.slippage_bps != bps || input.native_source.is_some()
        || input.orders.is_some() || input.targets.is_none() || input.sessions.len() < 2
        || policy.targets.len() != input.sessions.len() { return Err(invalid()); }
    let expected: BTreeSet<_> = input.sessions.iter().take(input.sessions.len()-1).step_by(20).cloned().collect();
    if policy.rebalance != expected || input.sessions.iter().any(|day| !policy.targets.contains_key(day)) {
        return Err(invalid());
    }
    let book = replay(&input,None,Some(&policy))?;
    serde_json::to_value(book).map_err(|_| invalid())
}

/// Synthetic-only injection to exercise the account loop independently of
/// filesystem/network fixtures. Not compiled into a non-test executable.
#[cfg(test)]
pub(crate) fn from_test_fixture(raw: &[u8], market: Vec<trend_signal_formation::ObservedSeries>) -> Result<Value> {
    let input: Input = serde_json::from_value(crate::wire::parse(raw)?).map_err(|_| invalid())?;
    let role = native_role(input.native_source.as_ref().ok_or_else(invalid)?)?;
    let book = replay(&input, Some((market.as_slice(), role, None)), None)?;
    serde_json::to_value(book).map_err(|_| invalid())
}

#[cfg(test)]
pub(crate) fn from_test_cached_fixture(raw: &[u8], market: Vec<trend_signal_formation::ObservedSeries>) -> Result<Value> {
    let input: Input = serde_json::from_value(crate::wire::parse(raw)?).map_err(|_| invalid())?;
    let role = native_role(input.native_source.as_ref().ok_or_else(invalid)?)?;
    let mut cache = Vec::new();
    for day in input.sessions.iter().take(input.sessions.len().saturating_sub(1)) {
        let day = NaiveDate::parse_from_str(day,"%Y-%m-%d").map_err(|_| invalid())?;
        cache.push(trend_signal_formation::prepare_day(&market,day)
            .and_then(trend_signal_formation::FormationDay::compact_for_accounts)
            .map_err(|_| invalid())?);
    }
    let book = replay(&input, Some((market.as_slice(), role, Some(&cache))), None)?;
    serde_json::to_value(book).map_err(|_| invalid())
}

#[cfg(test)]
mod tests {
    use super::*;

    use serde_json::json;

    fn dividend(rate: f64, pay: &str) -> Value {
        json!({"kind":"cash_dividend","symbol":"A","record_date":"2024-01-04",
            "ex_date":"2024-01-05","pay_date":pay,"cash_per_share":rate})
    }

    fn dividend_account(actions: Value) -> Value {
        let quote = |price: f64| json!({"open":price,"close":price,"pre_close":price,
            "high":price,"low":price,"volume":10000,"up_limit":11,"down_limit":9,
            "valuation_only":false,"observed_open":price,"opening_halt":false,"full_session_halt":false});
        json!({"schema":"qr-trend-v2-close-targets-v1","opening_policy":"trend_observed_open_v1",
            "corporate_actions":actions,"initial_cash":100000,"delay":1,"slippage_bps":25,"targets":{},
            "sessions":["2024-01-03","2024-01-04","2024-01-05","2024-01-08","2024-01-09"],
            "quotes":{"2024-01-03":{"A":quote(10.0)},"2024-01-04":{"A":quote(10.0)},
                "2024-01-05":{"A":quote(9.5)},"2024-01-08":{"A":quote(9.5)},"2024-01-09":{"A":quote(9.5)}}})
    }

    fn audit_dividend_payment(actions: Value) {
        let input = ObservedOrders::decode(dividend_account(actions)).unwrap();
        let orders: Vec<crate::strategy_order::StrategyOrder> = serde_json::from_value(json!([{
            "trade_date":"2024-01-04","ts_code":"A","side":"buy","quantity":5000,"price":{"rule":"market_open"}
        }])).unwrap();
        let mut book = input.replay_orders(&orders,None).unwrap();
        let daily = &book["daily_account"];
        assert_eq!(daily[2]["receivables"],2500.0);
        assert_eq!(daily[3]["settlement_cashflow"],2500.0);
        assert_eq!(daily[3]["receivables"],0.0);
        assert!((daily[3]["cash_after"].as_f64().unwrap() - 52359.9625).abs() < 1e-8);
        assert_eq!(daily[3]["reported_nav"],daily[2]["reported_nav"]);
        assert_eq!(daily[4]["settlement_cashflow"],0.0);
        assert!(input.audit_orders(&orders,&book,"cash_start_2024",None).is_ok());
        book["daily_account"][3]["settlement_cashflow"] = json!(0.0);
        assert!(input.audit_orders(&orders,&book,"cash_start_2024",None).is_err());
    }

    fn split(day: &str, ratio: &str) -> Value {
        json!({"kind":"split","symbol":"A","ex_date":day,
            "basis":{"ratio":ratio,"rounding":"floor_integer"}})
    }

    #[test]
    fn simultaneous_buys_share_actual_sale_proceeds_without_code_priority() {
        let mut account=dividend_account(json!([]));
        account["opening_buy_allocation"]=json!("proportional_lots_after_sales_v1");
        for rows in account["quotes"].as_object_mut().unwrap().values_mut() {
            rows["B"]=rows["A"].clone();
            rows["Z"]=rows["A"].clone();
        }
        let order=|day:&str,code:&str,side:&str,units:i64| json!({"trade_date":day,"ts_code":code,
            "side":side,"quantity":units,"price":{"rule":"market_open"}});
        let orders=serde_json::from_value::<Vec<crate::strategy_order::StrategyOrder>>(json!([
            order("2024-01-04","Z","buy",9900), order("2024-01-05","Z","sell",9900),
            order("2024-01-05","B","buy",5500), order("2024-01-05","A","buy",5500)])).unwrap();
        let input=ObservedOrders::decode(account).unwrap();
        let mut book=input.replay_orders(&orders,None).unwrap();
        let fills=book["fills"].as_array().unwrap();
        assert_eq!(fills[1]["fill_quantity"],-9900);
        let a=fills[2]["fill_quantity"].as_i64().unwrap();
        assert_eq!(fills[3]["fill_quantity"],a);
        assert!(a>=4900 && a<5500);
        assert!(input.audit_orders(&orders,&book,"cash_start_2024",None).is_ok());
        book["fills"][2]["fill_quantity"]=json!(a+100);
        assert!(input.audit_orders(&orders,&book,"cash_start_2024",None).is_err());
    }

    #[test]
    fn ambiguous_same_session_splits_are_rejected_before_replay() {
        let first = split("2024-01-05","1.5");
        assert!(ObservedOrders::decode(dividend_account(json!([first]))).is_ok());
        assert!(ObservedOrders::decode(dividend_account(json!([first,split("2024-01-05","2")]))).is_err());
    }

    #[test]
    fn a_split_inside_the_window_requires_an_effective_session() {
        for day in ["2024-01-02","2024-01-05","2024-01-10"] {
            assert!(ObservedOrders::decode(dividend_account(json!([split(day,"2")]))).is_ok());
        }
        assert!(ObservedOrders::decode(dividend_account(json!([split("2024-01-06","2")]))).is_err());
    }

    #[test]
    fn dividends_require_record_and_ex_sessions_but_allow_weekend_payment() {
        let mut event = dividend(0.5,"2024-01-07");
        assert!(ObservedOrders::decode(dividend_account(json!([event]))).is_ok());
        event["ex_date"] = json!("2024-01-06");
        assert!(ObservedOrders::decode(dividend_account(json!([event]))).is_err());
        event["ex_date"] = json!("2024-01-08");
        event["pay_date"] = json!("2024-01-09");
        event["record_date"] = json!("2024-01-07");
        assert!(ObservedOrders::decode(dividend_account(json!([event]))).is_err());
    }

    #[test]
    fn weekend_dividend_becomes_cash_at_the_next_open() {
        audit_dividend_payment(json!([dividend(0.5,"2024-01-06")]));
    }

    #[test]
    fn dividends_with_one_ex_date_preserve_each_entitlement_in_any_order() {
        for rates in [[0.1,0.4],[0.4,0.1]] {
            audit_dividend_payment(json!(rates.map(|rate| dividend(rate,"2024-01-08"))));
        }
    }

    #[test]
    fn duplicate_dividend_and_ex_date_purchases_cannot_create_entitlements() {
        let mut event = dividend(0.5,"2024-01-08");
        assert!(ObservedOrders::decode(dividend_account(json!([event,event]))).is_err());
        event["record_date"] = json!("2024-01-05");
        assert!(ObservedOrders::decode(dividend_account(json!([event]))).is_err());
    }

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
