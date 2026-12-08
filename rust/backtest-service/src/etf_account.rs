//! Replays the historical ETFResearch cash-entitlement account from frozen inputs.
//! Quote gaps are null, and source declarations contain the fields used in replay.
use chrono::NaiveDate;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Debug)]
pub struct ReplayError(String);

impl std::fmt::Display for ReplayError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(&self.0)
    }
}

impl std::error::Error for ReplayError {}

type Result<T> = std::result::Result<T, ReplayError>;

pub(crate) fn invalid(message: impl Into<String>) -> ReplayError {
    ReplayError(message.into())
}

#[derive(Clone, Copy, Default, Deserialize, Serialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum OpeningClock {
    #[default]
    LegacyV1,
    PreOpenV2,
}

impl OpeningClock {
    pub fn legacy(&self) -> bool { *self == Self::LegacyV1 }
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Input {
    #[serde(default, skip_serializing_if = "OpeningClock::legacy")]
    pub opening_clock: OpeningClock,
    pub sessions: Vec<String>,
    pub codes: Vec<String>,
    /// Target and quote cells use the declared session and symbol order.
    #[serde(default)]
    pub targets: Vec<Vec<f64>>,
    pub quotes: Vec<Vec<Quote>>,
    #[serde(default)]
    pub target_event_dates: Vec<String>,
    pub dividends: Vec<Dividend>,
    #[serde(default)]
    pub split_events: Vec<Split>,
    #[serde(default)]
    pub dividend_share_actions: BTreeMap<String, DividendBasis>,
    pub cost_bps: u16,
    pub item_id: String,
    pub initial_cash: f64,
    #[serde(default)]
    pub execution_lag: usize,
    #[serde(default = "enabled")]
    pub allow_decimal_share_actions: bool,
    pub execution_policy: Option<ExecutionPolicy>,
    pub session: Option<Session>,
}

fn enabled() -> bool {
    true
}

#[derive(Clone, Copy, Default, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Quote {
    pub open: Option<f64>,
    pub close: Option<f64>,
    pub pre_close: Option<f64>,
    pub volume: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub high: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub low: Option<f64>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Session {
    pub clock: Clock,
    pub marks: Vec<Vec<SessionMark>>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Clock {
    FirstTradablePrint,
    #[serde(rename = "scheduled_0930")]
    Scheduled0930,
}

impl Clock {
    fn name(&self) -> &'static str {
        match self {
            Self::FirstTradablePrint => "first_tradable_print",
            Self::Scheduled0930 => "scheduled_0930",
        }
    }
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SessionMark {
    pub eligible: bool,
    pub valuation_open: Option<f64>,
    pub valuation_close: Option<f64>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Dividend {
    pub event_id: String,
    pub ts_code: String,
    pub record_date: String,
    pub ex_date: String,
    pub pay_date: String,
    pub cash_per_share: f64,
    pub status: String,
    pub action_type: String,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Split {
    pub event_id: String,
    pub ts_code: String,
    pub record_date: String,
    pub effective_date: String,
    pub known_date: String,
    pub status: String,
    pub source_uri: String,
    pub source_sha256: String,
    pub ratio: ShareRatio,
    pub rounding: Option<Rounding>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct DividendBasis {
    pub ts_code: String,
    pub record_date: String,
    pub ratio: ShareRatio,
    pub rounding: Option<Rounding>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(untagged)]
pub enum ShareRatio {
    Integer(i64),
    Decimal(String),
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Rounding {
    CeilingInteger,
    CeilingIntegerAfterDecimalMultiplication,
    FloorInteger,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(default, deny_unknown_fields)]
pub struct ExecutionPolicy {
    pub enabled: Option<bool>,
    pub min_notional: f64,
    pub reversal_lookback_days: i64,
    pub reversal_notional: f64,
    pub deferred_accumulation_enabled: bool,
    pub deferred_accumulation_days: i64,
    pub commission_rate: f64,
    pub min_fee: f64,
    pub forced_exit_reason_tokens: Vec<String>,
}

impl Default for ExecutionPolicy {
    fn default() -> Self {
        Self {
            enabled: None,
            min_notional: 500.0,
            reversal_lookback_days: 3,
            reversal_notional: 2000.0,
            deferred_accumulation_enabled: true,
            deferred_accumulation_days: 5,
            commission_rate: 0.0003,
            min_fee: 5.0,
            forced_exit_reason_tokens: [
                "risk",
                "stop",
                "circuit",
                "force",
                "forced",
                "trend reversal",
                "strategy sell signal",
                "target_out",
                "exit",
            ]
            .map(str::to_owned)
            .to_vec(),
        }
    }
}

#[derive(Clone, Copy, Serialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(rename_all = "snake_case")]
pub enum Side {
    Sell,
    Buy,
}

/// The ETF account's view of a standard opening order. Orders on each date
/// execute in input order. Positive quantities buy and negative quantities sell.
#[derive(Clone, Copy)]
pub struct OrderRequest<'a> {
    pub trade_date: &'a str,
    pub ts_code: &'a str,
    pub quantity: i64,
    pub limit_price: Option<f64>,
}

#[derive(Clone, Copy)]
struct ScheduledOrder {
    code: usize,
    quantity: i64,
    limit_price: Option<f64>,
}

#[derive(Clone, Copy, Serialize)]
struct Identity<'a> {
    item_id: &'a str,
    cost_bps: u16,
    window_id: &'static str,
}

#[derive(Serialize)]
pub struct DailyEquity<'a> {
    trade_date: &'a str,
    #[serde(flatten)]
    identity: Identity<'a>,
    nav_cny: f64,
    nav: f64,
    daily_return: f64,
    turnover: f64,
    commission_cny: f64,
    cash_cny: f64,
    cash_weight: f64,
    position_count: usize,
    receivable_cny: f64,
    open_nav_cny: f64,
    cash_available_at_open_cny: f64,
}

#[derive(Serialize)]
pub struct Order<'a> {
    trade_date: &'a str,
    signal_date: Option<&'a str>,
    #[serde(flatten)]
    identity: Identity<'a>,
    ts_code: &'a str,
    side: Side,
    requested_shares: i64,
    filled_shares: i64,
    execution_price: Option<f64>,
    reason: &'static str,
    commission_cny: f64,
    cash_after: f64,
}

#[derive(Serialize)]
pub struct Holding<'a> {
    trade_date: &'a str,
    #[serde(flatten)]
    identity: Identity<'a>,
    ts_code: &'a str,
    shares: i64,
    market_value_cny: f64,
    weight: f64,
}

#[derive(Serialize)]
pub struct CorporateAction<'a> {
    trade_date: &'a str,
    posting_session: &'a str,
    #[serde(flatten)]
    identity: Identity<'a>,
    event_id: &'a str,
    ts_code: &'a str,
    phase: &'static str,
    entitled_shares: i64,
    #[serde(flatten)]
    split: Option<SplitColumns<'a>>,
    cash_per_share: f64,
    entitlement_cny: f64,
    cash_after: f64,
    receivable_after: f64,
}

#[derive(Default, Serialize)]
struct SplitColumns<'a> {
    shares_before: Option<i64>,
    shares_after: Option<i64>,
    shares_delta: Option<i64>,
    split_ratio: Option<&'a ShareRatio>,
}

#[derive(Serialize)]
pub struct Entitlement<'a> {
    #[serde(flatten)]
    dividend: &'a Dividend,
    entitled_shares: i64,
    entitlement_cny: f64,
    recognized: bool,
    paid: bool,
}

#[derive(Serialize)]
pub struct Book<'a> {
    pub daily_equity: Vec<DailyEquity<'a>>,
    pub order_ledger: Vec<Order<'a>>,
    pub holding_ledger: Vec<Holding<'a>>,
    pub corporate_action_ledger: Vec<CorporateAction<'a>>,
    pub dividend_entitlements: Vec<Entitlement<'a>>,
    pub branch_counts: BTreeMap<&'static str, usize>,
    pub account_version: &'static str,
    pub execution_policy: ExecutionPolicy,
    pub execution_lag: usize,
    pub cost_contract: &'static str,
    pub target_event_dates: &'a [String],
    pub unexecuted_terminal_event: bool,
}

fn valid_date(date: &str) -> bool {
    date.len() == 10
        && NaiveDate::parse_from_str(date, "%Y-%m-%d")
            .is_ok_and(|parsed| parsed.format("%Y-%m-%d").to_string() == date)
}

fn positive(value: f64) -> bool {
    value.is_finite() && value > 0.0
}

fn close_to_raw(mark: Option<f64>, raw: Option<f64>) -> bool {
    match (mark, raw) {
        (Some(mark), Some(raw)) => {
            mark == raw
                || (mark.is_finite()
                    && raw.is_finite()
                    && (mark - raw).abs() <= 1e-8 + 1e-5 * raw.abs())
        }
        (None, None) => true,
        _ => false,
    }
}

impl Quote {
    fn tradable(self, eligible: bool) -> bool {
        eligible && self.open.is_some_and(positive) && self.volume.is_some_and(positive)
    }

    fn ratio(self) -> f64 {
        match (self.open, self.pre_close) {
            (Some(open), Some(previous)) if positive(previous) => open / previous,
            _ => f64::NAN,
        }
    }
}

impl Input {
    fn quote(&self, day: usize, code: usize) -> (Quote, bool) {
        let mut quote = self.quotes[day][code];
        let mut eligible = true;
        if let Some(session) = &self.session {
            let mark = session.marks[day][code];
            eligible = mark.eligible;
            if self.opening_clock.legacy() { quote.open = mark.valuation_open; }
            quote.close = mark.valuation_close;
            if self.opening_clock.legacy() && !eligible && quote.pre_close.is_none() {
                quote.pre_close = mark.valuation_open;
            }
        }
        (quote, eligible)
    }

    fn has_formation(&self) -> bool {
        !self.targets.is_empty() || !self.target_event_dates.is_empty() || self.execution_lag != 0
    }

    fn validate_axes(&self, explicit: bool) -> Result<Vec<bool>> {
        if !self.opening_clock.legacy() && self.has_formation() && self.execution_lag == 0 {
            return Err(invalid("Pre-open ETF targets require a prior formation session"));
        }
        let n_days = self.sessions.len();
        let n_codes = self.codes.len();
        if !positive(self.initial_cash) || self.execution_lag > 2 {
            return Err(invalid(
                "ETF cash and execution lag must match the historical contract",
            ));
        }
        if explicit && self.cost_bps >= 10_000 {
            return Err(invalid("ETF order costs require a whole basis-point rate of 0 to 9999"));
        }
        if n_days == 0
            || self.sessions.iter().any(|day| !valid_date(day))
            || self.sessions.windows(2).any(|pair| pair[0] >= pair[1])
        {
            return Err(invalid(
                "ETF sessions must be unique, ordered calendar dates",
            ));
        }
        let codes: BTreeSet<_> = self.codes.iter().collect();
        if codes.len() != n_codes || codes.iter().any(|code| code.is_empty()) {
            return Err(invalid(
                "ETF universe must contain unique, nonempty symbols",
            ));
        }
        if self.quotes.len() != n_days || self.quotes.iter().any(|row| row.len() != n_codes)
        {
            return Err(invalid("ETF quote axes differ from its sessions and universe"));
        }
        if let Some(session) = &self.session {
            if session.marks.len() != n_days || session.marks.iter().any(|row| row.len() != n_codes)
            {
                return Err(invalid(
                    "ETF session marks must have the same axes as raw quotes",
                ));
            }
            for (day, row) in session.marks.iter().enumerate() {
                for (code, mark) in row.iter().enumerate() {
                    let raw = self.quotes[day][code];
                    if (mark.eligible && !close_to_raw(mark.valuation_open, raw.open))
                        || (raw.close.is_some() && !close_to_raw(mark.valuation_close, raw.close))
                    {
                        return Err(invalid(format!(
                            "ETF {} session changes an observed price: {}/{}",
                            session.clock.name(),
                            self.sessions[day],
                            self.codes[code]
                        )));
                    }
                }
            }
        }
        let mut events = vec![false; n_days];
        if explicit && !self.has_formation() {
            return Ok(events);
        }
        if self.targets.len() != n_days || self.targets.iter().any(|row| row.len() != n_codes) {
            return Err(invalid("ETF target axes differ from its sessions and universe"));
        }
        if self
            .target_event_dates
            .windows(2)
            .any(|pair| pair[0] >= pair[1])
        {
            return Err(invalid("ETF target event dates must be unique and ordered"));
        }
        for day in &self.target_event_dates {
            let index = self
                .sessions
                .binary_search(day)
                .map_err(|_| invalid(format!("ETF target event outside its calendar: {day}")))?;
            events[index] = true;
        }
        for (day, weights) in self.targets.iter().enumerate() {
            if weights
                .iter()
                .any(|weight| !weight.is_finite() || *weight < 0.0)
                || weights.iter().sum::<f64>() > 1.0 + 1e-12
            {
                return Err(invalid(format!(
                    "ETF target must be finite, long-only and unlevered: {}",
                    self.sessions[day]
                )));
            }
            if !events[day] {
                let changed = if day == 0 {
                    weights.iter().any(|value| *value != 0.0)
                } else {
                    *weights != self.targets[day - 1]
                };
                if changed {
                    return Err(invalid(format!(
                        "ETF target changed outside a declared event: {}",
                        self.sessions[day]
                    )));
                }
            }
        }
        Ok(events)
    }
}

fn index_orders(
    input: &Input,
    events: &[bool],
    orders: &[OrderRequest<'_>],
) -> Result<Vec<Vec<ScheduledOrder>>> {
    let codes: BTreeMap<_, _> = input.codes.iter().map(String::as_str).zip(0..).collect();
    let mut scheduled = vec![Vec::new(); input.sessions.len()];
    for order in orders {
        let day = input.sessions.binary_search_by(|date| date.as_str().cmp(order.trade_date))
            .map_err(|_| invalid(format!("ETF order outside funded sessions: {}", order.trade_date)))?;
        let code = *codes.get(order.ts_code)
            .ok_or_else(|| invalid(format!("Unknown ETF order symbol: {}", order.ts_code)))?;
        if matches!(order.quantity, 0 | i64::MIN)
            || order.limit_price.is_some_and(|price| !positive(price))
            || input.has_formation() && !day.checked_sub(input.execution_lag).is_some_and(|i| events[i])
        {
            return Err(invalid(format!("Invalid ETF order: {}/{}", order.trade_date, order.ts_code)));
        }
        scheduled[day].push(ScheduledOrder { code, quantity: order.quantity, limit_price: order.limit_price });
    }
    Ok(scheduled)
}

#[derive(Clone, Copy)]
struct Multiplier {
    numerator: i128,
    denominator: i128,
    ceiling: bool,
}

impl ShareRatio {
    fn multiplier(&self, rounding: Option<Rounding>, allow_decimal: bool) -> Result<Multiplier> {
        if let Self::Integer(value) = self {
            if *value >= 2 {
                return Ok(Multiplier {
                    numerator: i128::from(*value),
                    denominator: 1,
                    ceiling: false,
                });
            }
        }
        let (Self::Decimal(value), Some(rounding), true) = (self, rounding, allow_decimal) else {
            return Err(invalid(
                "ETF noninteger share ratio requires a declared decimal rounding rule",
            ));
        };
        // Source ratios are finite decimal strings. Reject values that lie outside the
        // checked representation without rounding them to a binary float.
        let value = value.trim();
        let unsupported = || {
            invalid(format!(
                "ETF share ratio is outside its supported decimal representation: {value}"
            ))
        };
        let (significand, exponent) = value.split_once(['e', 'E']).unwrap_or((value, "0"));
        let (whole, fraction) = significand.split_once('.').unwrap_or((significand, ""));
        let as_digits = format!("{}{fraction}", whole.strip_prefix('+').unwrap_or(whole));
        if as_digits.is_empty() || !as_digits.bytes().all(|digit| digit.is_ascii_digit()) {
            return Err(unsupported());
        }
        let mut numerator = as_digits.parse::<i128>().map_err(|_| unsupported())?;
        let exponent = exponent.parse::<i32>().map_err(|_| unsupported())?;
        let scale = i32::try_from(fraction.len())
            .map_err(|_| unsupported())?
            .checked_sub(exponent)
            .ok_or_else(unsupported)?;
        let factor = 10_i128
            .checked_pow(scale.unsigned_abs())
            .ok_or_else(unsupported)?;
        let denominator = if scale < 0 {
            numerator = numerator.checked_mul(factor).ok_or_else(unsupported)?;
            1
        } else {
            factor
        };
        if numerator <= 0 || numerator == denominator {
            return Err(invalid(
                "ETF decimal share ratio must be positive and different from one",
            ));
        }
        Ok(Multiplier {
            numerator,
            denominator,
            ceiling: !matches!(rounding, Rounding::FloorInteger),
        })
    }
}

impl Multiplier {
    fn apply(self, shares: i64) -> Result<i64> {
        let overflow = || invalid("ETF share action exceeds its checked integer or decimal range");
        let mut product = i128::from(shares)
            .checked_mul(self.numerator)
            .ok_or_else(overflow)?;
        // Python Decimal multiplies at context precision 28 with half-even rounding,
        // then applies the declared ceiling or floor to the rounded product.
        let extra_digits = product
            .checked_ilog10()
            .map_or(0, |power| (power + 1).saturating_sub(28));
        if extra_digits > 0 && self.denominator != 1 {
            let unit = 10_i128.pow(extra_digits);
            let (kept, remainder) = (product / unit, product % unit);
            let rounded =
                kept + i128::from(remainder > unit / 2 || (remainder == unit / 2 && kept % 2 != 0));
            product = rounded.checked_mul(unit).ok_or_else(overflow)?;
        }
        let shares = product / self.denominator
            + i128::from(self.ceiling && product % self.denominator != 0);
        i64::try_from(shares).map_err(|_| overflow())
    }
}

#[derive(Clone, Copy)]
enum PreOpenDividend {
    Recognize(usize),
    Settle(usize),
}

#[derive(Clone, Copy)]
enum CloseDividend {
    Record(usize, Option<Multiplier>),
    Settle(usize),
}

#[derive(Default)]
struct Events<'a> {
    splits: Vec<(usize, &'a Split, Multiplier)>,
    non_session_payments: Vec<PreOpenDividend>,
    ex: Vec<PreOpenDividend>,
    close: Vec<CloseDividend>,
}

fn prepare_events(input: &Input) -> Result<(Vec<Events<'_>>, Vec<Entitlement<'_>>)> {
    let codes: BTreeMap<_, _> = input.codes.iter().map(String::as_str).zip(0..).collect();
    let n_days = input.sessions.len();
    let mut timeline: Vec<_> = (0..n_days).map(|_| Events::default()).collect();
    let day = |date: &str| {
        input
            .sessions
            .binary_search_by(|value| value.as_str().cmp(date))
    };
    let mut split_ids = BTreeSet::new();
    let mut split_keys = BTreeSet::new();
    for split in &input.split_events {
        let unsupported = || invalid(format!("Invalid ETF split declaration: {}", split.event_id));
        let (Ok(record), Ok(effective), Some(&code)) = (
            day(&split.record_date),
            day(&split.effective_date),
            codes.get(split.ts_code.as_str()),
        ) else {
            return Err(unsupported());
        };
        if split.event_id.is_empty()
            || !split_ids.insert(&split.event_id)
            || !split_keys.insert((effective, code))
            || split.status != "confirmed"
            || split.source_uri.is_empty()
            || split.source_sha256.len() != 64
            || !valid_date(&split.known_date)
            || split.known_date > split.record_date
            || effective != record + 1
        {
            return Err(unsupported());
        }
        let ratio = split
            .ratio
            .multiplier(split.rounding, input.allow_decimal_share_actions)?;
        timeline[effective].splits.push((code, split, ratio));
    }

    let mut dividends: Vec<_> = input.dividends.iter().collect();
    dividends.sort_by_key(|dividend| (&dividend.record_date, &dividend.event_id));
    let mut ids = BTreeSet::new();
    let mut records = BTreeSet::new();
    let mut ex_dates = BTreeSet::new();
    let mut entitlements = Vec::with_capacity(dividends.len());
    for dividend in dividends {
        let unsupported = || {
            invalid(format!(
                "Invalid ETF cash dividend declaration: {}",
                dividend.event_id
            ))
        };
        if dividend.event_id.trim().is_empty()
            || !codes.contains_key(dividend.ts_code.as_str())
            || dividend.status != "confirmed"
            || dividend.action_type != "cash_dividend"
            || !positive(dividend.cash_per_share)
            || !valid_date(&dividend.record_date)
            || !valid_date(&dividend.ex_date)
            || !valid_date(&dividend.pay_date)
            || dividend.record_date >= dividend.ex_date
            || dividend.ex_date > dividend.pay_date
            || !ids.insert(&dividend.event_id)
            || !records.insert((&dividend.ts_code, &dividend.record_date))
            || !ex_dates.insert((&dividend.ts_code, &dividend.ex_date))
        {
            return Err(unsupported());
        }
        let record = day(&dividend.record_date);
        let ex = day(&dividend.ex_date);
        for date in [record, ex] {
            if matches!(date, Err(index) if index > 0 && index < n_days) {
                return Err(unsupported());
            }
        }
        let index = entitlements.len();
        if let Ok(record_day) = record {
            let basis = if let Some(basis) = input.dividend_share_actions.get(&dividend.event_id) {
                if dividend.ts_code != basis.ts_code || dividend.record_date != basis.record_date {
                    return Err(invalid(format!(
                        "ETF post-split dividend basis mismatch: {}",
                        dividend.event_id
                    )));
                }
                Some(basis.ratio.multiplier(basis.rounding, true)?)
            } else {
                None
            };
            timeline[record_day]
                .close
                .push(CloseDividend::Record(index, basis));
        }
        // Recognition happens only when the ex-date is observed inside this account.
        if let Ok(ex_day) = ex {
            timeline[ex_day].ex.push(PreOpenDividend::Recognize(index));
            match day(&dividend.pay_date) {
                Ok(pay_day) => timeline[pay_day].close.push(CloseDividend::Settle(index)),
                Err(next_day) if next_day < n_days => timeline[next_day]
                    .non_session_payments
                    .push(PreOpenDividend::Settle(index)),
                _ => {}
            }
        }
        entitlements.push(Entitlement {
            dividend,
            entitled_shares: 0,
            entitlement_cny: 0.0,
            recognized: false,
            paid: false,
        });
    }
    Ok((timeline, entitlements))
}

#[derive(Default)]
struct Positions(Vec<(usize, i64)>);

impl Positions {
    fn get(&self, code: usize) -> i64 {
        self.0
            .iter()
            .find(|position| position.0 == code)
            .map_or(0, |position| position.1)
    }

    fn apply_fill(&mut self, code: usize, fill: i64) -> Result<()> {
        if let Some(index) = self.0.iter().position(|position| position.0 == code) {
            let after = self.0[index]
                .1
                .checked_add(fill)
                .ok_or_else(|| invalid("ETF position exceeds its checked share range"))?;
            if after == 0 {
                self.0.remove(index);
            } else {
                self.0[index].1 = after;
            }
        } else {
            self.0.push((code, fill));
        }
        Ok(())
    }
}

#[derive(Clone, Copy)]
struct Fees {
    brokerage_rate: f64,
    minimum: f64,
    slippage_bps: f64,
}

impl Fees {
    fn new(input: &Input, explicit: bool) -> Result<Self> {
        let declared = input.execution_policy.as_ref().filter(|_| explicit);
        let (brokerage_rate, minimum) = declared.map_or((0.0003, 5.0), |policy|
            (policy.commission_rate, policy.min_fee));
        let total_rate = f64::from(input.cost_bps) / 10_000.0;
        if !(0.0..=total_rate).contains(&brokerage_rate) || !minimum.is_finite() || minimum < 0.0 {
            return Err(invalid("ETF order brokerage must be nonnegative and no greater than total cost_bps, and minimum fee must be finite and nonnegative"));
        }
        let slippage_bps = if input.cost_bps == 10 && brokerage_rate == 0.0006 && !input.opening_clock.legacy() {
            4.0
        } else if brokerage_rate == 0.0003 {
            f64::from(input.cost_bps - 3)
        } else {
            (total_rate - brokerage_rate) * 10_000.0
        };
        Ok(Self { brokerage_rate, minimum, slippage_bps })
    }

    fn commission(self, quantity: i64, price: f64) -> f64 {
        if quantity == 0 { return 0.0; }
        let notional = quantity.unsigned_abs() as f64 * price;
        (notional * self.brokerage_rate).max(self.minimum) + notional * self.slippage_bps / 10_000.0
    }
}

fn board_lot_quantity(lots: f64) -> Result<i64> {
    let lots = lots.floor();
    if !lots.is_finite() || lots < 0.0 || lots >= (i64::MAX / 100) as f64 {
        return Err(invalid("ETF order exceeds its checked share range"));
    }
    Ok(lots as i64 * 100)
}

fn affordable_quantity(request: i64, cash: f64, price: f64, fees: Fees) -> Result<i64> {
    let mut quantity = request.min(board_lot_quantity((cash - fees.minimum).max(0.0) / price / 100.0)?);
    while quantity > 0 && quantity as f64 * price + fees.commission(quantity, price) > cash + 1e-9 {
        quantity = (quantity - 100).max(0);
    }
    Ok(quantity)
}

#[derive(Default)]
struct ExecutionHistory(Vec<(usize, BTreeSet<(usize, Side)>)>);

impl ExecutionHistory {
    fn fill(&mut self, day: usize, code: usize, side: Side) {
        if self.0.last().is_none_or(|(previous, _)| *previous != day) {
            self.0.push((day, BTreeSet::new()));
        }
        self.0.last_mut().unwrap().1.insert((code, side));
    }

    fn deferral(
        &self,
        config: &ExecutionPolicy,
        day: usize,
        code: usize,
        side: Side,
        request: i64,
        liquidating: bool,
        price: f64,
    ) -> Option<&'static str> {
        let reason = if liquidating {
            "target_out"
        } else {
            "rebalance"
        };
        if config.enabled != Some(true)
            || (side == Side::Sell
                && config
                    .forced_exit_reason_tokens
                    .iter()
                    .any(|token| reason.contains(token)))
        {
            return None;
        }
        let notional = request.unsigned_abs() as f64 * price;
        // Accumulation metadata records the threshold observation in Python but
        // never releases a below-minimum order or enters the account ledgers.
        if notional < config.min_notional {
            return Some("policy_below_min_notional");
        }
        let opposite = if side == Side::Buy {
            Side::Sell
        } else {
            Side::Buy
        };
        if notional < config.reversal_notional
            && self
                .0
                .iter()
                .rev()
                .filter(|(date, _)| *date < day)
                .take(usize::try_from(config.reversal_lookback_days).unwrap_or(usize::MAX))
                .any(|(_, fills)| fills.contains(&(code, opposite)))
        {
            return Some("policy_adjacent_reversal_cooldown");
        }
        None
    }
}

fn count(branches: &mut BTreeMap<&'static str, usize>, reason: &'static str) {
    let key = match reason {
        "filled" => "order_reason_filled",
        "t_plus_one_block" => "order_reason_t_plus_one_block",
        "execution_clock_block" => "order_reason_execution_clock_block",
        "missing_open_or_zero_volume" => "order_reason_missing_open_or_zero_volume",
        "limit_down_proxy_block" => "order_reason_limit_down_proxy_block",
        "limit_up_proxy_block" => "order_reason_limit_up_proxy_block",
        "policy_below_min_notional" => "order_reason_policy_below_min_notional",
        "policy_adjacent_reversal_cooldown" => "order_reason_policy_adjacent_reversal_cooldown",
        "cash_or_lot_constraint" => "order_reason_cash_or_lot_constraint",
        "partial_cash_or_lot_constraint" => "order_reason_partial_cash_or_lot_constraint",
        other => other,
    };
    *branches.entry(key).or_insert(0) += 1;
}

impl<'a> Book<'a> {
    fn post_dividend(
        &mut self,
        index: usize,
        phase: &'static str,
        trade_date: &'a str,
        day: &'a str,
        identity: Identity<'a>,
        cash: f64,
        receivable: f64,
        has_splits: bool,
    ) {
        let entitled = &self.dividend_entitlements[index];
        self.corporate_action_ledger.push(CorporateAction {
            trade_date,
            posting_session: day,
            identity,
            event_id: &entitled.dividend.event_id,
            ts_code: &entitled.dividend.ts_code,
            phase,
            entitled_shares: entitled.entitled_shares,
            split: has_splits.then(SplitColumns::default),
            cash_per_share: entitled.dividend.cash_per_share,
            entitlement_cny: entitled.entitlement_cny,
            cash_after: cash,
            receivable_after: receivable,
        });
    }
}

pub fn replay(input: &Input) -> Result<Book<'_>> {
    replay_account(input, input.validate_axes(false)?, None, None, None, false)
}

/// Run the original target formation against fresh balances and capture the
/// requests before matching, including orders that will not fill.
pub(crate) fn form_orders(input: &Input) -> Result<Vec<crate::strategy_order::StrategyOrder>> {
    use crate::strategy_order::{OrderPrice, OrderSide, StrategyOrder};
    let mut orders = Vec::new();
    replay_account(input, input.validate_axes(false)?, None, None, Some(&mut |date, requests| {
        orders.extend(requests.iter().map(|request| StrategyOrder {
            trade_date: date.to_owned(),
            ts_code: input.codes[request.code].clone(),
            side: if request.quantity > 0 { OrderSide::Buy } else { OrderSide::Sell },
            quantity: request.quantity.abs(),
            price: OrderPrice::MarketOpen {},
        }));
    }), false)?;
    Ok(orders)
}

pub fn validate_orders(input: &Input, orders: &[OrderRequest<'_>]) -> Result<()> {
    let events = input.validate_axes(true)?;
    Fees::new(input, true)?;
    index_orders(input, &events, orders)?;
    prepare_events(input)?;
    Ok(())
}

pub fn replay_orders<'a>(input: &'a Input, orders: &[OrderRequest<'_>]) -> Result<Book<'a>> {
    replay_frozen_orders(input, orders, false)
}

pub(crate) fn replay_formed_orders<'a>(input: &'a Input, orders: &[OrderRequest<'_>]) -> Result<Book<'a>> {
    if !input.has_formation() || orders.iter().any(|order| order.limit_price.is_some()) {
        return Err(invalid("Formed ETF orders require lagged targets and market-open requests"));
    }
    replay_frozen_orders(input, orders, true)
}

fn replay_frozen_orders<'a>(input: &'a Input, orders: &[OrderRequest<'_>], formed: bool) -> Result<Book<'a>> {
    let events = input.validate_axes(true)?;
    let scheduled = index_orders(input, &events, orders)?;
    replay_account(input, events, Some(scheduled), None, None, formed)
}

#[derive(Serialize)]
pub(crate) struct OpeningState<'a> {
    trade_date: &'a str,
    cash_cny: f64,
    available_cash_cny: f64,
    receivable_cny: f64,
    dividend_tax_payable_cny: f64,
    holdings: Vec<OpeningHolding<'a>>,
    prior_close_equity: Option<&'a DailyEquity<'a>>,
    prior_orders: &'a [Order<'a>],
}

#[derive(Serialize)]
struct OpeningHolding<'a> {
    ts_code: &'a str,
    quantity: i64,
    sellable_quantity: i64,
}

type OpeningCallback<'a> = dyn FnMut(&OpeningState<'_>) -> Result<Vec<crate::strategy_order::StrategyOrder>> + 'a;
type FormationObserver<'a> = dyn FnMut(&str, &[ScheduledOrder]) + 'a;

pub(crate) fn replay_order_days<'a>(input: &'a Input, orders: &mut OpeningCallback<'_>) -> Result<Book<'a>> {
    replay_account(input, input.validate_axes(true)?, None, Some(orders), None, false)
}

fn replay_account<'a>(
    input: &'a Input,
    events: Vec<bool>,
    scheduled: Option<Vec<Vec<ScheduledOrder>>>,
    mut opening_orders: Option<&mut OpeningCallback<'_>>,
    mut observe_formation: Option<&mut FormationObserver<'_>>,
    formed_orders: bool,
) -> Result<Book<'a>> {
    let explicit = scheduled.is_some() || opening_orders.is_some();
    let (timeline, entitlements) = prepare_events(input)?;
    let target_account = !explicit || formed_orders;
    let new_cost_case = target_account && input.cost_bps == 10 && input.execution_policy.as_ref()
        .is_some_and(|p| p.commission_rate == 0.0006 && p.min_fee == 5.0);
    let (window_id, mut cost_contract) = match input.cost_bps {
        5 => (
            "full_cost5",
            "3bps brokerage/minimum CNY5 plus 2bps or 17bps slippage; cash interest zero",
        ),
        10 if !input.opening_clock.legacy() => (
            "full_cost10", "6bps brokerage/minimum CNY5 plus 4bps slippage; cash interest zero",
        ),
        8 => (
            "full_cost8",
            "3bps brokerage/minimum CNY5 plus 5bps slippage; cash interest zero",
        ),
        13 => (
            "full_cost13",
            "3bps brokerage/minimum CNY5 plus 10bps slippage; cash interest zero",
        ),
        20 => (
            "full_cost20",
            "3bps brokerage/minimum CNY5 plus 2bps or 17bps slippage; cash interest zero",
        ),
        _ if new_cost_case => ("declared_cost", "6bps brokerage/minimum CNY5 plus 4bps slippage; cash interest zero"),
        _ if explicit => (
            "declared_cost",
            "3bps brokerage/minimum CNY5 plus declared residual basis points; cash interest zero",
        ),
        _ => {
            return Err(invalid(
                "ETF cost must be one of the admitted 5, 8, 13 or 20 bps scenarios",
            ))
        }
    };
    let fees = Fees::new(input, !input.opening_clock.legacy() || new_cost_case || explicit && !formed_orders)?;
    if !input.opening_clock.legacy() && input.cost_bps == 10
        && (fees.brokerage_rate != 0.0006 || fees.minimum != 5.0) {
        return Err(invalid("ETF 10bps stress requires 6bps brokerage and a CNY5 minimum"));
    }
    if explicit && !formed_orders && (fees.brokerage_rate != 0.0003 || fees.minimum != 5.0) {
        cost_contract = "declared brokerage with minimum fee, plus the residual of total cost_bps as slippage; cash interest zero";
    }
    let identity = Identity {
        item_id: &input.item_id,
        cost_bps: input.cost_bps,
        window_id,
    };
    let mut policy = input.execution_policy.clone().unwrap_or_default();
    policy.enabled = Some(policy.enabled.unwrap_or(!explicit || formed_orders));
    if [
        policy.min_notional,
        policy.reversal_notional,
        policy.min_fee,
        policy.commission_rate,
    ]
    .iter()
    .any(|value| !value.is_finite())
    {
        return Err(invalid(
            "ETF policy thresholds and fee parameters must be finite",
        ));
    }
    policy.min_fee = policy.min_fee.max(0.0);
    policy.commission_rate = policy.commission_rate.max(0.0);
    policy.reversal_lookback_days = policy.reversal_lookback_days.max(0);
    policy.deferred_accumulation_days = policy.deferred_accumulation_days.max(0);
    policy.forced_exit_reason_tokens = policy
        .forced_exit_reason_tokens
        .iter()
        .map(|token| token.trim().to_lowercase())
        .filter(|token| !token.is_empty())
        .collect();
    let mut book = Book {
        daily_equity: Vec::with_capacity(input.sessions.len()),
        order_ledger: Vec::new(),
        holding_ledger: Vec::new(),
        corporate_action_ledger: Vec::new(),
        dividend_entitlements: entitlements,
        branch_counts: BTreeMap::new(),
        account_version: if input.allow_decimal_share_actions {
            "aer194_same_account_policy.decimal_declared_rounding.v1"
        } else {
            "aer194_same_account_policy.v1"
        },
        execution_policy: policy,
        execution_lag: input.execution_lag,
        cost_contract,
        target_event_dates: &input.target_event_dates,
        unexecuted_terminal_event: input.execution_lag > 0 && events.last() == Some(&true),
    };
    let code_indices: BTreeMap<_, _> = input.codes.iter().map(String::as_str).zip(0..).collect();
    let mut positions = Positions::default();
    let mut history = ExecutionHistory::default();
    let (mut cash, mut receivable, mut prior_nav) = (input.initial_cash, 0.0, input.initial_cash);
    let has_splits = !input.split_events.is_empty();
    let mut prior_orders_start = 0;
    for (day_index, (day, schedule)) in input.sessions.iter().zip(timeline).enumerate() {
        for (code, split, ratio) in schedule.splits {
            let before = positions.get(code);
            let after = ratio.apply(before)?;
            if before != after {
                positions.apply_fill(code, after - before)?;
            }
            book.corporate_action_ledger.push(CorporateAction {
                trade_date: day,
                posting_session: day,
                identity,
                event_id: &split.event_id,
                ts_code: &split.ts_code,
                phase: "split_pre_open",
                entitled_shares: before,
                split: Some(SplitColumns {
                    shares_before: Some(before),
                    shares_after: Some(after),
                    shares_delta: Some(after - before),
                    split_ratio: Some(&split.ratio),
                }),
                cash_per_share: 0.0,
                entitlement_cny: 0.0,
                cash_after: cash,
                receivable_after: receivable,
            });
        }
        for event in schedule.non_session_payments.into_iter().chain(schedule.ex) {
            let (index, phase, trade_date) = match event {
                PreOpenDividend::Recognize(index) => {
                    let entitled = &mut book.dividend_entitlements[index];
                    receivable += entitled.entitlement_cny;
                    entitled.recognized = true;
                    (index, "ex_receivable", day.as_str())
                }
                PreOpenDividend::Settle(index) => {
                    let entitled = &mut book.dividend_entitlements[index];
                    cash += entitled.entitlement_cny;
                    receivable -= entitled.entitlement_cny;
                    entitled.paid = true;
                    (
                        index,
                        "pay_close_non_session",
                        entitled.dividend.pay_date.as_str(),
                    )
                }
            };
            book.post_dividend(
                index, phase, trade_date, day, identity, cash, receivable, has_splits,
            );
        }
        let cash_available_at_open = cash;
        let mut marked_open = 0.0;
        for (code, shares) in &positions.0 {
            let (quote, _) = input.quote(day_index, *code);
            let sizing_mark = if input.opening_clock.legacy() { quote.open } else { quote.pre_close };
            if !sizing_mark.is_some_and(positive) || (input.opening_clock.legacy()
                && !(quote.close.is_some_and(positive) && quote.pre_close.is_some_and(positive)))
            {
                return Err(invalid(format!(
                    "Missing ETF held quote: {day}/{}",
                    input.codes[*code]
                )));
            }
            marked_open += *shares as f64 * sizing_mark.unwrap();
        }
        let open_nav = cash + receivable + marked_open;
        if !positive(open_nav) {
            return Err(invalid(format!(
                "Nonpositive or nonfinite ETF opening NAV: {day}"
            )));
        }
        let (mut daily_fee, mut traded) = (0.0, 0.0);
        let formation = day_index
            .checked_sub(input.execution_lag)
            .filter(|index| events[*index]);
        let mut formed = Vec::new();
        if let Some(submit) = opening_orders.as_mut() {
            let mut holdings: Vec<_> = positions.0.iter().filter(|(_, shares)| *shares > 0)
                .map(|(code, shares)| OpeningHolding { ts_code: &input.codes[*code], quantity: *shares,
                    sellable_quantity: *shares }).collect();
            holdings.sort_by_key(|holding| holding.ts_code);
            let state = OpeningState { trade_date: day, cash_cny: cash, available_cash_cny: cash,
                receivable_cny: receivable, dividend_tax_payable_cny: 0.0, holdings,
                prior_close_equity: book.daily_equity.last(), prior_orders: &book.order_ledger[prior_orders_start..] };
            for order in submit(&state)? {
                let code = *code_indices.get(order.ts_code.as_str())
                    .ok_or_else(|| invalid(format!("Unknown ETF order symbol: {}", order.ts_code)))?;
                let limit_price = order.price.limit();
                if order.trade_date != *day || order.quantity <= 0
                    || limit_price.is_some_and(|price| !positive(price))
                    || input.has_formation() && formation.is_none() {
                    return Err(invalid(format!("Invalid interactive ETF order: {day}/{}", order.ts_code)));
                }
                let quantity = if order.side == crate::strategy_order::OrderSide::Buy { order.quantity }
                    else { -order.quantity };
                formed.push(ScheduledOrder { code, quantity, limit_price });
            }
        } else if let (None, Some(formation)) = (&scheduled, formation) {
            let weights = &input.targets[formation];
            let mut desired = vec![0; weights.len()];
            let mut buys = Vec::new();
            for (code, weight) in weights.iter().copied().enumerate() {
                if weight <= 1e-12 {
                    continue;
                }
                let (quote, eligible) = input.quote(day_index, code);
                let sizing_price = if input.opening_clock.legacy() { quote.open } else {
                    quote.pre_close.filter(|_| eligible)
                };
                desired[code] = if let Some(open) = sizing_price.filter(|value| positive(*value)) {
                    board_lot_quantity(open_nav * weight / open / 100.0)?
                } else {
                    count(
                        &mut book.branch_counts,
                        "invalid_open_target_preserve_quantity_count",
                    );
                    positions.get(code)
                };
                buys.push(code);
            }
            let mut sells: Vec<_> = positions.0.iter().map(|(code, _)| *code).collect();
            sells.sort_by_key(|code| &input.codes[*code]);
            buys.sort_by(|left, right| {
                weights[*right]
                    .total_cmp(&weights[*left])
                    .then_with(|| input.codes[*left].cmp(&input.codes[*right]))
            });
            for (side, codes) in [(Side::Sell, sells), (Side::Buy, buys)] {
                for code in codes {
                    if !input.opening_clock.legacy() && !input.quote(day_index, code).1 { continue; }
                    let gap = desired[code] - positions.get(code);
                    let request = if side == Side::Sell {
                        gap.min(0)
                    } else {
                        gap.max(0)
                    };
                    if request != 0 {
                        formed.push(ScheduledOrder { code, quantity: request, limit_price: None });
                    }
                }
            }
        }
        let requests = scheduled.as_ref().map_or(formed.as_slice(), |days| days[day_index].as_slice());
        if let Some(observer) = &mut observe_formation {
            observer(day, requests);
        }
        prior_orders_start = book.order_ledger.len();
        let mut bought_today = BTreeMap::<usize, i64>::new();
        for &ScheduledOrder { code, quantity: request, limit_price } in requests {
            let side = if request < 0 { Side::Sell } else { Side::Buy };
            let shares = positions.get(code);
            let sellable = shares - bought_today.get(&code).copied().unwrap_or(0);
            let (quote, eligible) = input.quote(day_index, code);
            let (quantity, reason) = if !eligible {
                (0, "execution_clock_block")
            } else if !input.opening_clock.legacy() && !quote.open.is_some_and(positive) {
                (0, "missing_open")
            } else if !input.opening_clock.legacy() && !quote.pre_close.is_some_and(positive) {
                (0, "missing_pre_close")
            } else if input.opening_clock.legacy() && !quote.tradable(eligible) {
                (0, "missing_open_or_zero_volume")
            } else if side == Side::Sell && quote.ratio() <= 0.901 {
                (0, "limit_down_proxy_block")
            } else if side == Side::Buy && quote.ratio() >= 1.099 {
                (0, "limit_up_proxy_block")
            } else {
                let price = quote.open.unwrap();
                if limit_price.is_some_and(|limit| match side {
                    Side::Buy => price > limit.next_up().next_up(),
                    Side::Sell => price < limit.next_down().next_down(),
                }) {
                    (0, "limit_price_not_met")
                } else if request < -shares {
                    (0, "insufficient_position")
                } else if side == Side::Sell && sellable == 0 {
                    (0, "t_plus_one_block")
                } else if let Some(reason) = history.deferral(
                    &book.execution_policy, day_index, code, side, request,
                    side == Side::Sell && request == -shares, if input.opening_clock.legacy() { price } else { quote.pre_close.unwrap() },
                ) {
                    (0, reason)
                } else {
                    let fill = if side == Side::Sell {
                        if -request >= sellable { -sellable } else { request / 100 * 100 }
                    } else {
                        // Legacy target quantities are round lots, but the delta
                        // after a fractional split can contain an odd remainder.
                        let lot_request = if explicit && !formed_orders { request / 100 * 100 } else { request };
                        affordable_quantity(lot_request, cash, price, fees)?
                    };
                    let reason = if fill == request {
                        "filled"
                    } else if fill == 0 {
                        "cash_or_lot_constraint"
                    } else {
                        "partial_cash_or_lot_constraint"
                    };
                    (fill, reason)
                }
            };
            let mut fee = 0.0;
            if quantity != 0 {
                let price = quote.open.unwrap();
                let notional = quantity as f64 * price;
                fee = fees.commission(quantity, price);
                cash -= notional + fee;
                positions.apply_fill(code, quantity)?;
                if quantity > 0 { *bought_today.entry(code).or_default() += quantity; }
                traded += notional.abs();
                daily_fee += fee;
                history.fill(day_index, code, side);
            }
            count(&mut book.branch_counts, reason);
            book.order_ledger.push(Order {
                trade_date: day,
                signal_date: formation.map(|i| input.sessions[i].as_str()),
                identity,
                ts_code: &input.codes[code],
                side,
                requested_shares: request,
                filled_shares: quantity,
                execution_price: quote.open.filter(|price| price.is_finite()),
                reason,
                commission_cny: fee,
                cash_after: cash,
            });
        }
        if cash < -1e-6 {
            return Err(invalid(format!("ETF cash is negative: {day}")));
        }
        let holding_start = book.holding_ledger.len();
        let mut market_value = 0.0;
        for (code, shares) in &positions.0 {
            let (quote, _) = input.quote(day_index, *code);
            let close = quote
                .close
                .filter(|value| positive(*value))
                .ok_or_else(|| {
                    invalid(format!(
                        "Missing ETF holding valuation: {day}/{}",
                        input.codes[*code]
                    ))
                })?;
            let value = *shares as f64 * close;
            market_value += value;
            book.holding_ledger.push(Holding {
                trade_date: day,
                identity,
                ts_code: &input.codes[*code],
                shares: *shares,
                market_value_cny: value,
                weight: 0.0,
            });
        }
        for event in schedule.close {
            let (index, phase) = match event {
                CloseDividend::Record(index, basis) => {
                    let entitled = &mut book.dividend_entitlements[index];
                    let shares = positions.get(code_indices[entitled.dividend.ts_code.as_str()]);
                    entitled.entitled_shares =
                        basis.map_or(Ok(shares), |ratio| ratio.apply(shares))?;
                    entitled.entitlement_cny =
                        entitled.entitled_shares as f64 * entitled.dividend.cash_per_share;
                    if !entitled.entitlement_cny.is_finite() {
                        return Err(invalid(format!(
                            "ETF dividend entitlement is nonfinite: {}",
                            entitled.dividend.event_id
                        )));
                    }
                    (index, "record_close")
                }
                CloseDividend::Settle(index) => {
                    let entitled = &mut book.dividend_entitlements[index];
                    cash += entitled.entitlement_cny;
                    receivable -= entitled.entitlement_cny;
                    entitled.paid = true;
                    (index, "pay_close")
                }
            };
            book.post_dividend(
                index, phase, day, day, identity, cash, receivable, has_splits,
            );
        }
        let nav = cash + receivable + market_value;
        if receivable < -1e-6 || !positive(nav) {
            return Err(invalid(format!(
                "ETF closing NAV or receivables are invalid: {day}"
            )));
        }
        for holding in &mut book.holding_ledger[holding_start..] {
            holding.weight = holding.market_value_cny / nav;
        }
        book.daily_equity.push(DailyEquity {
            trade_date: day,
            identity,
            nav_cny: nav,
            nav: nav / input.initial_cash,
            daily_return: nav / prior_nav - 1.0,
            turnover: traded / open_nav,
            commission_cny: daily_fee,
            cash_cny: cash,
            cash_weight: cash / nav,
            position_count: positions.0.len(),
            receivable_cny: receivable,
            open_nav_cny: open_nav,
            cash_available_at_open_cny: cash_available_at_open,
        });
        prior_nav = nav;
    }
    Ok(book)
}
