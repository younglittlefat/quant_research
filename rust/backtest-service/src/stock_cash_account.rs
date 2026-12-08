//! Board-aware cash-security replay from admitted Shanghai close-to-open formations.
//! Market rows share the declared calendar and instrument axes. Missing quotes are null.
use chrono::{Datelike, Months, NaiveDate};
use serde::{Deserialize, Serialize};
use serde_json::Number;
use std::collections::{BTreeMap, BTreeSet, VecDeque};
pub use crate::strategy_order::{OrderPrice, OrderSide, StrategyOrder};

#[derive(Debug)]
pub struct ReplayError(String);

impl std::fmt::Display for ReplayError {
    fn fmt(&self, writer: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        writer.write_str(&self.0)
    }
}

impl std::error::Error for ReplayError {}

type Result<T> = std::result::Result<T, ReplayError>;

pub(crate) fn invalid(message: impl Into<String>) -> ReplayError {
    ReplayError(message.into())
}

fn positive(value: f64) -> bool {
    value.is_finite() && value > 0.0
}

fn valid_hash(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn date(value: &str) -> Result<NaiveDate> {
    let parsed = NaiveDate::parse_from_str(value, "%Y-%m-%d")
        .map_err(|_| invalid(format!("Invalid stock cash calendar date: {value}")))?;
    if parsed.format("%Y-%m-%d").to_string() != value {
        return Err(invalid(format!(
            "Noncanonical stock cash calendar date: {value}"
        )));
    }
    Ok(parsed)
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Input {
    #[serde(default, skip_serializing_if = "ExecutionClockVersion::legacy")]
    pub opening_clock: ExecutionClockVersion,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub valuation_halts: Vec<(String, String)>,
    pub sessions: Vec<String>,
    pub codes: Vec<String>,
    pub stocks: Vec<String>,
    pub quotes: Vec<Vec<Quote>>,
    #[serde(skip)]
    pub trend_market: Option<std::sync::Arc<StockTrendMarket>>,
    pub actions: Vec<Action>,
    pub action_issues: Vec<Issue>,
    pub suspensions: Vec<(String, String)>,
    pub delisted: BTreeMap<String, String>,
    pub pauses: BTreeMap<String, String>,
    pub targets: Vec<Target>,
    pub policy: Policy,
    pub start: String,
    pub end: String,
    pub execution_units: ExecutionUnits,
    pub initial_cash: f64,
    pub cost_multiple: f64,
    pub delay: usize,
    pub dividend_income: bool,
    pub withdrawal: bool,
    pub slippage_bps: Option<f64>,
    #[serde(default)]
    pub statutory_fixed: bool,
    pub slot_limit: Option<usize>,
    pub share_exchange: Option<Exchange>,
    pub trailing_yields: Option<BTreeMap<String, BTreeMap<String, f64>>>,
}

// Shared by every funded account in one cohort. The frozen market supplies
// exchange/lot identity independently of the display name used by a strategy.
#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StockInstrument {
    pub ledger_id: u64,
    pub exchange: StockExchange,
    pub face_value: f64,
    pub board_lot_rule: BoardLot,
}

#[derive(Clone, Copy, Deserialize, PartialEq)]
pub enum StockExchange { SSE, SZSE }

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum BoardLot { Main, Star }

pub struct StockTrendMarket {
    pub instruments: Vec<StockInstrument>,
    pub actions: Vec<Action>,
    pub issues: Vec<Issue>,
    pub delisted: BTreeMap<String, String>,
    pub quotes: Vec<Vec<Quote>>,
    pub limit_status: Vec<Vec<u8>>,
    pub halt_status: Vec<Vec<u8>>,
}

impl Input {
    pub(crate) fn prices(&self) -> &[Vec<Quote>] {
        self.trend_market.as_ref().map_or(&self.quotes, |market| &market.quotes)
    }

    pub(crate) fn compare_carriers(&self, left: usize, right: usize) -> std::cmp::Ordering {
        self.trend_market.as_ref().map_or_else(|| self.codes[left].cmp(&self.codes[right]),
            |market| market.instruments[left].ledger_id.cmp(&market.instruments[right].ledger_id))
    }

    pub(crate) fn market_actions(&self) -> &[Action] {
        self.trend_market.as_ref().map_or(&self.actions, |m| &m.actions)
    }

    pub(crate) fn market_issues(&self) -> &[Issue] {
        self.trend_market.as_ref().map_or(&self.action_issues, |m| &m.issues)
    }

    pub(crate) fn delist_dates(&self) -> &BTreeMap<String, String> {
        self.trend_market.as_ref().map_or(&self.delisted, |m| &m.delisted)
    }

    fn units(&self, code: usize) -> Units {
        if let Some(market) = &self.trend_market {
            return match market.instruments[code].board_lot_rule {
                BoardLot::Main => Units { minimum: 100, step: 100, maximum: i64::MAX },
                BoardLot::Star => Units { minimum: 200, step: 1, maximum: 50_000 },
            };
        }
        Units::for_symbol(&self.codes[code])
    }
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionUnits {
    AShareBoardV1,
}

#[derive(Clone, Copy, Default, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionClockVersion {
    #[default]
    LegacyV1,
    PreOpenV2,
}

impl ExecutionClockVersion {
    pub(crate) fn legacy(&self) -> bool { *self == Self::LegacyV1 }
}

struct PreOpenView {
    pre_close: Option<f64>,
    allocation: f64,
    held: i64,
    units: Units,
}

impl PreOpenView {
    fn target_delta(&self, costs: Costs, day: NaiveDate, stock: bool) -> Result<Option<i64>> {
        self.pre_close.filter(|p| positive(*p)).map(|p|
            costs.target(day, stock, self.units, p, self.allocation).map(|target| target - self.held)
        ).transpose()
    }
}

#[derive(Clone, Copy, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Policy {
    Formation,
    DailyCarry,
    CoreCash,
    TaxAware,
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Quote {
    pub open: Option<f64>,
    pub close: Option<f64>,
    pub pre_close: Option<f64>,
    pub volume: Option<f64>,
    pub adv20: Option<f64>,
    pub up_limit: Option<f64>,
    pub down_limit: Option<f64>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Action {
    pub event_id: String,
    pub ts_code: String,
    pub record_date: String,
    pub ex_date: String,
    pub pay_date: Option<String>,
    pub pay_session: Option<String>,
    pub share_available_date: Option<String>,
    pub cash_per_share: Number,
    pub share_ratio: f64,
    pub taxable_bonus_per_share: Number,
    pub source_ref: Option<String>,
    pub distribution_type: Option<String>,
    pub action_type: Option<String>,
    pub conversion_ratio: Option<String>,
    pub conversion_rounding: Option<String>,
    pub source_sha256: Option<String>,
    pub conversion_confirmation_sha256: Option<String>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Issue {
    pub event_id: Option<String>,
    pub ts_code: String,
    pub record_date: Option<String>,
    pub ex_date: Option<String>,
    pub pay_date: Option<String>,
    pub error: String,
    pub source_ref: Option<String>,
    pub exposure_basis: Option<String>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Target {
    pub formation_date: String,
    pub ts_code: String,
    pub target_weight: f64,
    pub priority: Option<usize>,
}

/// Opt in to the historical minimum notional and reversal cooldown. The
/// formation clock applies to evidence for a liquidation exemption; orders
/// are still submitted for their declared execution sessions.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct FormationOrderRules {
    pub schema: String,
    pub source_sha256: String,
    pub formation_delay: usize,
    pub targets: Vec<Target>,
}

pub(crate) struct FormationOrderSchedule<'a> {
    pub(crate) delay: usize,
    groups: BTreeMap<usize, BTreeMap<&'a str, f64>>,
}

impl<'a> FormationOrderSchedule<'a> {
    pub(crate) fn new(input: &Input, rules: &'a FormationOrderRules) -> Result<Self> {
        if rules.schema != "qr-legacy-formation-v1"
            || !valid_hash(&rules.source_sha256)
            || !matches!(rules.formation_delay, 1 | 2)
            || rules.targets.is_empty()
        {
            return Err(invalid("Historical order rules require a frozen formation and lag"));
        }
        let codes: BTreeSet<_> = input.codes.iter().map(String::as_str).collect();
        let mut groups = BTreeMap::<_, BTreeMap<_, _>>::new();
        for target in &rules.targets {
            let day = calendar_member(&input.sessions, &target.formation_date)
                .map_err(|_| invalid("Historical order formation is outside market sessions"))?;
            if !codes.contains(target.ts_code.as_str())
                || !target.target_weight.is_finite()
                || target.target_weight < 0.0
                || groups.entry(day).or_default()
                    .insert(target.ts_code.as_str(), target.target_weight).is_some()
            {
                return Err(invalid("Invalid or duplicate historical order formation target"));
            }
        }
        if groups.values().any(|weights| weights.values().sum::<f64>() > 1.0 + 1e-9) {
            return Err(invalid("Historical order formation exceeds full allocation"));
        }
        Ok(Self { delay: rules.formation_delay, groups })
    }

    pub(crate) fn formation(&self, execution: usize) -> Option<(usize, &BTreeMap<&'a str, f64>)> {
        let day = execution.checked_sub(self.delay)?;
        self.groups.get(&day).map(|weights| (day, weights))
    }

    pub(crate) fn require_order_days(
        &self,
        input: &Input,
        mut execution_days: impl Iterator<Item = usize>,
    ) -> Result<()> {
        if let Some(index) = execution_days.find(|&day| self.formation(day).is_none()) {
            return Err(invalid(format!(
                "Historical order session has no lagged formation: {}", input.sessions[index]
            )));
        }
        Ok(())
    }
}

pub(crate) const STRATEGY_ORDER_REASON: &str = "strategy_order";

pub(crate) fn strategy_order_id(day: NaiveDate, sequence: usize, symbol: &str) -> String {
    format!("{}:{}:{symbol}", day.format("%Y%m%d"), sequence + 1)
}

pub(crate) fn index_orders<'a>(
    input: &Input,
    orders: &'a [StrategyOrder],
    funded: &std::ops::Range<usize>,
) -> Result<BTreeMap<usize, Vec<&'a StrategyOrder>>> {
    check_order_contract(input)?;
    index_funded_orders(input, orders, funded)
}

fn index_funded_orders<'a>(
    input: &Input,
    orders: &'a [StrategyOrder],
    funded: &std::ops::Range<usize>,
) -> Result<BTreeMap<usize, Vec<&'a StrategyOrder>>> {
    let symbols: BTreeSet<_> = input.codes.iter().map(String::as_str).collect();
    let mut scheduled = BTreeMap::<_, Vec<_>>::new();
    for order in orders {
        let session = calendar_member(&input.sessions, &order.trade_date)
            .ok()
            .filter(|day| funded.contains(day))
            .ok_or_else(|| {
                invalid(format!("Order outside funded sessions: {}", order.trade_date))
            })?;
        check_order(order, symbols.contains(order.ts_code.as_str()))?;
        scheduled.entry(session).or_default().push(order);
    }
    Ok(scheduled)
}

fn check_order_contract(input: &Input) -> Result<()> {
    if input.delay != 0 {
        return Err(invalid("Explicit orders execute on their trade_date and require delay=0"));
    }
    if input.policy != Policy::Formation
        || !input.targets.is_empty()
        || input.trailing_yields.is_some()
        || input.withdrawal
        || input.slot_limit.is_some()
    {
        return Err(invalid(
            "Explicit orders require a cash account without target-policy controls",
        ));
    }
    if let Some(exchange) = input.share_exchange {
        if !matches!(exchange, Exchange::Fire601989Floor | Exchange::Fire601989Ceil) {
            return Err(invalid("Explicit orders require an independently audited exchange contract"));
        }
        let terms = exchange.terms();
        if [terms.old_symbol, terms.new_symbol]
            .into_iter()
            .any(|symbol| !input.stocks.iter().any(|stock| stock == symbol))
        {
            return Err(invalid("Explicit orders require both exchange securities to be classified as stocks"));
        }
        if input.codes.iter().any(|code| code == terms.rights_symbol) {
            return Err(invalid("Exchange rights cannot also be declared as a tradable security"));
        }
    }
    Ok(())
}

fn check_order(order: &StrategyOrder, known_symbol: bool) -> Result<()> {
    if !known_symbol || order.quantity <= 0 || order.price.limit().is_some_and(|price| !positive(price)) {
        return Err(invalid(format!(
            "Invalid order: {}/{}",
            order.trade_date, order.ts_code
        )));
    }
    Ok(())
}

#[derive(Default, Serialize)]
pub struct Book<'a> {
    daily_equity: Vec<Equity<'a>>,
    orders: Vec<Order<'a>>,
    positions: Vec<Position<'a>>,
    corporate_actions: Vec<Posting<'a>>,
    tax_ledger: Vec<TaxRow<'a>>,
    accounting: Vec<Accounting<'a>>,
    targets: Vec<RequestRow<'a>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    corporate_action_issues: Option<Vec<IssueRow<'a>>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    share_exchange_ledger: Option<Vec<ExchangeRow<'a>>>,
    #[serde(skip)]
    pub(crate) explicit_orders: bool,
}

impl Book<'_> {
    pub(crate) fn empty_order_book(input: &Input) -> Self {
        Self {
            explicit_orders: true,
            corporate_action_issues: input.dividend_income.then(Vec::new),
            share_exchange_ledger: input.share_exchange.is_some().then(Vec::new),
            ..Self::default()
        }
    }
}

#[derive(Serialize)]
pub(crate) struct OpeningState<'a> {
    trade_date: &'a str,
    cash_cny: f64,
    available_cash_cny: f64,
    receivable_cny: f64,
    dividend_tax_payable_cny: f64,
    holdings: Vec<OpeningHolding<'a>>,
    prior_close_equity: Option<&'a Equity<'a>>,
    prior_orders: &'a [Order<'a>],
}

#[derive(Serialize)]
struct OpeningHolding<'a> {
    ts_code: &'a str,
    quantity: i64,
    sellable_quantity: i64,
}

#[derive(Serialize)]
struct Equity<'a> {
    trade_date: &'a str,
    daily_return: f64,
    nav_cny: f64,
    cash_cny: f64,
    receivable_cny: f64,
    market_value_cny: f64,
    exposure: f64,
    cost_cny: f64,
    traded_cny: f64,
    withdrawal_cny: f64,
    unmet_withdrawal_cny: f64,
    forced_sale_count: usize,
    reserve_breach: bool,
    positions: usize,
    total_wealth_cny: f64,
    #[serde(flatten)]
    dividend: Option<DividendEquity>,
    #[serde(flatten)]
    exchange: Option<ExchangeEquity>,
}

#[derive(Serialize)]
struct DividendEquity {
    potential_dividend_tax_cny: f64,
    net_liquidation_nav_cny: f64,
    dividend_tax_payable_cny: f64,
    dividend_tax_paid_cny: f64,
}

#[derive(Serialize)]
struct Order<'a> {
    target_id: String,
    trade_date: &'a str,
    formation: &'a str,
    ts_code: &'a str,
    old_quantity: i64,
    requested_quantity: Option<i64>,
    fill_quantity: i64,
    execution_price: Option<f64>,
    fee_cny: f64,
    dividend_tax_cny: f64,
    cash_after: f64,
    status: &'static str,
    reason: &'static str,
    adv20_cny: Option<f64>,
    #[serde(flatten)]
    execution: Option<Execution>,
    #[serde(flatten)]
    declared_price: Option<DeclaredPrice>,
}

#[derive(Serialize)]
struct DeclaredPrice {
    price_rule: &'static str,
    limit_price: Option<f64>,
}

#[derive(Serialize)]
struct Execution {
    raw_open_price: Option<f64>,
    slippage_cny: f64,
}

#[derive(Serialize)]
struct Position<'a> {
    trade_date: &'a str,
    ts_code: &'a str,
    position_before: i64,
    fill_quantity: i64,
    position_adjustment: i64,
    position_after: i64,
    valuation_price: f64,
    market_value: f64,
    pnl_contribution_cny: f64,
    weight: Option<f64>,
    stale_valuation: bool,
    #[serde(flatten)]
    exchange: Option<ExchangePosition>,
    #[serde(flatten)]
    execution: Option<PositionExecution>,
}

#[derive(Default, Serialize)]
struct PositionExecution {
    signed_fill_notional: f64,
    traded_cny: f64,
}

#[derive(Serialize)]
struct Posting<'a> {
    trade_date: &'a str,
    event_id: &'a str,
    ts_code: &'a str,
    phase: &'static str,
    cash: f64,
    shares: i64,
    #[serde(flatten)]
    dividend: Option<DividendPosting<'a>>,
    #[serde(flatten)]
    remainder: Option<Remainder>,
    #[serde(flatten)]
    reverse: Option<ReversePosting<'a>>,
}

#[derive(Serialize)]
struct Remainder {
    fractional_share_lower_bound_loss: Option<f64>,
}

#[derive(Default, Serialize)]
struct ReversePosting<'a> {
    shares_before: Option<i64>,
    shares_after: Option<i64>,
    conversion_ratio: Option<&'a str>,
    conversion_rounding: Option<&'a str>,
    source_sha256: Option<&'a str>,
    conversion_confirmation_sha256: Option<&'a str>,
}

#[derive(Serialize)]
struct DividendPosting<'a> {
    record_date: &'a str,
    ex_date: &'a str,
    pay_date: Option<&'a str>,
    pay_session: Option<&'a str>,
    source_ref: Option<&'a str>,
    distribution_type: Option<&'a str>,
    entitled_quantity: i64,
    security_type: &'static str,
}

#[derive(Serialize)]
struct TaxRow<'a> {
    trade_date: &'a str,
    ts_code: &'a str,
    acquired: String,
    quantity: i64,
    taxable_per_share: f64,
    rate: f64,
    tax_cny: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    target_id: Option<String>,
    #[serde(flatten)]
    deferred: Option<DeferredTax<'a>>,
}

#[derive(Serialize)]
struct DeferredTax<'a> {
    event_id: &'a str,
    deduction_due_date: Option<&'a str>,
    collection_date: Option<&'a str>,
}

#[derive(Serialize)]
struct Accounting<'a> {
    trade_date: &'a str,
    cash_before: f64,
    signed_fill_notional: f64,
    cost: f64,
    cash_after: f64,
    market_value: f64,
    reported_nav: f64,
    external_cashflow: f64,
    settlement_cashflow: f64,
    receivables: f64,
    #[serde(flatten)]
    dividend: Option<TaxAccounting>,
    #[serde(flatten)]
    exchange: Option<ExchangeAccounting>,
}

#[derive(Serialize)]
struct TaxAccounting {
    dividend_tax_payable_cny: f64,
    dividend_tax_payable_change_cny: f64,
}

#[derive(Serialize)]
struct RequestRow<'a> {
    target_id: String,
    formation: &'a str,
    trade_date: &'a str,
    ts_code: &'a str,
    target_weight: Option<f64>,
    requested_quantity: Option<i64>,
    reason: &'static str,
}

#[derive(Serialize)]
struct IssueRow<'a> {
    event_id: Option<&'a str>,
    ts_code: &'a str,
    record_date: Option<&'a str>,
    ex_date: Option<&'a str>,
    pay_date: Option<&'a str>,
    error: &'a str,
    source_ref: Option<&'a str>,
    affects_positions: bool,
}

const DECIMAL_UNIT: i128 = 1_000_000_000_000_000_000;
const CENT: i128 = DECIMAL_UNIT / 100;

fn decimal(text: &str) -> Result<i128> {
    let range = || {
        invalid(format!(
            "Stock cash source amount exceeds decimal range: {text}"
        ))
    };
    let (digits, exp) = text.split_once(['e', 'E']).unwrap_or((text, "0"));
    let (whole, fraction) = digits.split_once('.').unwrap_or((digits, ""));
    let coefficient = format!("{whole}{fraction}")
        .parse::<i128>()
        .map_err(|_| range())?;
    let fraction = i32::try_from(fraction.len()).map_err(|_| range())?;
    let scale = 18_i32
        .checked_add(exp.parse::<i32>().map_err(|_| range())?)
        .and_then(|power| power.checked_sub(fraction))
        .ok_or_else(range)?;
    let factor = 10_i128
        .checked_pow(scale.unsigned_abs())
        .ok_or_else(range)?;
    if scale >= 0 {
        coefficient.checked_mul(factor).ok_or_else(range)
    } else if coefficient % factor == 0 {
        Ok(coefficient / factor)
    } else {
        Err(range())
    }
}

fn round_cents(amount: i128, shares: i64, rate_tenths: i128) -> Result<i128> {
    let numerator = amount
        .checked_mul(i128::from(shares))
        .and_then(|x| x.checked_mul(rate_tenths))
        .ok_or_else(|| invalid("Stock cash tax amount overflow"))?;
    let denominator = CENT * 10;
    Ok(numerator / denominator + i128::from(numerator % denominator >= denominator / 2))
}

fn cents_value(cents: i128) -> f64 {
    cents as f64 / 100.0
}

fn calendar_member(sessions: &[String], raw: &str) -> std::result::Result<usize, usize> {
    sessions.binary_search_by(|day| day.as_str().cmp(raw))
}

#[derive(Default)]
struct CalendarEvents {
    record: Vec<usize>,
    ex: Vec<usize>,
    pay: Vec<usize>,
}

struct Prepared<'a> {
    trend: Option<&'a StockTrendMarket>,
    clock: ExecutionClockVersion,
    valuation_halts: BTreeSet<(usize, usize)>,
    days: Vec<NaiveDate>,
    code_ids: BTreeMap<&'a str, usize>,
    stocks: Vec<bool>,
    sorted_codes: Vec<usize>,
    formations: BTreeMap<usize, Vec<(usize, &'a Target)>>,
    events: Vec<CalendarEvents>,
    terms: Vec<ActionTerms<'a>>,
    window: std::ops::Range<usize>,
    suspended: BTreeSet<(usize, usize)>,
    delisted: BTreeMap<usize, NaiveDate>,
    pauses: BTreeMap<usize, NaiveDate>,
}

struct ActionTerms<'a> {
    source: &'a Action,
    code: usize,
    pay_date: Option<NaiveDate>,
    list_date: NaiveDate,
    basis: i128,
    cash_decimal: i128,
    cash_legacy: f64,
    bonus_legacy: f64,
    reverse_ratio: Option<i128>,
}

fn calendar_instrument(codes: &BTreeMap<&str, usize>, code: &str) -> Result<usize> {
    codes
        .get(code)
        .copied()
        .ok_or_else(|| invalid(format!("Stock cash instrument absent: {code}")))
}

impl<'a> Prepared<'a> {
    fn new(input: &'a Input, explicit_orders: bool) -> Result<Self> {
        // Reading the only accepted execution-unit variant binds this replay to
        // deterministic symbol-ordered valuation and board-specific order sizes.
        let ExecutionUnits::AShareBoardV1 = input.execution_units;
        if !positive(input.initial_cash)
            || !positive(input.cost_multiple)
            || !explicit_orders && !matches!(input.delay, 1 | 2)
            || input
                .slippage_bps
                .is_some_and(|value| !(0.0..10000.0).contains(&value))
            || input.dividend_income && input.withdrawal
            || matches!(input.policy, Policy::CoreCash | Policy::TaxAware) && !input.dividend_income
            || (input.policy == Policy::TaxAware) != input.trailing_yields.is_some()
        {
            return Err(invalid("Unsupported stock cash account contract"));
        }
        let days: Vec<_> = input
            .sessions
            .iter()
            .map(|value| date(value))
            .collect::<Result<_>>()?;
        let minimum_sessions = if explicit_orders { 1 } else { 2 };
        if days.len() < minimum_sessions || days.windows(2).any(|pair| pair[0] >= pair[1]) {
            return Err(invalid(
                "Stock cash calendar must contain ordered unique sessions",
            ));
        }
        let begin = date(&input.start)?;
        let end = date(&input.end)?;
        let window =
            days.partition_point(|day| *day < begin)..days.partition_point(|day| *day <= end);
        if window.len() < minimum_sessions {
            return Err(invalid("Insufficient stock cash account calendar"));
        }
        let code_ids: BTreeMap<_, _> = input.codes.iter().map(String::as_str).zip(0..).collect();
        if code_ids.len() != input.codes.len()
            || code_ids.contains_key("")
            || code_ids.is_empty()
            || input.prices().len() != days.len()
            || input.prices().iter().any(|row| row.len() != code_ids.len())
        {
            return Err(invalid(
                "Stock cash market axes do not match calendar and instruments",
            ));
        }
        let mut sorted_codes: Vec<_> = code_ids.values().copied().collect();
        if input.trend_market.is_some() { sorted_codes.sort_by(|a,b| input.compare_carriers(*a,*b)); }
        let mut stocks = vec![false; code_ids.len()];
        for code in &input.stocks {
            let index = calendar_instrument(&code_ids, code)?;
            if std::mem::replace(&mut stocks[index], true) {
                return Err(invalid(format!("Duplicate stock classification: {code}")));
            }
        }
        let dates = |values: &BTreeMap<String, String>| -> Result<BTreeMap<_, _>> {
            values
                .iter()
                .map(|(code, raw)| Ok((calendar_instrument(&code_ids, code)?, date(raw)?)))
                .collect()
        };
        let delisted = dates(input.delist_dates())?;
        let pauses = dates(&input.pauses)?;
        let mut suspended = BTreeSet::new();
        for (session, symbol) in &input.suspensions {
            let index = calendar_member(&input.sessions, session).map_err(|_| {
                invalid(format!(
                    "Stock cash suspension date is outside market sessions: {session}"
                ))
            })?;
            suspended.insert((index, calendar_instrument(&code_ids, symbol)?));
        }
        let mut formations = BTreeMap::<_, Vec<_>>::new();
        let has_priorities =
            input.dividend_income && input.targets.iter().any(|target| target.priority.is_some());
        for target in &input.targets {
            let day = calendar_member(&input.sessions, &target.formation_date).map_err(|_| {
                invalid(format!(
                    "Stock cash target outside the session calendar: {}",
                    target.formation_date
                ))
            })?;
            let code = calendar_instrument(&code_ids, &target.ts_code)?;
            if !target.target_weight.is_finite()
                || target.target_weight < 0.0
                || has_priorities && target.priority.is_none()
            {
                return Err(invalid(format!(
                    "Invalid stock cash target: {}/{}",
                    target.formation_date, target.ts_code
                )));
            }
            formations.entry(day).or_default().push((code, target));
        }
        for group in formations.values_mut() {
            let mut seen = BTreeSet::new();
            let mut priorities = BTreeSet::new();
            if group.iter().any(|(code, target)| {
                !seen.insert(*code) || has_priorities && !priorities.insert(target.priority)
            }) || group
                .iter()
                .map(|(_, target)| target.target_weight)
                .sum::<f64>()
                > 1.0 + 1e-9
                || input.policy == Policy::CoreCash
                    && !group
                        .iter()
                        .any(|(_, target)| target.ts_code == "510880.SH")
            {
                return Err(invalid(
                    "Duplicate or invalid long-only stock cash formation",
                ));
            }
            group.sort_by(|(a, left), (b, right)| {
                if has_priorities {
                    left.priority.cmp(&right.priority)
                } else {
                    right
                        .target_weight
                        .partial_cmp(&left.target_weight)
                        .unwrap()
                }
                .then_with(|| input.compare_carriers(*a, *b))
            });
        }
        let mut events: Vec<_> = days.iter().map(|_| CalendarEvents::default()).collect();
        let mut terms = Vec::with_capacity(input.market_actions().len());
        let mut seen = BTreeSet::new();
        for action in input.market_actions() {
            let unsupported = || {
                invalid(format!(
                    "Unresolved or unsupported stock cash action: {}",
                    action.event_id
                ))
            };
            if action.event_id.is_empty()
                || !seen.insert(&action.event_id)
                || action.action_type.as_deref().is_some_and(|kind| {
                    !matches!(
                        kind,
                        "cash_dividend" | "cash_or_bonus" | "etf_reverse_split"
                    )
                })
            {
                return Err(unsupported());
            }
            let code = calendar_instrument(&code_ids, &action.ts_code)?;
            let record = date(&action.record_date)?;
            let ex = date(&action.ex_date)?;
            let pay_date = action.pay_date.as_deref().map(date).transpose()?;
            let pay_session = action.pay_session.as_deref().map(date).transpose()?;
            let list_date = action
                .share_available_date
                .as_deref()
                .map(date)
                .transpose()?
                .unwrap_or(ex);
            let cash_decimal = decimal(&action.cash_per_share.to_string())?;
            let bonus_decimal = decimal(&action.taxable_bonus_per_share.to_string())?;
            let cash_legacy = action.cash_per_share.as_f64().ok_or_else(unsupported)?;
            let bonus_legacy = action
                .taxable_bonus_per_share
                .as_f64()
                .ok_or_else(unsupported)?;
            if record >= ex
                || cash_decimal < 0
                || bonus_decimal < 0
                || !action.share_ratio.is_finite()
                || action.share_ratio < 0.0
                || action.share_ratio > 0.0
                    && (!stocks[code] || action.share_available_date.is_none() || list_date < ex)
            {
                return Err(unsupported());
            }
            let reverse_ratio = if action.action_type.as_deref() == Some("etf_reverse_split") {
                let ratio = decimal(action.conversion_ratio.as_deref().ok_or_else(unsupported)?)?;
                let adjacent = days
                    .binary_search(&record)
                    .ok()
                    .zip(days.binary_search(&ex).ok())
                    .is_some_and(|(record, ex)| record + 1 == ex);
                let hashes = action
                    .source_sha256
                    .as_deref()
                    .zip(action.conversion_confirmation_sha256.as_deref());
                if !input.dividend_income
                    || stocks[code]
                    || !adjacent
                    || !(0..DECIMAL_UNIT).contains(&ratio)
                    || ratio == 0
                    || pay_date.is_some()
                    || pay_session.is_some()
                    || cash_decimal != 0
                    || bonus_decimal != 0
                    || action.share_ratio != 0.0
                    || action.conversion_rounding.as_deref() != Some("ceil_funded_by_manager")
                    || !action
                        .source_ref
                        .as_deref()
                        .is_some_and(|value| value.starts_with("https://"))
                    || !hashes.is_some_and(|(pre, post)| {
                        pre != post && [pre, post].into_iter().all(valid_hash)
                    })
                    || input.market_actions().iter().any(|other| {
                        !std::ptr::eq(action, other)
                            && action.ts_code == other.ts_code
                            && action.ex_date == other.ex_date
                    })
                {
                    return Err(unsupported());
                }
                Some(ratio)
            } else {
                let (Some(pay_date), Some(pay_session)) = (pay_date, pay_session) else {
                    return Err(unsupported());
                };
                let expected = days.partition_point(|day| *day < pay_date);
                if pay_date < ex
                    || days.get(expected).copied().unwrap_or(pay_date) != pay_session
                    || action.conversion_ratio.is_some()
                    || action.conversion_rounding.is_some()
                {
                    return Err(unsupported());
                }
                None
            };
            for (kind, effective) in [Some(record), Some(ex), pay_session]
                .into_iter()
                .enumerate()
            {
                let Some(effective) = effective else {
                    continue;
                };
                match days.binary_search(&effective) {
                    Ok(day) => {
                        let event = &mut events[day];
                        match kind {
                            0 => &mut event.record,
                            1 => &mut event.ex,
                            _ => &mut event.pay,
                        }
                        .push(terms.len());
                    }
                    Err(index) if index > 0 && index < days.len() => return Err(unsupported()),
                    Err(_) => {}
                }
            }
            terms.push(ActionTerms {
                source: action,
                code,
                pay_date,
                list_date,
                basis: cash_decimal
                    .checked_add(bonus_decimal)
                    .ok_or_else(unsupported)?,
                cash_decimal,
                cash_legacy,
                bonus_legacy,
                reverse_ratio,
            });
        }
        let valuation_halts = input.valuation_halts.iter().map(|(day, code)| Ok((
            calendar_member(&input.sessions, day).map_err(|_| invalid("Invalid valuation halt session"))?,
            calendar_instrument(&code_ids, code)?,
        ))).collect::<Result<_>>()?;
        Ok(Self {
            trend: input.trend_market.as_deref(),
            clock: input.opening_clock,
            valuation_halts,
            days,
            code_ids,
            stocks,
            sorted_codes,
            formations,
            events,
            terms,
            window,
            suspended,
            delisted,
            pauses,
        })
    }
}

#[derive(Clone, Copy)]
struct Lot {
    id: u64,
    quantity: i64,
    acquired: NaiveDate,
    available: NaiveDate,
    taxable: f64,
}

#[derive(Default)]
struct Security {
    lots: Vec<Lot>,
    mark: Option<f64>,
}

impl Security {
    fn quantity(&self) -> i64 {
        self.lots.iter().map(|lot| lot.quantity).sum()
    }

    fn sellable_quantity(&self, day: NaiveDate) -> i64 {
        self.lots.iter().filter(|lot| lot.available <= day).map(|lot| lot.quantity).sum()
    }
}

#[derive(Default)]
struct Entitlement {
    record: Vec<(u64, i64)>,
    cash: f64,
    recognized: bool,
    paid: bool,
}

fn tax_band(acquired: NaiveDate, sale: NaiveDate) -> i128 {
    if acquired
        .checked_add_months(Months::new(1))
        .is_some_and(|month| sale <= month)
    {
        2
    } else if acquired
        .checked_add_months(Months::new(12))
        .is_some_and(|year| sale <= year)
    {
        1
    } else {
        0
    }
}

struct TaxLot {
    acquired: NaiveDate,
    available: NaiveDate,
    quantity: i64,
    dividends: Vec<usize>,
}

#[derive(Default)]
struct TaxBook {
    lots: BTreeMap<usize, Vec<TaxLot>>,
    order: Vec<usize>,
    pending: Vec<(usize, i128)>,
    payable: i128,
}

impl TaxBook {
    fn acquire(&mut self, code: usize, acquired: NaiveDate, available: NaiveDate, quantity: i64) {
        self.lots
            .entry(code)
            .or_insert_with(|| {
                self.order.push(code);
                Vec::new()
            })
            .push(TaxLot {
                acquired,
                available,
                quantity,
                dividends: Vec::new(),
            });
    }

    fn assess<'a>(
        &mut self,
        terms: &[ActionTerms<'a>],
        rows: &mut Vec<TaxRow<'a>>,
        code: usize,
        symbol: &'a str,
        day: NaiveDate,
        date: &'a str,
        next_session: Option<&'a str>,
        target_id: Option<&str>,
        mut remaining: i64,
    ) -> Result<f64> {
        let lots = self
            .lots
            .get_mut(&code)
            .ok_or_else(|| invalid(format!("Absent tax lots for {date}/{symbol}")))?;
        let mut assessment = 0_i128;
        for lot in lots.iter_mut() {
            if remaining == 0 {
                break;
            }
            if lot.available > day {
                continue;
            }
            let used = remaining.min(lot.quantity);
            let rate = tax_band(lot.acquired, day);
            for &event in &lot.dividends {
                let item = &terms[event];
                let amount = round_cents(item.basis, used, rate)?;
                if amount > 0 {
                    self.pending.push((rows.len(), amount));
                    assessment = assessment
                        .checked_add(amount)
                        .ok_or_else(|| invalid("Stock cash tax assessment overflow"))?;
                }
                rows.push(TaxRow {
                    trade_date: date,
                    ts_code: symbol,
                    acquired: lot.acquired.to_string(),
                    quantity: used,
                    taxable_per_share: decimal_value(item.basis),
                    rate: rate as f64 / 10.0,
                    tax_cny: cents_value(amount),
                    target_id: target_id.map(str::to_owned),
                    deferred: Some(DeferredTax {
                        event_id: &item.source.event_id,
                        deduction_due_date: next_session,
                        collection_date: None,
                    }),
                });
            }
            lot.quantity -= used;
            remaining -= used;
        }
        if remaining != 0 {
            return Err(invalid(format!(
                "Stock net sale exceeds available tax lots: {date}/{symbol}"
            )));
        }
        lots.retain(|lot| lot.quantity > 0);
        self.payable = self
            .payable
            .checked_add(assessment)
            .ok_or_else(|| invalid("Stock cash tax payable overflow"))?;
        Ok(cents_value(assessment))
    }

    fn collect<'a>(&mut self, date: &'a str, cash: f64, rows: &mut [TaxRow<'a>]) -> Result<f64> {
        if self.pending.is_empty() {
            return Ok(0.0);
        }
        let budget = cash + 1e-6;
        let mut collected = 0_i128;
        let mut remaining = Vec::new();
        for (row, amount) in self.pending.drain(..) {
            let tax = rows[row]
                .deferred
                .as_mut()
                .ok_or_else(|| invalid("Stock cash tax collection row missing"))?;
            let due = collected.checked_add(amount)
                .ok_or_else(|| invalid("Stock cash tax collection overflow"))?;
            if tax.deduction_due_date.is_some_and(|due| due <= date) && cents_value(due) <= budget {
                collected = due;
                tax.collection_date = Some(date);
            } else {
                remaining.push((row, amount));
            }
        }
        self.pending = remaining;
        self.payable -= collected;
        Ok(cents_value(collected))
    }

    fn potential(&self, day: NaiveDate, terms: &[ActionTerms<'_>]) -> Result<f64> {
        let mut total = 0.0;
        for code in &self.order {
            for lot in &self.lots[code] {
                let rate = tax_band(lot.acquired, day);
                let mut subtotal = 0.0;
                for &event in &lot.dividends {
                    subtotal += cents_value(round_cents(terms[event].basis, lot.quantity, rate)?);
                }
                total += subtotal;
            }
        }
        Ok(total)
    }
}

#[derive(Clone, Copy)]
struct Request {
    code: usize,
    weight: Option<f64>,
    rank: f64,
    sale: Option<i64>,
    reason: &'static str,
    invest_cash: bool,
    declared: Option<(i64, OrderPrice)>,
}

impl Request {
    fn forced(self) -> bool {
        self.sale.is_some()
    }
}

impl Prepared<'_> {
    fn requests(
        &self,
        input: &Input,
        formation: Option<usize>,
        held: &BTreeMap<usize, i64>,
    ) -> Result<Vec<Request>> {
        let group =
            if input.policy == Policy::DailyCarry {
                let prior = formation
                    .and_then(|day| self.formations.range(..=day).next_back())
                    .map(|(_, group)| group);
                Some(prior.ok_or_else(|| {
                    invalid("Daily carry has no target known before cohort entry")
                })?)
            } else {
                formation.and_then(|day| self.formations.get(&day))
            };
        let Some(group) = group else {
            return Ok(Vec::new());
        };
        let daily = input.policy == Policy::DailyCarry;
        let mut requests = Vec::with_capacity(group.len() + held.len());
        let mut seen = BTreeSet::new();
        for (rank, (code, target)) in group.iter().enumerate() {
            let weight = target.target_weight;
            requests.push(Request {
                code: *code,
                weight: Some(weight),
                rank: if daily { -weight } else { rank as f64 },
                sale: None,
                reason: if daily {
                    "exact_base_daily_target"
                } else {
                    "frozen_formation"
                },
                invest_cash: input.policy == Policy::CoreCash
                    && target.ts_code == "510880.SH"
                    && weight == 1.0,
                declared: None,
            });
            seen.insert(*code);
        }
        requests.extend(
            held.keys()
                .filter(|code| !seen.contains(code))
                .map(|&code| Request {
                    code,
                    weight: Some(0.0),
                    rank: if daily { 0.0 } else { 999999.0 },
                    sale: None,
                    reason: if daily {
                        "exact_base_daily_target"
                    } else {
                        "target_out_exit"
                    },
                    invest_cash: false,
                    declared: None,
                }),
        );
        Ok(requests)
    }

    fn is_delisted(&self, day: usize, code: usize) -> bool {
        self.delisted.get(&code).is_some_and(|end| *end <= self.days[day])
    }

    fn block(&self, day: usize, code: usize, quote: Quote, buy: bool, modeled: bool) -> &'static str {
        if self.is_delisted(day, code) {
            return "delisted";
        }
        if self.suspended.contains(&(day, code)) || self.trend.is_some_and(|m| m.halt_status[day][code] != 0) {
            return "suspended";
        }
        let Some(open) = quote.open.filter(|price| positive(*price)) else {
            return "missing_execution_quote";
        };
        if self.clock.legacy() && !quote.volume.is_some_and(positive) {
            return "zero_volume";
        }
        if !quote.adv20.is_some_and(positive) {
            return "missing_prior_liquidity";
        }
        if let Some(trend) = self.trend {
            match trend.limit_status[day][code] {
                1 => {
                    let (Some(up), Some(down)) = (quote.up_limit, quote.down_limit) else { return "missing_native_limit" };
                    if (modeled && (open < down || open > up))
                        || (!modeled && (buy && open >= up || !buy && open <= down)) {
                        return "stock_price_limit";
                    }
                }
                2 => {}
                _ => return "missing_native_limit",
            }
        } else if self.stocks[code] {
            match (quote.up_limit, quote.down_limit) {
                (Some(up), Some(down)) if up.is_finite() && down.is_finite() => {
                    if open >= up - 1e-6 || open <= down + 1e-6 {
                        return "stock_price_limit";
                    }
                }
                _ => return "missing_native_limit",
            }
        } else if let Some(reference) = quote.pre_close.filter(|value| positive(*value)) {
            if (open / reference - 1.0).abs() >= 0.095 {
                return "conservative_fund_band";
            }
        } else {
            return "missing_fund_reference";
        }
        ""
    }

    fn mark(
        &self,
        index: usize,
        code: usize,
        symbol: &str,
        quote: Quote,
        previous: Option<f64>,
    ) -> Result<f64> {
        if self.is_delisted(index, code) {
            return Ok(0.0);
        }
        if let Some(price) = quote.close.filter(|price| positive(*price)) {
            return Ok(price);
        }
        if !self.clock.legacy() && (self.valuation_halts.contains(&(index, code)) || self.trend.is_some_and(|m| m.halt_status[index][code] == 2)) {
            if let Some(price) = quote.open.filter(|p| positive(*p)).or(previous) {
                return Ok(price);
            }
        }
        let day = self.days[index];
        if let Some(price) = previous {
            if self.suspended.contains(&(index, code))
                || self.pauses.get(&code).is_some_and(|date| *date <= day)
            {
                return Ok(price);
            }
        }
        Err(invalid(format!(
            "Unexplained held stock cash quote gap: {day}/{symbol}"
        )))
    }
}

#[derive(Clone, Copy)]
struct Units {
    minimum: i64,
    step: i64,
    maximum: i64,
}

impl Units {
    fn for_symbol(symbol: &str) -> Self {
        if symbol.ends_with(".SH") && (symbol.starts_with("688") || symbol.starts_with("689")) {
            Self {
                minimum: 200,
                step: 1,
                maximum: 50_000,
            }
        } else {
            Self {
                minimum: 100,
                step: 100,
                maximum: i64::MAX,
            }
        }
    }

    fn floor(self, shares: f64) -> Result<i64> {
        let lots = (shares / self.step as f64).floor().max(0.0);
        if !lots.is_finite() || lots >= (i64::MAX / self.step) as f64 {
            return Err(invalid(
                "Stock cash quantity exceeds its checked share range",
            ));
        }
        Ok(lots as i64 * self.step)
    }

    fn buy(self, shares: i64) -> i64 {
        let quantity = (shares.max(0) / self.step * self.step).min(self.maximum);
        if quantity >= self.minimum {
            quantity
        } else {
            0
        }
    }

    fn sell(self, shares: i64, available: i64) -> i64 {
        let quantity = shares.min(available).min(self.maximum);
        if quantity >= available {
            quantity
        } else {
            self.buy(quantity)
        }
    }
}

#[derive(Clone, Copy)]
struct Costs {
    early_transfer: Option<(StockExchange, f64)>,
    multiple: f64,
    statutory_fixed: bool,
    slippage: f64,
}

impl Costs {
    fn for_code(self, input: &Input, code: usize) -> Self {
        Self { early_transfer: input.trend_market.as_ref().map(|m| {
            let i = &m.instruments[code]; (i.exchange, i.face_value)
        }), ..self }
    }

    fn fee(self, notional: f64, day: NaiveDate, is_stock: bool, sale: bool, shares: i64) -> f64 {
        if notional <= 0.0 {
            return 0.0;
        }
        let stamp = if is_stock && sale {
            notional
                * if day < NaiveDate::from_ymd_opt(2023, 8, 28).unwrap() {
                    0.001
                } else {
                    0.0005
                }
        } else {
            0.0
        };
        let transfer = if let Some((exchange, face)) = self.early_transfer.filter(|_| day < NaiveDate::from_ymd_opt(2015, 8, 1).unwrap()) {
            match exchange {
                StockExchange::SSE => shares.unsigned_abs() as f64 * face * 0.0003,
                StockExchange::SZSE => notional * 0.0000255,
            }
        } else if is_stock {
            notional
                * if day < NaiveDate::from_ymd_opt(2022, 4, 29).unwrap() {
                    0.00002
                } else {
                    0.00001
                }
        } else {
            0.0
        };
        if self.statutory_fixed {
            (notional * 0.001 * self.multiple).max(5.0) + stamp + transfer
        } else {
            self.multiple * ((notional * 0.001).max(5.0) + stamp + transfer)
        }
    }

    fn target(
        self,
        day: NaiveDate,
        stock: bool,
        units: Units,
        price: f64,
        allocation: f64,
    ) -> Result<i64> {
        let mut target = units.floor(allocation / price)?;
        if target < units.minimum {
            return Ok(0);
        }
        let price = price * (1.0 + self.slippage);
        while target > 0 {
            let notional = target as f64 * price;
            if notional + self.fee(notional, day, stock, false, target)
                <= allocation + 1e-8
            {
                return Ok(target);
            }
            target -= units.step;
            if target < units.minimum {
                return Ok(0);
            }
        }
        Ok(target)
    }

    fn affordable_order(
        self,
        market: &Prepared<'_>,
        index: usize,
        code: usize,
        units: Units,
        ceiling: i64,
        price: f64,
        cash: f64,
    ) -> i64 {
        let budget = cash + 1e-8;
        let cash_lots = (budget / price / units.step as f64).ceil() as i64;
        let mut high = (units.buy(ceiling) / units.step).min(cash_lots);
        let mut low = 0;
        while low < high {
            let width = high - low;
            let middle = low + width / 2 + width % 2;
            let notional = (middle * units.step) as f64 * price;
            if notional + self.fee(notional, market.days[index], market.stocks[code], false, middle * units.step)
                <= budget
            {
                low = middle;
            } else {
                high = middle - 1;
            }
        }
        units.buy(low * units.step)
    }
}

/// Lot rounding and the commission minimum make total debit a monotone step function.
pub(crate) struct OpeningBuy {
    pub code: usize, pub shares: i64, pub price: f64,
    pub minimum: i64, pub step: i64, pub weight: f64, pub new_slot: bool,
}

pub(crate) fn allocate_buys(mut basket: Vec<OpeningBuy>, slots: usize, cash: f64,
    fee: impl Fn(usize, i64, f64) -> f64) -> BTreeMap<usize, i64> {
    let mut weights: Vec<_> = basket.iter().filter(|b| b.new_slot).map(|b| b.weight).collect();
    weights.sort_by(|a,b| b.total_cmp(a));
    if let Some(first_excluded) = weights.get(slots) {
        // An equal-weight tie straddling the last seat leaves those seats in cash.
        basket.retain(|b| !b.new_slot || b.weight > *first_excluded);
    }
    let quantity = |b: &OpeningBuy, r: f64| {
        let q = ((b.shares / b.step) as f64 * r).floor() as i64 * b.step;
        if q >= b.minimum { q } else { 0 }
    };
    let fits = |r| {
        let mut costs: Vec<_> = basket.iter().map(|b| {
            let q = quantity(b,r); q as f64 * b.price + fee(b.code,q,b.price)
        }).collect();
        costs.sort_by(f64::total_cmp);
        costs.iter().sum::<f64>() <= cash
    };
    let mut r = 1.0;
    if !fits(r) {
        let (mut lo,mut hi) = (0.0,1.0);
        for _ in 0..56 {
            let mid = (lo + hi) * 0.5;
            if fits(mid) { lo = mid; } else { hi = mid; }
        }
        r = lo;
    }
    basket.iter().map(|b| (b.code,quantity(b,r))).collect()
}

use OrderSide as Side;

#[derive(Default)]
struct History(Vec<HistoryEntry>);

struct HistoryEntry {
    day: usize,
    code: usize,
    side: Side,
}

impl History {
    fn add(&mut self, entry: HistoryEntry, input: &Input) {
        let index = self
            .0
            .iter()
            .position(|previous| {
                previous.day < entry.day
                    || previous.day == entry.day && input.compare_carriers(previous.code,entry.code).is_lt()
            })
            .unwrap_or(self.0.len());
        self.0.insert(index, entry);
        self.0.truncate(200);
    }

    fn deferral(
        &self,
        day: usize,
        code: usize,
        side: Side,
        notional: f64,
        forced: bool,
    ) -> &'static str {
        if forced {
            return "";
        }
        if notional < 500.0 {
            return "below_min_notional";
        }
        if notional < 2000.0 {
            let (mut date, mut rank) = (day, 0);
            for entry in &self.0 {
                if entry.day >= day {
                    continue;
                }
                if entry.day != date {
                    rank += 1;
                    date = entry.day;
                }
                if rank > 3 {
                    break;
                }
                if entry.code == code && entry.side != side {
                    return "adjacent_reversal_cooldown";
                }
            }
        }
        ""
    }
}

#[derive(Default)]
struct DayFinancials {
    costs: f64,
    settlement: f64,
    signed_notional: f64,
    traded: f64,
    forced_sales: usize,
    fills: BTreeMap<usize, InstrumentFill>,
    adjustments: BTreeMap<usize, i64>,
    attribution: BTreeMap<usize, f64>,
}

#[derive(Default)]
struct InstrumentFill {
    quantity: i64,
    legacy_price: f64,
    used_capacity: i64,
    signed_notional: f64,
    traded_cny: f64,
    trade_count: usize,
}

fn post_action<'a>(
    book: &mut Book<'a>,
    terms: &ActionTerms<'a>,
    event: &Entitlement,
    day: &'a str,
    phase: &'static str,
    shares: i64,
    remainder: Option<f64>,
    mixed: bool,
    stock: bool,
) {
    let source = terms.source;
    book.corporate_actions.push(Posting {
        trade_date: day,
        event_id: &source.event_id,
        ts_code: &source.ts_code,
        phase,
        cash: event.cash,
        shares,
        dividend: mixed.then(|| DividendPosting {
            record_date: &source.record_date,
            ex_date: &source.ex_date,
            pay_date: source.pay_date.as_deref(),
            pay_session: source.pay_session.as_deref(),
            source_ref: source.source_ref.as_deref(),
            distribution_type: source.distribution_type.as_deref(),
            entitled_quantity: event.record.iter().map(|(_, qty)| qty).sum(),
            security_type: if stock { "stock" } else { "etf" },
        }),
        remainder: Some(Remainder {
            fractional_share_lower_bound_loss: remainder,
        }),
        reverse: None,
    });
}

fn settle_entitlement(
    event: &mut Entitlement,
    cash: &mut f64,
    receivable: &mut f64,
    totals: &mut DayFinancials,
) {
    *cash += event.cash;
    totals.settlement += event.cash;
    *receivable -= event.cash;
    event.paid = true;
}

fn affected_issue(issue: &Issue, positions: &[Position<'_>], sessions: &[String]) -> bool {
    let Some((first, last)) = sessions.first().zip(sessions.last()) else {
        return false;
    };
    let positions = positions.iter().filter(|row| row.ts_code == issue.ts_code);
    if let Some(record) = &issue.record_date {
        if record < first || record > last {
            return false;
        }
        let index = sessions.partition_point(|day| day <= record) - 1;
        return positions
            .into_iter()
            .any(|row| row.trade_date == sessions[index] && row.position_after > 0);
    }
    if let Some(ex) = &issue.ex_date {
        if ex < first || ex > last {
            return false;
        }
        if issue.exposure_basis.as_deref() == Some("ownership_at_delisting") {
            let mut prior = 0;
            for row in positions {
                if row.trade_date == ex && row.position_after > 0 {
                    return true;
                }
                if row.trade_date < ex.as_str() {
                    prior = row.position_after;
                }
            }
            return prior > 0;
        }
        return positions
            .into_iter()
            .any(|row| row.trade_date <= ex.as_str() && row.position_after > 0);
    }
    positions.into_iter().any(|row| row.position_after > 0)
}

fn slippage_block(reason: &str) -> &'static str {
    match reason {
        "" => "",
        "stock_price_limit" => "slippage_stock_price_limit",
        "conservative_fund_band" => "slippage_conservative_fund_band",
        _ => "slippage_missing_execution_quote",
    }
}

pub(crate) type ExecutionOmission<'a> = dyn Fn(&str, &str, bool) -> bool + 'a;

pub fn replay(input: &Input) -> Result<Book<'_>> {
    replay_with_omission(input, &|_, _, _| false)
}

pub(crate) fn form_orders(input: &Input) -> Result<Vec<StrategyOrder>> {
    let mut orders = Vec::new();
    replay_account(input, OrderSource::Form(&mut orders), &|_, _, _| false)?;
    Ok(orders)
}

pub(crate) fn validate_formed_orders(input: &Input, orders: &[StrategyOrder]) -> Result<()> {
    let market = Prepared::new(input, false)?;
    index_funded_orders(input, orders, &market.window)?;
    if orders.iter().any(|order| order.price.limit().is_some()) {
        return Err(invalid("Historical stock orders require market-open requests"));
    }
    Ok(())
}

pub(crate) fn replay_formed_orders<'a>(input: &'a Input, orders: &[StrategyOrder]) -> Result<Book<'a>> {
    replay_account(input, OrderSource::Formed(orders), &|_, _, _| false)
}

/// Replay one independently funded, long-only account against the supplied
/// market data. Unfilled shares expire at the end of their opening auction.
pub fn replay_orders<'a>(input: &'a Input, orders: &[StrategyOrder]) -> Result<Book<'a>> {
    replay_account(input, OrderSource::Frozen(orders, None), &|_, _, _| false)
}

pub(crate) fn replay_orders_with_formation<'a>(
    input: &'a Input,
    orders: &[StrategyOrder],
    rules: &FormationOrderRules,
) -> Result<Book<'a>> {
    replay_account(input, OrderSource::Frozen(orders, Some(rules)), &|_, _, _| false)
}

type DailyOrders<'a> = dyn FnMut(&OpeningState<'_>) -> Result<Vec<StrategyOrder>> + 'a;

enum OrderSource<'a> {
    Targets,
    Form(&'a mut Vec<StrategyOrder>),
    Formed(&'a [StrategyOrder]),
    Frozen(&'a [StrategyOrder], Option<&'a FormationOrderRules>),
    Daily(&'a mut DailyOrders<'a>),
}

pub(crate) fn replay_order_days<'a>(
    input: &'a Input,
    mut next_orders: impl FnMut(&OpeningState<'_>) -> Result<Vec<StrategyOrder>>,
) -> Result<Book<'a>> {
    replay_account(input, OrderSource::Daily(&mut next_orders), &|_, _, _| false)
}

/// Validate the daily market, account terms and explicit order schedule
/// before funding the account.
pub fn validate_orders(input: &Input, orders: &[StrategyOrder]) -> Result<()> {
    validate_frozen_orders(input, orders, None)
}

pub(crate) fn validate_orders_with_formation(
    input: &Input,
    orders: &[StrategyOrder],
    rules: &FormationOrderRules,
) -> Result<()> {
    validate_frozen_orders(input, orders, Some(rules))
}

fn validate_frozen_orders(
    input: &Input,
    orders: &[StrategyOrder],
    rules: Option<&FormationOrderRules>,
) -> Result<()> {
    let market = Prepared::new(input, true)?;
    let days = index_orders(input, orders, &market.window)?;
    if let Some(rules) = rules {
        FormationOrderSchedule::new(input, rules)?.require_order_days(input, days.keys().copied())?;
    }
    if let Some(terms) = input.share_exchange {
        ExchangeState::new(terms, &market, input)?;
    }
    Ok(())
}

pub(crate) fn replay_with_omission<'a>(
    input: &'a Input,
    omit: &ExecutionOmission<'_>,
) -> Result<Book<'a>> {
    replay_account(input, OrderSource::Targets, omit)
}

fn replay_account<'a>(
    input: &'a Input,
    source: OrderSource<'_>,
    omit: &ExecutionOmission<'_>,
) -> Result<Book<'a>> {
    let explicit_orders = matches!(source, OrderSource::Frozen(..) | OrderSource::Daily(..));
    let market = Prepared::new(input, explicit_orders)?;
    let (mut formed, mut expected) = (None, None);
    let (frozen, mut daily, history_rules) = match source {
        OrderSource::Targets => (None, None, None),
        OrderSource::Form(orders) => {
            formed = Some(orders);
            (None, None, None)
        }
        OrderSource::Formed(orders) => {
            index_funded_orders(input, orders, &market.window)?;
            expected = Some(orders.iter());
            (None, None, None)
        }
        OrderSource::Frozen(orders, rules) => (
            Some(index_orders(input, orders, &market.window)?),
            None,
            rules.map(|rules| FormationOrderSchedule::new(input, rules)).transpose()?,
        ),
        OrderSource::Daily(next_orders) => {
            check_order_contract(input)?;
            (None, Some(next_orders), None)
        }
    };
    if let Some((rules, days)) = history_rules.as_ref().zip(frozen.as_ref()) {
        rules.require_order_days(input, days.keys().copied())?;
    }
    let mixed = input.dividend_income;
    let costs = Costs {
        early_transfer: None,
        multiple: input.cost_multiple,
        statutory_fixed: mixed || input.statutory_fixed,
        slippage: input.slippage_bps.map_or(
            if mixed {
                0.0005 * input.cost_multiple
            } else {
                0.0
            },
            |bps| bps / 10000.0,
        ),
    };
    let reserve = if input.withdrawal {
        input.initial_cash * 0.08
    } else {
        0.0
    };
    let capture_prices = mixed || input.slippage_bps.is_some() || explicit_orders;
    let (mut cash, mut last_nav, mut receivable) = (input.initial_cash, input.initial_cash, 0.0);
    let (mut total_withdrawals, mut previous_month) = (0.0, None);
    let mut securities: BTreeMap<usize, Security> = BTreeMap::new();
    let mut entitlements: Vec<_> = market
        .terms
        .iter()
        .map(|_| Entitlement::default())
        .collect();
    let mut tax_book = TaxBook::default();
    let mut book = if explicit_orders {
        Book::empty_order_book(input)
    } else {
        Book::default()
    };
    let mut exchange = input
        .share_exchange
        .map(|proof| ExchangeState::new(proof, &market, input))
        .transpose()?;
    if exchange.is_some() {
        book.share_exchange_ledger = Some(Vec::new());
    }
    let mut history = History::default();
    let mut observations = VecDeque::with_capacity(if explicit_orders { 0 } else { input.delay });
    let mut next_lot = 0;
    let first = market.days[market.window.start];
    let issue_days: Vec<_> = input
        .market_issues()
        .iter()
        .map(|issue| {
            if !matches!(
                issue.exposure_basis.as_deref(),
                None | Some("ownership_at_delisting")
            ) {
                return Err(invalid(format!(
                    "Unsupported stock cash action exposure basis: {}",
                    issue.ts_code
                )));
            }
            for day in [&issue.record_date, &issue.ex_date, &issue.pay_date]
                .into_iter()
                .flatten()
            {
                date(day)?;
            }
            Ok((issue.ex_date.as_deref(), issue))
        })
        .collect::<Result<_>>()?;
    let mut any_ex_entitlement = false;
    let mut prior_orders_start = 0;
    for index in market.window.clone() {
        let day = market.days[index];
        let date = input.sessions[index].as_str();
        let next_session = input.sessions.get(index + 1).map(String::as_str);
        let next_day = market
            .days
            .get(index + 1)
            .copied()
            .unwrap_or(NaiveDate::MAX);
        let formation = index.checked_sub(input.delay);
        let historical_formation = history_rules.as_ref().and_then(|rules| rules.formation(index));
        let formation_date = if explicit_orders {
            historical_formation.map_or(date, |(formed, _)| input.sessions[formed].as_str())
        } else {
            formation.map_or("1677-09-21", |formation| &input.sessions[formation])
        };
        let schedule = &market.events[index];
        let before: BTreeMap<_, _> = securities
            .iter()
            .map(|(&code, security)| (code, security.quantity()))
            .filter(|(_, shares)| *shares > 0)
            .collect();
        if !mixed {
            for &(effective, issue) in &issue_days {
                if effective == Some(date)
                    && market
                        .code_ids
                        .get(issue.ts_code.as_str())
                        .is_some_and(|code| before.contains_key(code))
                {
                    return Err(invalid(format!(
                        "Held corporate action unresolved: {date}/{}: {}",
                        issue.ts_code, issue.error
                    )));
                }
            }
        }
        let cash_before = cash;
        let payable_before = cents_value(tax_book.payable);
        let mut totals = DayFinancials::default();
        let mut exchange_day = if let Some(state) = &mut exchange {
            state.open(
                date,
                &mut securities,
                &market.terms,
                &entitlements,
                &mut totals.adjustments,
            )?
        } else {
            ExchangeDay::default()
        };
        for &id in &schedule.pay {
            let terms = &market.terms[id];
            let event = &mut entitlements[id];
            if terms.pay_date.is_some_and(|pay_date| pay_date < day)
                && event.recognized
                && !event.paid
            {
                settle_entitlement(event, &mut cash, &mut receivable, &mut totals);
                if event.cash != 0.0 || !mixed {
                    post_action(
                        &mut book,
                        terms,
                        event,
                        date,
                        "weekend_pay_open",
                        0,
                        None,
                        mixed,
                        market.stocks[terms.code],
                    );
                }
            }
        }
        let tax_paid = tax_book.collect(date, cash, &mut book.tax_ledger)?;
        cash -= tax_paid;
        let mut reverse_splits = Vec::new();
        for &id in &schedule.ex {
            let terms = &market.terms[id];
            let event = &mut entitlements[id];
            let code = terms.code;
            let record: i64 = event.record.iter().map(|(_, shares)| *shares).sum();
            if let Some(ratio) = terms.reverse_ratio {
                let security = securities.entry(code).or_default();
                if record == 0 && security.lots.is_empty() {
                    continue;
                }
                if !security
                    .lots
                    .iter()
                    .map(|lot| (lot.id, lot.quantity))
                    .eq(event.record.iter().copied())
                    || security.lots.iter().any(|lot| lot.available > day)
                {
                    return Err(invalid(format!(
                        "ETF reverse split requires unchanged available lots: {}",
                        terms.source.event_id
                    )));
                }
                reverse_splits.push(terms);
                let exact = i128::from(record).checked_mul(ratio).ok_or_else(|| {
                    invalid("ETF reverse split exceeds its checked decimal range")
                })?;
                let after =
                    i64::try_from(exact / DECIMAL_UNIT + i128::from(exact % DECIMAL_UNIT != 0))
                        .map_err(|_| {
                            invalid("ETF reverse split exceeds its checked share range")
                        })?;
                let acquired = security.lots.iter().map(|lot| lot.acquired).min().unwrap();
                security.lots.clear();
                security.lots.push(Lot {
                    id: next_lot,
                    quantity: after,
                    acquired,
                    available: day,
                    taxable: 0.0,
                });
                next_lot += 1;
                let adjustment = after - record;
                *totals.adjustments.entry(code).or_default() += adjustment;
                post_action(
                    &mut book,
                    terms,
                    event,
                    date,
                    "etf_reverse_split",
                    adjustment,
                    None,
                    mixed,
                    false,
                );
                book.corporate_actions.last_mut().unwrap().reverse = Some(ReversePosting {
                    shares_before: Some(record),
                    shares_after: Some(after),
                    conversion_ratio: terms.source.conversion_ratio.as_deref(),
                    conversion_rounding: terms.source.conversion_rounding.as_deref(),
                    source_sha256: terms.source.source_sha256.as_deref(),
                    conversion_confirmation_sha256: terms
                        .source
                        .conversion_confirmation_sha256
                        .as_deref(),
                });
                continue;
            }
            event.cash = if mixed {
                cents_value(round_cents(terms.cash_decimal, record, 10)?)
            } else {
                record as f64 * terms.cash_legacy
            };
            event.recognized = true;
            receivable += event.cash;
            *totals.attribution.entry(code).or_default() += event.cash;
            let security = securities.entry(code).or_default();
            if !mixed {
                for &(lot_id, entitlement) in &event.record {
                    let lot = security.lots.iter_mut().find(|lot| lot.id == lot_id && lot.quantity == entitlement)
                        .ok_or_else(|| invalid(format!("Trading interval between stock record and ex-date is unsupported: {}", terms.source.event_id)))?;
                    if market.stocks[code] {
                        lot.taxable += terms.cash_legacy + terms.bonus_legacy;
                    }
                }
            }
            let expected = record as f64 * terms.source.share_ratio;
            let delivered = (expected + 1e-9).floor();
            if !delivered.is_finite() || delivered >= i64::MAX as f64 {
                return Err(invalid(format!(
                    "Bonus shares exceed checked range: {}",
                    terms.source.event_id
                )));
            }
            let delivered = delivered as i64;
            let remainder = (expected - delivered as f64).max(0.0);
            // Only the stock trend shared-market contract admits the integer lower bound.
            if mixed && input.trend_market.is_none() && remainder > 1e-9 {
                return Err(invalid(format!(
                    "Fractional bonus entitlement has no verified investor treatment: {}",
                    terms.source.event_id
                )));
            }
            if delivered != 0 {
                security.lots.push(Lot {
                    id: next_lot,
                    acquired: day,
                    available: terms.list_date,
                    quantity: delivered,
                    taxable: 0.0,
                });
                next_lot += 1;
                *totals.adjustments.entry(code).or_default() += delivered;
                if mixed {
                    tax_book.acquire(code, day, terms.list_date, delivered);
                }
            }
            if record != 0 {
                any_ex_entitlement = true;
                post_action(
                    &mut book,
                    terms,
                    event,
                    date,
                    "ex_entitlement",
                    delivered,
                    Some(remainder),
                    mixed,
                    market.stocks[code],
                );
            }
        }
        let held: BTreeMap<_, _> = securities
            .iter()
            .map(|(&code, security)| (code, security.quantity()))
            .filter(|(_, shares)| *shares > 0)
            .collect();
        let daily_batch = if let Some(next_orders) = &mut daily {
            let payable = cents_value(tax_book.payable);
            let mut holdings: Vec<_> = held.iter().map(|(&code, &quantity)| OpeningHolding {
                ts_code: &input.codes[code],
                quantity,
                sellable_quantity: securities[&code].sellable_quantity(day),
            }).collect();
            if let Some(state) = exchange.as_ref().filter(|state| state.units > 0) {
                holdings.push(OpeningHolding {
                    ts_code: state.terms.rights_symbol,
                    quantity: state.units,
                    sellable_quantity: 0,
                });
            }
            let orders = next_orders(&OpeningState {
                trade_date: date,
                cash_cny: cash,
                available_cash_cny: (cash - reserve - payable).max(0.0),
                receivable_cny: receivable,
                dividend_tax_payable_cny: payable,
                holdings,
                prior_close_equity: book.daily_equity.last(),
                prior_orders: &book.orders[prior_orders_start..],
            })?;
            prior_orders_start = book.orders.len();
            for order in &orders {
                if order.trade_date != date {
                    return Err(invalid(format!("Expected orders for {date}, received {}", order.trade_date)));
                }
                check_order(order, market.code_ids.contains_key(order.ts_code.as_str()))?;
            }
            orders
        } else {
            Vec::new()
        };
        let mut requests = if explicit_orders {
            frozen
                .as_ref()
                .and_then(|orders| orders.get(&index))
                .into_iter()
                .flatten()
                .copied()
                .chain(&daily_batch)
                .map(|order| Request {
                    code: market.code_ids[order.ts_code.as_str()],
                    weight: None,
                    rank: 0.0,
                    sale: None,
                    reason: STRATEGY_ORDER_REASON,
                    invest_cash: false,
                    declared: Some((
                        if order.side == OrderSide::Buy {
                            order.quantity
                        } else {
                            -order.quantity
                        },
                        order.price,
                    )),
                })
                .collect()
        } else if input.policy == Policy::TaxAware {
            let observed = if observations.len() == input.delay {
                observations.front()
            } else {
                None
            };
            tax_aware_requests(input, &market, costs, formation, observed)?
        } else {
            market.requests(input, formation, &held)?
        };
        let month = (day.year(), day.month());
        let mut monthly_due = 0.0;
        if input.withdrawal && previous_month != Some(month) {
            let years = (day.year() - first.year() - i32::from(day.month() < first.month())).max(0);
            monthly_due = input.initial_cash * 0.04 * 1.02_f64.powf(f64::from(years)) / 12.0;
            if cash < reserve + monthly_due {
                let mut required = reserve + monthly_due - cash;
                let mut inventory: Vec<_> = held
                    .iter()
                    .map(|(&code, &shares)| {
                        (
                            code,
                            shares,
                            shares as f64 * securities[&code].mark.unwrap_or(0.0),
                        )
                    })
                    .collect();
                inventory.sort_by(|a, b| {
                    b.2.total_cmp(&a.2)
                        .then_with(|| input.codes[a.0].cmp(&input.codes[b.0]))
                });
                for (code, shares, _) in inventory {
                    let quote = input.prices()[index][code];
                    let Some(open) = (if input.opening_clock.legacy() { quote.open } else { quote.pre_close })
                        .filter(|price| positive(*price))
                    else {
                        continue;
                    };
                    let mut estimate = open * 0.997;
                    if input.slippage_bps.is_some() {
                        estimate *= 1.0 - costs.slippage;
                    }
                    let units = input.units(code);
                    let step = units.step as f64;
                    let lots = ((required + 5.0) / estimate / step).ceil();
                    let requested = units.floor(lots * step)?.max(units.minimum);
                    let quantity = units.sell(requested, shares);
                    let existing = requests.iter().position(|request| request.code == code);
                    let requested_sale =
                        if existing.is_some_and(|pos| requests[pos].weight == Some(0.0)) {
                            shares
                        } else {
                            0
                        };
                    let forced = Request {
                        code,
                        weight: None,
                        rank: 999999.0,
                        sale: Some(quantity.max(requested_sale)),
                        reason: "reserve_refill",
                        invest_cash: false,
                        declared: None,
                    };
                    if let Some(pos) = existing {
                        requests[pos] = forced;
                    } else {
                        requests.push(forced);
                    }
                    let proceeds = if input.slippage_bps.is_none() {
                        quantity as f64 * open * 0.997
                    } else {
                        quantity as f64 * estimate
                    };
                    required -= proceeds - 5.0;
                    if required <= 0.0 {
                        break;
                    }
                }
            }
        }
        let investable = (last_nav - reserve).max(0.0);
        let mut sized = Vec::with_capacity(requests.len());
        for request in requests {
            let code = request.code;
            let costs = costs.for_code(input, code);
            let old = held.get(&code).copied().unwrap_or(0);
            let quote = input.prices()[index][code];
            let units = input.units(code);
            let delta = if let Some((quantity, _)) = request.declared {
                Some(quantity)
            } else if let Some(sale) = request.sale {
                Some(-old.min(sale))
            } else if request.weight == Some(0.0) {
                Some(-old)
            } else if !input.opening_clock.legacy() {
                let cash_only = request.invest_cash;
                let requested = PreOpenView {
                    pre_close: quote.pre_close,
                    allocation: if cash_only { (cash - reserve - cents_value(tax_book.payable)).max(0.0) }
                        else { investable * request.weight.unwrap() },
                    held: if cash_only { 0 } else { old },
                    units,
                }.target_delta(costs, day, market.stocks[code])?;
                let blocked = input.trend_market.as_ref().zip(formation).is_some_and(|(m, t)| {
                    let q = m.quotes[t][code];
                    match m.limit_status[t][code] {
                        1 => !q.close.zip(q.up_limit).is_some_and(|(close, upper)| close < upper),
                        2 => false,
                        _ => true,
                    }
                });
                requested.map(|delta| if blocked { delta.min(0) } else { delta })
            } else if let Some(price) = quote.open.filter(|price| positive(*price)) {
                if request.invest_cash {
                    Some(0)
                } else {
                    Some(
                        costs.target(
                            day,
                            market.stocks[code],
                            units,
                            price,
                            investable * request.weight.unwrap(),
                        )? - old,
                    )
                }
            } else {
                None
            };
            sized.push((request, old, quote, units, delta));
        }
        if !explicit_orders {
            sized.sort_by(|(left, _, _, _, left_delta), (right, _, _, _, right_delta)| {
                (!left_delta.is_some_and(|q| q < 0))
                    .cmp(&!right_delta.is_some_and(|q| q < 0))
                    .then_with(|| left.rank.partial_cmp(&right.rank).unwrap())
                    .then_with(|| input.compare_carriers(left.code, right.code))
            });
        }
        let mut stock_fills = Vec::new();
        let mut held_slots = held.len();
        let mut buy_caps = None;
        for (sequence, (request, previous_quantity, quote, units, mut delta)) in
            sized.iter().copied().enumerate()
        {
            let code = request.code;
            let costs = costs.for_code(input, code);
            let symbol = input.codes[code].as_str();
            let stock = market.stocks[code];
            let available_cash = (cash - reserve - cents_value(tax_book.payable)).max(0.0);
            if input.trend_market.is_some() && buy_caps.is_none() && delta.is_some_and(|n| n > 0) {
                let mut basket = Vec::new();
                for &(buy, held, q, lot, size) in &sized[sequence..] {
                    let Some(n) = size.filter(|n| *n > 0) else { continue };
                    let Some(open) = q.open else { continue };
                    let price = open * (1.0 + costs.slippage);
                    if !market.block(index,buy.code,q,true,false).is_empty()
                        || !market.block(index,buy.code,Quote { open: Some(price), ..q },true,true).is_empty()
                        || !history.deferral(index,buy.code,Side::Buy,n as f64 * open,false).is_empty()
                        || omit(date,&input.codes[buy.code],true) { continue; }
                    let shares = lot.buy(n.min(lot.floor(q.adv20.unwrap() * 0.01 / open)?));
                    if shares > 0 {
                        basket.push(OpeningBuy { code: buy.code, shares, price, minimum: lot.minimum,
                            step: lot.step, weight: buy.weight.unwrap(), new_slot: held == 0 });
                    }
                }
                let free_slots = input.slot_limit.unwrap_or(usize::MAX).saturating_sub(held_slots);
                buy_caps = Some(allocate_buys(basket, free_slots, available_cash, |c,n,p|
                    costs.for_code(input,c).fee(n as f64*p,day,true,false,n)));
            }
            if input.opening_clock.legacy() && delta == Some(0) && request.invest_cash {
                delta = Some(costs.target(
                    day,
                    stock,
                    units,
                    quote.open.unwrap(),
                    available_cash,
                )?);
            }
            // Keep zero-size and missing-price target diagnostics in the
            // historical ledger, while only nonzero requests enter the wire.
            if let Some(quantity) = delta.filter(|&quantity| quantity != 0 && (formed.is_some() || expected.is_some())) {
                let order = StrategyOrder {
                    trade_date: date.to_owned(),
                    ts_code: symbol.to_owned(),
                    side: if quantity > 0 { OrderSide::Buy } else { OrderSide::Sell },
                    quantity: quantity.checked_abs().ok_or_else(|| invalid("Order size overflow"))?,
                    price: OrderPrice::MarketOpen {},
                };
                if let Some(orders) = &mut formed { orders.push(order); }
                else if expected.as_mut().and_then(Iterator::next) != Some(&order) {
                    return Err(invalid(format!("Frozen order differs from lagged target and account state: {date}/{symbol}")));
                }
            }
            let declared = request.declared.map(|(_, price)| price);
            let previous_fills = totals.fills.get(&code);
            let old = if declared.is_some() {
                previous_quantity
                    .checked_add(previous_fills.map_or(0, |item| item.quantity))
                    .ok_or_else(|| invalid("Explicit order exceeds checked holding range"))?
            } else {
                previous_quantity
            };
            let mut status = market.block(index, code, quote, delta.unwrap_or(0) > 0, false);
            if exchange.as_ref().is_some_and(|state| {
                state.old == code
                    && date >= state.terms.lock
                    && (declared.is_some() || request.weight.is_some_and(|value| value > 0.0))
            }) {
                status = "old_share_exchange";
            }
            if delta.is_none() && status.is_empty() {
                status = "missing_execution_quote";
            }
            let quantity = delta.unwrap_or(0);
            if status.is_empty()
                && declared.is_none()
                && quantity > 0
                && old == 0
                && held_slots >= input.slot_limit.unwrap_or(100000)
            {
                status = "occupied_position_slots";
            }
            let side = if quantity > 0 { Side::Buy } else { Side::Sell };
            if (declared.is_none() || history_rules.is_some()) && status.is_empty() && quantity != 0 {
                let exempt = if declared.is_some() {
                    quantity == -old && old > 0 && historical_formation.is_some_and(|(_, weights)| {
                        weights.get(symbol).copied().unwrap_or(0.0) == 0.0
                    })
                } else {
                    side == Side::Sell && (request.weight == Some(0.0) || request.forced())
                };
                status = history.deferral(
                    index,
                    code,
                    side,
                    quantity.unsigned_abs() as f64 * quote.open.unwrap(),
                    exempt,
                );
            }
            if status.is_empty() && quantity != 0 && !request.forced() && omit(date, symbol, quantity > 0) {
                status = "stress_order_omitted";
            }
            let model_price = quote.open.map(|price| {
                price
                    * (1.0
                        + if quantity > 0 {
                            costs.slippage
                        } else {
                            -costs.slippage
                        })
            });
            if (input.slippage_bps.is_some() || declared.is_some())
                && status.is_empty()
                && quantity != 0
            {
                status = slippage_block(market.block(
                    index,
                    code,
                    Quote {
                        open: model_price,
                        ..quote
                    }, quantity > 0, true,
                ));
            }
            if status.is_empty()
                && declared.and_then(OrderPrice::limit).is_some_and(|limit| {
                    let price = model_price.unwrap();
                    // Multiplying the opening quote by the slippage factor
                    // can move an equal decimal limit by a couple of ULPs.
                    if side == Side::Buy {
                        price > limit.next_up().next_up()
                    } else {
                        price < limit.next_down().next_down()
                    }
                })
            {
                status = "limit_price_not_met";
            }
            let target_id = if declared.is_some() {
                strategy_order_id(day, sequence, symbol)
            } else {
                format!("{}:{symbol}", day.format("%Y%m%d"))
            };
            book.targets.push(RequestRow {
                target_id: target_id.clone(),
                formation: formation_date,
                trade_date: date,
                ts_code: symbol,
                target_weight: request.weight,
                requested_quantity: delta,
                reason: request.reason,
            });
            let (mut filled, mut fee, mut tax, mut execution_price) = (0, 0.0, 0.0, quote.open);
            let security = securities.entry(code).or_default();
            if status.is_empty() && quantity != 0 {
                let price = quote.open.unwrap();
                let model_price = model_price.unwrap();
                execution_price = Some(model_price);
                let mut capacity = units.floor((quote.adv20.unwrap() * 0.01) / price)?;
                if declared.is_some() {
                    capacity -= previous_fills.map_or(0, |item| item.used_capacity);
                }
                if quantity > 0 {
                    let ceiling = quantity.min(capacity);
                    if let Some(caps) = &buy_caps {
                        filled = caps.get(&code).copied().unwrap_or(0);
                    } else if declared.is_some() {
                        filled = costs.affordable_order(
                            &market, index, code, units, ceiling, model_price, available_cash,
                        );
                    } else {
                        filled = units.buy(ceiling);
                        while filled > 0 {
                            let notional = filled as f64 * model_price;
                            if notional + costs.fee(notional, day, stock, false, filled)
                                <= available_cash + 1e-8
                            {
                                break;
                            }
                            filled = units.buy(filled - units.step);
                        }
                    }
                    if filled > 0 {
                        security.lots.push(Lot {
                            id: next_lot,
                            acquired: day,
                            available: next_day,
                            quantity: filled,
                            taxable: 0.0,
                        });
                        next_lot += 1;
                    }
                } else {
                    let available = security.sellable_quantity(day);
                    let mut remaining = units.sell((-quantity).min(capacity), available);
                    let mut fifo: Vec<_> = (0..security.lots.len()).collect();
                    fifo.sort_by_key(|&i| (security.lots[i].acquired, security.lots[i].available));
                    for id in fifo {
                        if remaining == 0 {
                            break;
                        }
                        let lot = &mut security.lots[id];
                        if lot.available > day || lot.quantity == 0 {
                            continue;
                        }
                        let used = remaining.min(lot.quantity);
                        if !mixed && stock {
                            let rate = tax_band(lot.acquired, day) as f64 / 10.0;
                            let due = used as f64 * lot.taxable * rate;
                            tax += due;
                            if due != 0.0 || lot.taxable != 0.0 {
                                book.tax_ledger.push(TaxRow {
                                    trade_date: date,
                                    ts_code: symbol,
                                    acquired: lot.acquired.to_string(),
                                    quantity: used,
                                    taxable_per_share: lot.taxable,
                                    rate,
                                    tax_cny: due,
                                    target_id: declared.map(|_| target_id.clone()),
                                    deferred: None,
                                });
                            }
                        }
                        lot.quantity -= used;
                        remaining -= used;
                        filled -= used;
                    }
                    security.lots.retain(|lot| lot.quantity != 0);
                }
                if filled != 0 {
                    let notional = filled as f64 * model_price;
                    fee = costs.fee(notional.abs(), day, stock, filled < 0, filled);
                    if declared.is_some()
                        && (old.checked_add(filled).is_none()
                            || !notional.is_finite()
                            || !fee.is_finite())
                    {
                        return Err(invalid(format!(
                            "Explicit fill exceeds checked account range: {date}/{symbol}"
                        )));
                    }
                    if mixed && stock && (declared.is_some() || input.trend_market.is_some()) {
                        if filled > 0 {
                            tax_book.acquire(code, day, next_day, filled);
                        } else {
                            tax = tax_book.assess(
                                &market.terms,
                                &mut book.tax_ledger,
                                code,
                                symbol,
                                day,
                                date,
                                next_session,
                                declared.map(|_|target_id.as_str()),
                                -filled,
                            )?;
                        }
                    }
                    cash -= notional + fee + if mixed { 0.0 } else { tax };
                    totals.costs += fee + tax;
                    totals.signed_notional += notional;
                    totals.traded += notional.abs();
                    let day_fills = totals.fills.entry(code).or_default();
                    day_fills.legacy_price = model_price;
                    if declared.is_some() {
                        day_fills.quantity = day_fills
                            .quantity
                            .checked_add(filled)
                            .ok_or_else(|| invalid("Explicit orders exceed checked fill range"))?;
                        day_fills.used_capacity += filled.abs();
                        day_fills.signed_notional += notional;
                        day_fills.traded_cny += notional.abs();
                        day_fills.trade_count += 1;
                    } else {
                        day_fills.quantity = filled;
                    }
                    *totals.attribution.entry(code).or_default() -= fee + tax;
                    totals.forced_sales += usize::from(filled < 0 && request.forced());
                    if declared.is_none() || history_rules.is_some() {
                        history.add(
                            HistoryEntry {
                                day: index,
                                code,
                                side,
                            },
                            input,
                        );
                    }
                    if mixed && stock && declared.is_none() && input.trend_market.is_none() {
                        stock_fills.push((code, filled, book.orders.len()));
                    }
                    if old == 0 && filled > 0 {
                        held_slots += 1;
                    }
                    if old > 0 && old + filled == 0 {
                        held_slots -= 1;
                    }
                }
                status = if filled == quantity {
                    "filled"
                } else if filled == 0 {
                    "lot_cash_or_t1"
                } else {
                    "partial_capacity_or_cash"
                };
            } else if status.is_empty() {
                status = "no_quantity_change";
            }
            if declared.is_some() && filled == 0 {
                execution_price = None;
            }
            book.orders.push(Order {
                target_id,
                trade_date: date,
                formation: formation_date,
                ts_code: symbol,
                old_quantity: old,
                requested_quantity: delta,
                fill_quantity: filled,
                execution_price,
                fee_cny: fee,
                dividend_tax_cny: tax,
                cash_after: cash,
                status,
                reason: request.reason,
                adv20_cny: quote.adv20,
                execution: capture_prices.then(|| Execution {
                    raw_open_price: quote.open,
                    slippage_cny: if filled == 0 {
                        0.0
                    } else {
                        filled.unsigned_abs() as f64
                            * (execution_price.unwrap() - quote.open.unwrap()).abs()
                    },
                }),
                declared_price: declared.map(|price| DeclaredPrice {
                    price_rule: price.rule(),
                    limit_price: price.limit(),
                }),
            });
        }
        // Target policies preserve their end-of-day tax settlement.
        for (code, filled, order) in stock_fills {
            if filled > 0 {
                tax_book.acquire(code, day, next_day, filled);
            } else {
                let assessed = tax_book.assess(
                    &market.terms,
                    &mut book.tax_ledger,
                    code,
                    &input.codes[code],
                    day,
                    date,
                    next_session,
                    None,
                    -filled,
                )?;
                book.orders[order].dividend_tax_cny = assessed;
                totals.costs += assessed;
                *totals.attribution.entry(code).or_default() -= assessed;
            }
        }
        for &id in &schedule.pay {
            let terms = &market.terms[id];
            let event = &mut entitlements[id];
            if event.recognized && !event.paid {
                settle_entitlement(event, &mut cash, &mut receivable, &mut totals);
                if event.cash != 0.0 {
                    post_action(
                        &mut book,
                        terms,
                        event,
                        date,
                        "pay_close",
                        0,
                        None,
                        mixed,
                        market.stocks[terms.code],
                    );
                }
            }
        }
        let payable = cents_value(tax_book.payable);
        let posted = (cash - payable).max(0.0).min(monthly_due);
        cash -= posted;
        total_withdrawals += posted;
        for terms in reverse_splits {
            if !input.prices()[index][terms.code].close.is_some_and(positive) {
                return Err(invalid(format!(
                    "ETF reverse split requires a raw effect-session close: {}",
                    terms.source.event_id
                )));
            }
        }
        if let Some(state) = &exchange {
            state.value_transfers(&mut exchange_day, &input.prices()[index])?;
        }
        let mut market_value = 0.0;
        let mut positions = 0;
        let active;
        let valuation_codes = if input.trend_market.is_some() {
            let mut codes: Vec<_> = before.keys().chain(totals.fills.keys()).chain(totals.adjustments.keys())
                .chain(totals.attribution.keys()).copied().collect();
            codes.sort_by(|a,b| input.compare_carriers(*a,*b));
            codes.dedup();
            active = codes;
            &active
        } else { &market.sorted_codes };
        for &code in valuation_codes {
            let before = before.get(&code).copied().unwrap_or(0);
            let fills = totals.fills.get(&code);
            let fill = fills.map_or(0, |item| item.quantity);
            let adjustment = totals.adjustments.get(&code).copied().unwrap_or(0);
            let attribution = totals.attribution.get(&code).copied().unwrap_or(0.0);
            let security = securities.get_mut(&code);
            let current = security.as_ref().map_or(0, |security| security.quantity());
            if current != 0 {
                positions += 1;
            }
            if before == 0
                && fills.is_none()
                && adjustment == 0
                && current == 0
                && (!mixed || attribution == 0.0)
            {
                continue;
            }
            let quote = input.prices()[index][code];
            let previous_mark = security.as_ref().and_then(|security| security.mark);
            let close = if exchange
                .as_ref()
                .is_some_and(|state| state.old == code && date >= state.terms.lock)
            {
                0.0
            } else if current != 0 || before != 0 {
                market.mark(index, code, &input.codes[code], quote, previous_mark)?
            } else {
                0.0
            };
            let mut price_pnl = before as f64 * (close - previous_mark.unwrap_or(close));
            if let Some(fills) = fills {
                price_pnl += if explicit_orders && !(history_rules.is_some() && fills.trade_count == 1) {
                    fill as f64 * close - fills.signed_notional
                } else {
                    fill as f64 * (close - fills.legacy_price)
                };
            }
            price_pnl += adjustment as f64 * close;
            let value = current as f64 * close;
            market_value += value;
            let transfer = exchange_day
                .transfers
                .get(input.codes[code].as_str())
                .copied()
                .unwrap_or(0.0);
            book.positions.push(Position {
                trade_date: date,
                ts_code: &input.codes[code],
                position_before: before,
                fill_quantity: fill,
                position_adjustment: adjustment,
                position_after: current,
                valuation_price: close,
                market_value: value,
                pnl_contribution_cny: attribution
                    + if exchange.is_some() {
                        price_pnl - transfer
                    } else {
                        price_pnl
                    },
                weight: Some(value / last_nav),
                stale_valuation: current != 0 && (market.is_delisted(index, code) || !quote.close.is_some_and(positive)),
                execution: explicit_orders.then(|| PositionExecution {
                    signed_fill_notional: fills.map_or(0.0, |item| item.signed_notional),
                    traded_cny: fills.map_or(0.0, |item| item.traded_cny),
                }),
                exchange: exchange.as_ref().map(|state| ExchangePosition {
                    instrument_type: "security",
                    exchange_event_id: (code == state.old || code == state.new)
                        .then_some(state.terms.event_id),
                    noncash_transfer_cny: transfer,
                }),
            });
            if let Some(security) = security {
                security.mark = (current > 0).then_some(close);
            }
        }
        let security_market_value = market_value;
        if let Some(state) = &mut exchange {
            market_value += state.close(
                date,
                &input.prices()[index],
                &exchange_day,
                &mut book,
                last_nav,
            )?;
        }
        let nav = cash + market_value + receivable - payable;
        if cash < -1e-6 || !positive(nav) {
            return Err(invalid(format!(
                "Stock cash balance or NAV invalid: {date}"
            )));
        }
        for &id in &schedule.record {
            let terms = &market.terms[id];
            let security = securities.entry(terms.code).or_default();
            entitlements[id].record = security
                .lots
                .iter()
                .map(|lot| (lot.id, lot.quantity))
                .collect();
            if mixed && market.stocks[terms.code] && terms.basis != 0 {
                if let Some(lots) = tax_book.lots.get_mut(&terms.code) {
                    for lot in lots {
                        lot.dividends.push(id);
                    }
                }
            }
        }
        if let Some(state) = &mut exchange {
            state.capture(
                date,
                &securities,
                &market.terms,
                &entitlements,
                book.share_exchange_ledger.as_mut().unwrap(),
            )?;
        }
        let dividend = if mixed {
            let potential = tax_book.potential(day, &market.terms)?;
            Some(DividendEquity {
                potential_dividend_tax_cny: potential,
                net_liquidation_nav_cny: nav - potential,
                dividend_tax_payable_cny: payable,
                dividend_tax_paid_cny: tax_paid,
            })
        } else {
            None
        };
        book.accounting.push(Accounting {
            trade_date: date,
            cash_before,
            signed_fill_notional: totals.signed_notional,
            cost: totals.costs,
            cash_after: cash,
            market_value,
            reported_nav: nav,
            external_cashflow: -posted,
            settlement_cashflow: totals.settlement,
            receivables: receivable,
            dividend: mixed.then(|| TaxAccounting {
                dividend_tax_payable_cny: payable,
                dividend_tax_payable_change_cny: payable - payable_before,
            }),
            exchange: exchange.as_ref().map(|_| ExchangeAccounting {
                security_market_value,
                rights_market_value: market_value - security_market_value,
                noncash_transfer_net_cny: exchange_day
                    .transfers
                    .values()
                    .fold(0.0, |sum, value| sum + value),
            }),
        });
        book.daily_equity.push(Equity {
            trade_date: date,
            daily_return: (nav + posted) / last_nav - 1.0,
            nav_cny: nav,
            cash_cny: cash,
            receivable_cny: receivable,
            market_value_cny: market_value,
            exposure: market_value / nav,
            cost_cny: totals.costs,
            traded_cny: totals.traded,
            withdrawal_cny: posted,
            unmet_withdrawal_cny: monthly_due - posted,
            forced_sale_count: totals.forced_sales,
            reserve_breach: input.withdrawal && cash < (reserve - monthly_due).max(0.0) - 1e-6,
            positions,
            total_wealth_cny: nav + total_withdrawals,
            dividend,
            exchange: exchange.as_ref().map(|_| ExchangeEquity {
                security_market_value_cny: security_market_value,
                rights_market_value_cny: market_value - security_market_value,
                security_exposure: security_market_value / nav,
            }),
        });
        if input.policy == Policy::TaxAware {
            if observations.len() == input.delay {
                observations.pop_front();
            }
            observations.push_back(observe(&securities, &tax_book, &market.terms, day)?);
        }
        last_nav = nav;
        previous_month = Some(month);
    }
    if !any_ex_entitlement {
        for posting in &mut book.corporate_actions {
            posting.remainder = None;
        }
    }
    if book
        .corporate_actions
        .iter()
        .any(|posting| posting.reverse.is_some())
    {
        for posting in &mut book.corporate_actions {
            if posting.reverse.is_none() {
                posting.reverse = Some(ReversePosting::default());
            }
        }
    }
    if mixed {
        let mut issues = Vec::new();
        for issue in input.market_issues() {
            let affects_positions = affected_issue(
                issue,
                &book.positions,
                &input.sessions[market.window.clone()],
            );
            let delisting = input.trend_market.is_some() && issue.exposure_basis.as_deref()==Some("ownership_at_delisting")
                && issue.ex_date.is_some() && input.delist_dates().get(&issue.ts_code)==issue.ex_date.as_ref();
            if affects_positions && !delisting {
                return Err(invalid(format!(
                    "Held stock cash corporate action unresolved: {}: {}",
                    issue.ts_code, issue.error
                )));
            }
            issues.push(IssueRow {
                event_id: issue.event_id.as_deref(),
                ts_code: &issue.ts_code,
                record_date: issue.record_date.as_deref(),
                ex_date: issue.ex_date.as_deref(),
                pay_date: issue.pay_date.as_deref(),
                error: &issue.error,
                source_ref: issue.source_ref.as_deref(),
                affects_positions,
            });
        }
        book.corporate_action_issues = Some(issues);
    }
    if expected.is_some_and(|mut orders| orders.next().is_some()) {
        return Err(invalid("Unconsumed historical stock orders"));
    }
    Ok(book)
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Exchange {
    #[serde(rename = "fire_601989_floor")]
    Fire601989Floor,
    #[serde(rename = "fire_601989_ceil")]
    Fire601989Ceil,
    #[serde(rename = "fire_002013_floor")]
    Fire002013Floor,
    #[serde(rename = "fire_002013_ceil")]
    Fire002013Ceil,
    #[serde(rename = "stock_601989_floor")]
    Stock601989Floor,
    #[serde(rename = "stock_601989_ceil")]
    Stock601989Ceil,
}

struct ExchangeTerms {
    event_id: &'static str,
    old_symbol: &'static str,
    new_symbol: &'static str,
    rights_symbol: &'static str,
    record: &'static str,
    lock: &'static str,
    release: &'static str,
    numerator: i64,
    protocol: &'static str,
    source: &'static str,
    ceil: bool,
}

impl Exchange {
    fn terms(self) -> ExchangeTerms {
        let ceil = matches!(
            self,
            Self::Fire601989Ceil | Self::Fire002013Ceil | Self::Stock601989Ceil
        );
        if matches!(self, Self::Fire002013Floor | Self::Fire002013Ceil) {
            ExchangeTerms {
                event_id: "002013_20230316",
                old_symbol: "002013.SZ",
                new_symbol: "600372.SH",
                rights_symbol: "RIGHTS:002013_20230316",
                record: "2023-03-16",
                lock: "2023-03-17",
                release: "2023-04-19",
                numerator: 6647,
                protocol: "bcca32c18d3b9a95aac8ddb919da92efc38a558aa56346e0cc455ae267ff438c",
                source: "fca85b941e7b20cc442e0c49a77cb1da209888c8a1c6b5803fe651047c050621",
                ceil,
            }
        } else {
            let stock = matches!(self, Self::Stock601989Floor | Self::Stock601989Ceil);
            ExchangeTerms {
                event_id: "601989_20250904",
                old_symbol: "601989.SH",
                new_symbol: "600150.SH",
                rights_symbol: "RIGHTS:601989_20250904",
                record: "2025-09-04",
                lock: "2025-09-05",
                release: "2025-09-16",
                numerator: 1339,
                protocol: if stock {
                    "c8125ae5e3695dfcce65448becdd930ebbaf2bbfedaae0f2b236e7fbf0208908"
                } else {
                    "87d77e94148cbf465de22a12a0cec0c636032b0a9c894d13183b66854be7420b"
                },
                source: "90d0b5ff7fab215833288a4bd0498071f85e2dc363eeddddc58cca777d11590c",
                ceil,
            }
        }
    }
}

#[derive(Serialize)]
struct ExchangeEquity {
    security_market_value_cny: f64,
    rights_market_value_cny: f64,
    security_exposure: f64,
}

#[derive(Serialize)]
struct ExchangePosition {
    instrument_type: &'static str,
    exchange_event_id: Option<&'static str>,
    noncash_transfer_cny: f64,
}

#[derive(Serialize)]
struct ExchangeAccounting {
    security_market_value: f64,
    rights_market_value: f64,
    noncash_transfer_net_cny: f64,
}

#[derive(Serialize)]
struct ExchangeRow<'a> {
    trade_date: &'a str,
    event_id: &'static str,
    phase: &'static str,
    old_code: &'static str,
    new_code: &'static str,
    rights_code: &'static str,
    endpoint: &'static str,
    record_old_quantity: i64,
    selected_integer_units: i64,
    numerator: i64,
    denominator: i64,
    remainder: i64,
    acquired: Option<String>,
    original_available: Option<String>,
    released_available: Option<String>,
    taxable_per_share: f64,
    rights_before: i64,
    rights_adjustment: i64,
    rights_after: i64,
    raw_new_close: f64,
    rights_market_value: f64,
    old_share_adjustment: i64,
    new_share_adjustment: i64,
    noncash_transfers: String,
    noncash_transfer_net_cny: f64,
    cash_delta: f64,
    fee_cny: f64,
    dividend_cny: f64,
    protocol_sha: &'static str,
    source_sha: &'static str,
}

#[derive(Clone, Copy)]
struct Capture {
    lot: Lot,
    shares: i64,
    numerator: i64,
}

struct ExchangeState {
    terms: ExchangeTerms,
    old: usize,
    new: usize,
    release: NaiveDate,
    capture: Option<Capture>,
    units: i64,
    locked: bool,
    released: bool,
    previous_mark: Option<f64>,
}

#[derive(Default)]
struct ExchangeDay {
    before: i64,
    phase: Option<&'static str>,
    transfers: BTreeMap<&'static str, f64>,
}

impl ExchangeState {
    fn new(declaration: Exchange, market: &Prepared<'_>, input: &Input) -> Result<Self> {
        if input.dividend_income
            || matches!(
                declaration,
                Exchange::Stock601989Floor | Exchange::Stock601989Ceil
            ) && (input.initial_cash != 1_000_000.0
                || input.withdrawal
                || !matches!(input.cost_multiple, 1.0 | 2.0))
        {
            return Err(invalid(
                "Stock exchange account scope differs from the legacy contract",
            ));
        }
        let terms = declaration.terms();
        let old = calendar_instrument(&market.code_ids, terms.old_symbol)?;
        let new = calendar_instrument(&market.code_ids, terms.new_symbol)?;
        let release = date(terms.release)?;
        Ok(Self {
            terms,
            old,
            new,
            release,
            capture: None,
            units: 0,
            locked: false,
            released: false,
            previous_mark: None,
        })
    }

    fn guard(
        &self,
        securities: &BTreeMap<usize, Security>,
        terms: &[ActionTerms<'_>],
        entitlements: &[Entitlement],
    ) -> Result<Option<Lot>> {
        let mut lots = securities
            .get(&self.old)
            .into_iter()
            .flat_map(|security| &security.lots)
            .filter(|lot| lot.quantity > 0);
        let first = lots.next().copied();
        if lots.next().is_some()
            || first.is_some_and(|lot| lot.taxable != 0.0)
            || terms.iter().zip(entitlements).any(|(action, event)| {
                action.code == self.old
                    && !event.paid
                    && !event.record.is_empty()
                    && (action.cash_decimal != 0
                        || action.basis != 0
                        || action.source.share_ratio != 0.0)
            })
        {
            return Err(invalid(
                "Frozen stock exchange requires one lot with zero basis and no pending dividend",
            ));
        }
        Ok(first)
    }

    fn capture<'a>(
        &mut self,
        day: &'a str,
        securities: &BTreeMap<usize, Security>,
        terms: &[ActionTerms<'_>],
        events: &[Entitlement],
        rows: &mut Vec<ExchangeRow<'a>>,
    ) -> Result<()> {
        if day == self.terms.record {
            if let Some(lot) = self.guard(securities, terms, events)? {
                let numerator = lot
                    .quantity
                    .checked_mul(self.terms.numerator)
                    .ok_or_else(|| invalid("Frozen stock exchange share ratio overflow"))?;
                let shares =
                    numerator / 10000 + i64::from(self.terms.ceil && numerator % 10000 != 0);
                if shares == 0 {
                    return Err(invalid(
                        "Frozen stock exchange selects zero successor shares",
                    ));
                }
                self.capture = Some(Capture {
                    lot,
                    numerator,
                    shares,
                });
                rows.push(self.row(day, "capture", 0, 0.0, &BTreeMap::new())?);
            }
        }
        Ok(())
    }

    fn mark(&self, quotes: &[Quote]) -> Result<f64> {
        quotes[self.new]
            .close
            .filter(|price| positive(*price))
            .ok_or_else(|| {
                invalid(format!(
                    "Missing raw successor exchange close: {}",
                    self.terms.new_symbol
                ))
            })
    }

    fn open(
        &mut self,
        day: &str,
        securities: &mut BTreeMap<usize, Security>,
        terms: &[ActionTerms<'_>],
        events: &[Entitlement],
        adjustments: &mut BTreeMap<usize, i64>,
    ) -> Result<ExchangeDay> {
        let mut exchange = ExchangeDay {
            before: self.units,
            ..ExchangeDay::default()
        };
        if day == self.terms.lock {
            let current = self.guard(securities, terms, events)?;
            if let Some(capture) = self.capture {
                if current.is_none_or(|lot| lot.quantity != capture.lot.quantity) {
                    return Err(invalid(
                        "Frozen stock exchange recorded lot changed before lock",
                    ));
                }
                securities.get_mut(&self.old).unwrap().lots.clear();
                *adjustments.entry(self.old).or_default() -= capture.lot.quantity;
                self.units = capture.shares;
                self.locked = true;
                exchange.phase = Some("lock");
            } else if current.is_some() {
                return Err(invalid("Frozen stock exchange has no captured record lot"));
            }
        }
        if self.capture.is_some()
            && (day > self.terms.lock && !self.locked || day > self.terms.release && !self.released)
        {
            return Err(invalid(
                "Frozen stock exchange lock or release session missing",
            ));
        }
        if day == self.terms.release {
            if let Some(capture) = self.capture {
                if self.units != capture.shares {
                    return Err(invalid("Frozen stock exchange release quantity differs"));
                }
                let shares = self.units;
                securities.entry(self.new).or_default().lots.push(Lot {
                    available: self.release.max(capture.lot.available),
                    quantity: shares,
                    ..capture.lot
                });
                *adjustments.entry(self.new).or_default() += shares;
                self.units = 0;
                self.released = true;
                exchange.phase = Some("release");
            }
        }
        Ok(exchange)
    }

    fn value_transfers(&self, exchange: &mut ExchangeDay, quotes: &[Quote]) -> Result<()> {
        let (from, to, units) = match exchange.phase {
            Some("lock") => (self.terms.old_symbol, self.terms.rights_symbol, self.units),
            Some("release") => (self.terms.rights_symbol, self.terms.new_symbol, exchange.before),
            _ => return Ok(()),
        };
        let value = units as f64 * self.mark(quotes)?;
        exchange.transfers.insert(from, -value);
        exchange.transfers.insert(to, value);
        Ok(())
    }

    fn row<'a>(
        &self,
        date: &'a str,
        phase: &'static str,
        before: i64,
        mark: f64,
        transfers: &BTreeMap<&str, f64>,
    ) -> Result<ExchangeRow<'a>> {
        let (recorded, selected, numerator, acquired, available) = self
            .capture
            .map(|capture| {
                (
                    capture.lot.quantity,
                    capture.shares,
                    capture.numerator,
                    Some(capture.lot.acquired),
                    Some(capture.lot.available),
                )
            })
            .unwrap_or((0, 0, 0, None, None));
        Ok(ExchangeRow {
            trade_date: date,
            event_id: self.terms.event_id,
            phase,
            old_code: self.terms.old_symbol,
            new_code: self.terms.new_symbol,
            rights_code: self.terms.rights_symbol,
            endpoint: if self.terms.ceil { "ceil" } else { "floor" },
            record_old_quantity: recorded,
            selected_integer_units: selected,
            numerator,
            denominator: 10000,
            remainder: numerator % 10000,
            acquired: acquired.map(|day| day.to_string()),
            original_available: available.filter(|&day| day != NaiveDate::MAX)
                .map(|day| day.to_string()),
            released_available: available.map(|day| {
                if day == NaiveDate::MAX { self.release } else { day.max(self.release) }.to_string()
            }),
            taxable_per_share: 0.0,
            rights_before: before,
            rights_adjustment: self.units - before,
            rights_after: self.units,
            raw_new_close: mark,
            rights_market_value: self.units as f64 * mark,
            old_share_adjustment: if phase == "lock" { -recorded } else { 0 },
            new_share_adjustment: if phase == "release" { selected } else { 0 },
            noncash_transfers: serde_json::to_string(transfers)
                .map_err(|error| invalid(error.to_string()))?,
            noncash_transfer_net_cny: transfers.values().fold(0.0, |sum, value| sum + value),
            cash_delta: 0.0,
            fee_cny: 0.0,
            dividend_cny: 0.0,
            protocol_sha: self.terms.protocol,
            source_sha: self.terms.source,
        })
    }

    fn close<'a>(
        &mut self,
        date: &'a str,
        quotes: &[Quote],
        exchange: &ExchangeDay,
        book: &mut Book<'a>,
        last_nav: f64,
    ) -> Result<f64> {
        if exchange.before == 0 && self.units == 0 && exchange.phase.is_none() {
            return Ok(0.0);
        }
        let mark = self.mark(quotes)?;
        let adjustment = self.units - exchange.before;
        let previous = self.previous_mark.unwrap_or(mark);
        let transfer = exchange
            .transfers
            .get(self.terms.rights_symbol)
            .copied()
            .unwrap_or(0.0);
        let value = self.units as f64 * mark;
        book.positions.push(Position {
            trade_date: date,
            ts_code: self.terms.rights_symbol,
            position_before: exchange.before,
            fill_quantity: 0,
            position_adjustment: adjustment,
            position_after: self.units,
            valuation_price: mark,
            market_value: value,
            pnl_contribution_cny: exchange.before as f64 * (mark - previous)
                + adjustment as f64 * mark
                - transfer,
            weight: Some(value / last_nav),
            stale_valuation: false,
            execution: book.explicit_orders.then(PositionExecution::default),
            exchange: Some(ExchangePosition {
                instrument_type: "noncash_right",
                exchange_event_id: Some(self.terms.event_id),
                noncash_transfer_cny: transfer,
            }),
        });
        book.share_exchange_ledger.as_mut().unwrap().push(self.row(
            date,
            exchange.phase.unwrap_or("locked_carry"),
            exchange.before,
            mark,
            &exchange.transfers,
        )?);
        self.previous_mark = Some(mark);
        Ok(value)
    }
}

struct ObservedHolding {
    quantity: i64,
    close: f64,
    estimated_tax: f64,
}

type Observation = BTreeMap<usize, ObservedHolding>;

fn observe(
    securities: &BTreeMap<usize, Security>,
    tax: &TaxBook,
    terms: &[ActionTerms<'_>],
    day: NaiveDate,
) -> Result<Observation> {
    let mut observation = Observation::new();
    for (&code, security) in securities {
        let quantity = security.quantity();
        if quantity == 0 {
            continue;
        }
        let close = security
            .mark
            .ok_or_else(|| invalid("Held security lacks a DIV03 formation-close mark"))?;
        let mut estimated_tax = 0.0;
        if let Some(lots) = tax.lots.get(&code) {
            for lot in lots {
                let basis = lot
                    .dividends
                    .iter()
                    .try_fold(0_i128, |sum, event| sum.checked_add(terms[*event].basis))
                    .ok_or_else(|| invalid("DIV03 estimated tax basis overflow"))?;
                estimated_tax += lot.quantity as f64
                    * decimal_value(basis)
                    * (tax_band(lot.acquired, day) as f64 / 10.0);
            }
        }
        observation.insert(
            code,
            ObservedHolding {
                quantity,
                close,
                estimated_tax,
            },
        );
    }
    Ok(observation)
}

fn tax_aware_requests(
    input: &Input,
    market: &Prepared<'_>,
    costs: Costs,
    formation: Option<usize>,
    observed: Option<&Observation>,
) -> Result<Vec<Request>> {
    let Some(formation) = formation else {
        return Ok(Vec::new());
    };
    let Some(group) = market.formations.get(&formation) else {
        return Ok(Vec::new());
    };
    let day = market.days[formation];
    let trailing = input
        .trailing_yields
        .as_ref()
        .and_then(|rows| rows.get(&input.sessions[formation]))
        .ok_or_else(|| {
            invalid(format!(
                "DIV03 lacks declared trailing yields for formation {day}"
            ))
        })?;
    if trailing.values().any(|yield_| !yield_.is_finite()) {
        return Err(invalid(format!(
            "DIV03 trailing yields are nonfinite on {day}"
        )));
    }
    let empty = Observation::new();
    let observed = observed.unwrap_or(&empty);
    let weights: Vec<_> = group
        .iter()
        .filter(|(_, target)| target.target_weight > 0.0)
        .collect();
    let symbols: BTreeSet<_> = weights.iter().map(|(code, _)| *code).collect();
    let mut outgoing: Vec<_> = observed
        .iter()
        .filter(|(code, _)| !symbols.contains(code))
        .map(|(&code, holding)| (code, holding, trailing.get(&input.codes[code]).copied()))
        .collect();
    let mut incoming = Vec::new();
    for &&(code, _) in &weights {
        if !observed.contains_key(&code) {
            let yield_ = *trailing.get(&input.codes[code]).ok_or_else(|| {
                invalid(format!(
                    "DIV03 lacks incoming carrier yield: {day}/{}",
                    input.codes[code]
                ))
            })?;
            incoming.push((code, yield_));
        }
    }
    outgoing.sort_by(|left, right| {
        left.2
            .unwrap_or(0.0)
            .partial_cmp(&right.2.unwrap_or(0.0))
            .unwrap()
            .then_with(|| input.codes[left.0].cmp(&input.codes[right.0]))
    });
    incoming.sort_by(|left, right| {
        right
            .1
            .partial_cmp(&left.1)
            .unwrap()
            .then_with(|| input.codes[left.0].cmp(&input.codes[right.0]))
    });
    let mut keep = BTreeSet::new();
    let mut removed = BTreeSet::new();
    let slippage = 0.0005 * costs.multiple;
    for ((exit, holding, old_yield), (enter, new_yield)) in outgoing.into_iter().zip(incoming) {
        if let Some(old_yield) = old_yield.filter(|_| holding.close != 0.0) {
            let amount = holding.quantity as f64 * holding.close;
            let gain = amount * (new_yield - old_yield);
            let friction = amount * 2.0 * slippage
                + costs.fee(amount * (1.0 - slippage), day, true, true, 0)
                + costs.fee(amount * (1.0 + slippage), day, true, false, 0);
            if gain > holding.estimated_tax + friction {
                continue;
            }
        }
        keep.insert(exit);
        removed.insert(enter);
    }
    let mut requests: Vec<_> = weights
        .iter()
        .filter(|(code, _)| !removed.contains(code))
        .enumerate()
        .map(|(i, (code, target))| Request {
            code: *code,
            weight: Some(target.target_weight),
            rank: i as f64,
            sale: None,
            reason: "after_tax_formation",
            invest_cash: false,
            declared: None,
        })
        .collect();
    requests.extend(
        observed
            .keys()
            .filter(|code| !symbols.contains(code) && !keep.contains(code))
            .map(|&code| Request {
                code,
                weight: Some(0.0),
                rank: 999999.0,
                sale: None,
                reason: "target_out_exit",
                invest_cash: false,
                declared: None,
            }),
    );
    Ok(requests)
}

fn decimal_value(fixed: i128) -> f64 {
    // Source amounts are nonnegative; convert the exact decimal to a binary
    // float in one rounding step, as Python does for float(Decimal(...)).
    format!("{}.{:018}", fixed / DECIMAL_UNIT, fixed % DECIMAL_UNIT)
        .parse::<f64>()
        .expect("format of nonnegative fixed precision amount")
}
