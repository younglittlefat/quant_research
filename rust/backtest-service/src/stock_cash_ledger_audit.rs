//! Independent source-to-ledger checks for persisted board-aware cash accounts.
//! The trusted Input supplies the market and approved execution contract. This
//! module reads and verifies Parquet members and never calls the replay engine.
use crate::stock_cash_account::{
    index_orders, strategy_order_id, Action, FormationOrderRules, FormationOrderSchedule, Input,
    OrderSide, Policy, Quote, StrategyOrder, STRATEGY_ORDER_REASON,
};
use bytes::Bytes;
use chrono::{DateTime, Datelike, Months, NaiveDate, Utc};
use parquet::{
    file::reader::{FileReader, SerializedFileReader},
    record::{Field, Row},
};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet, VecDeque},
    fs,
    path::Path,
};

#[path = "stock_cash_ledger_exchange.rs"]
mod exchange;
use exchange::{exchange_error, ExchangeAudit, RightsDay, RIGHTS};

const CASH: f64 = 1e-6;
const RATE: f64 = 1e-12;
const DAY_NS: i64 = 86_400_000_000_000;

#[derive(Debug)]
pub struct AuditError {
    pub code: &'static str,
    pub detail: String,
}
impl std::fmt::Display for AuditError {
    fn fmt(&self, out: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(out, "{}: {}", self.code, self.detail)
    }
}
impl std::error::Error for AuditError {}

type Result<T> = std::result::Result<T, AuditError>;

fn issue(code: &'static str, detail: impl Into<String>) -> AuditError {
    AuditError {
        code,
        detail: detail.into(),
    }
}
fn schema(name: &str) -> AuditError {
    issue("stock_cash_audit_schema", name)
}
fn source(name: &str) -> AuditError {
    issue("stock_cash_audit_source", name)
}
fn mismatch(name: &'static str, detail: impl Into<String>) -> AuditError {
    issue(name, detail)
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct TableRef {
    pub sha256: String,
    pub bytes: u64,
}

#[derive(Debug, Serialize)]
pub struct Report {
    pub status: &'static str,
    pub scope: &'static str,
    pub sessions: usize,
    pub orders: usize,
    pub filled_orders: usize,
    pub action_postings: usize,
    pub tax_rows: usize,
    pub exchange_rows: usize,
    pub checks: usize,
    pub max_residual_cny: f64,
    pub evaluated_lag: usize,
    pub sized_sessions: usize,
    pub sized_orders: usize,
    pub sizing_skipped_reserve_sessions: usize,
    pub sizing_skipped_tax_aware_sessions: usize,
    pub limitations: Vec<&'static str>,
}

#[derive(Default)]
struct Checks {
    count: usize,
    max_cny: f64,
}
impl Checks {
    fn amount(&mut self, field: &str, observed: f64, expected: f64) -> Result<()> {
        let residual = self.close(field, observed, expected, CASH)?;
        self.max_cny = self.max_cny.max(residual);
        Ok(())
    }
    fn close(&mut self, field: &str, observed: f64, expected: f64, tolerance: f64) -> Result<f64> {
        let residual = (observed - expected).abs();
        if !residual.is_finite() || residual > tolerance {
            return Err(mismatch(
                "stock_cash_audit_financial_mismatch",
                format!("{field}: observed {observed}, reconstructed {expected}"),
            ));
        }
        self.count += 1;
        Ok(residual)
    }
}

pub(crate) fn verified_table(
    root: &Path,
    references: &BTreeMap<String, TableRef>,
    name: &str,
) -> Result<Vec<Row>> {
    parquet_rows(name, verified_table_bytes(root, references, name)?)
}

fn verified_table_bytes(
    root: &Path,
    references: &BTreeMap<String, TableRef>,
    name: &str,
) -> Result<Bytes> {
    let reference = references
        .get(name)
        .ok_or_else(|| issue("stock_cash_audit_reference", format!("missing {name}")))?;
    if reference.bytes == 0
        || reference.sha256.len() != 64
        || !reference
            .sha256
            .bytes()
            .all(|n| n.is_ascii_digit() || (b'a'..=b'f').contains(&n))
    {
        return Err(issue("stock_cash_audit_reference", name));
    }
    let data = fs::read(root.join(format!("{name}.parquet")))
        .map_err(|err| issue("stock_cash_audit_read", format!("{name}: {err}")))?;
    if data.len() as u64 != reference.bytes
        || format!("{:x}", Sha256::digest(&data)) != reference.sha256
    {
        return Err(issue(
            "stock_cash_audit_reference",
            format!("digest or byte count differs for {name}"),
        ));
    }
    Ok(Bytes::from(data))
}

fn parquet_rows(name: &str, data: Bytes) -> Result<Vec<Row>> {
    checked_parquet_rows(name, data, None)
}

fn checked_parquet_rows(name: &str, data: Bytes, template: Option<&[u8]>) -> Result<Vec<Row>> {
    let invalid_parquet = |err| issue("stock_cash_audit_parquet", format!("{name}: {err}"));
    let reader = SerializedFileReader::new(data).map_err(invalid_parquet)?;
    let metadata = reader.metadata().file_metadata();
    if let Some(template) = template.filter(|_| metadata.num_rows() == 0 || name == "orders") {
        let expected = SerializedFileReader::new(Bytes::copy_from_slice(template))
            .map_err(invalid_parquet)?;
        if metadata.schema() != expected.metadata().file_metadata().schema() {
            return Err(issue(
                "stock_cash_audit_schema",
                format!("{name} differs from the explicit order ledger schema"),
            ));
        }
    }
    if metadata.num_rows() == 0 {
        return Ok(Vec::new());
    }
    reader
        .get_row_iter(None)
        .map_err(invalid_parquet)?
        .map(|row| row.map_err(invalid_parquet))
        .collect()
}

pub(crate) trait Cells {
    fn has(&self, name: &str) -> bool;
    fn required(&self, name: &str) -> Result<&Field>;
    fn maybe_text(&self, name: &str) -> Result<Option<&str>>;
    fn text(&self, name: &str) -> Result<&str>;
    fn maybe_num(&self, name: &str) -> Result<Option<f64>>;
    fn num(&self, name: &str) -> Result<f64>;
    fn maybe_int(&self, name: &str) -> Result<Option<i64>>;
    fn int(&self, name: &str) -> Result<i64>;
    fn yes(&self, name: &str) -> Result<bool>;
    fn maybe_date(&self, name: &str) -> Result<Option<NaiveDate>>;
    fn day(&self, name: &str) -> Result<NaiveDate>;
}
impl Cells for Row {
    fn has(&self, name: &str) -> bool {
        self.get_column_iter().any(|(key, _)| key == name)
    }
    fn required(&self, name: &str) -> Result<&Field> {
        self.get_column_iter()
            .find_map(|(key, value)| (key == name).then_some(value))
            .ok_or_else(|| schema(name))
    }
    fn maybe_text(&self, name: &str) -> Result<Option<&str>> {
        match self.required(name)? {
            Field::Str(value) => Ok(Some(value)),
            Field::Null => Ok(None),
            _ => Err(schema(name)),
        }
    }
    fn text(&self, name: &str) -> Result<&str> {
        self.maybe_text(name)?
            .filter(|text| !text.is_empty())
            .ok_or_else(|| schema(name))
    }
    fn maybe_num(&self, name: &str) -> Result<Option<f64>> {
        match self.required(name)? {
            Field::Long(value) if value.unsigned_abs() <= 1 << 53 => Ok(Some(*value as f64)),
            Field::Double(value) if value.is_finite() => Ok(Some(*value)),
            Field::Null => Ok(None),
            _ => Err(schema(name)),
        }
    }
    fn num(&self, name: &str) -> Result<f64> {
        self.maybe_num(name)?.ok_or_else(|| schema(name))
    }
    fn maybe_int(&self, name: &str) -> Result<Option<i64>> {
        match self.required(name)? {
            Field::Long(value) => Ok(Some(*value)),
            Field::Double(value)
                if value.is_finite()
                    && value.fract() == 0.0
                    && value.abs() < (1_u64 << 53) as f64 =>
            {
                Ok(Some(*value as i64))
            }
            Field::Null => Ok(None),
            _ => Err(schema(name)),
        }
    }
    fn int(&self, name: &str) -> Result<i64> {
        self.maybe_int(name)?.ok_or_else(|| schema(name))
    }
    fn yes(&self, name: &str) -> Result<bool> {
        match self.required(name)? {
            Field::Bool(value) => Ok(*value),
            _ => Err(schema(name)),
        }
    }
    fn maybe_date(&self, name: &str) -> Result<Option<NaiveDate>> {
        match self.required(name)? {
            Field::Long(value) if value.rem_euclid(DAY_NS) == 0 => {
                DateTime::<Utc>::from_timestamp(value / 1_000_000_000, 0)
                    .map(|date| Some(date.date_naive()))
                    .ok_or_else(|| schema(name))
            }
            Field::Null => Ok(None),
            _ => Err(schema(name)),
        }
    }
    fn day(&self, name: &str) -> Result<NaiveDate> {
        self.maybe_date(name)?.ok_or_else(|| schema(name))
    }
}

fn date(raw: &str) -> Result<NaiveDate> {
    NaiveDate::parse_from_str(raw, "%Y-%m-%d")
        .ok()
        .filter(|date| date.to_string() == raw)
        .ok_or_else(|| source(raw))
}
fn positive(value: f64) -> bool {
    value.is_finite() && value > 0.0
}
fn count_add(left: i64, right: i64) -> Result<i64> {
    left.checked_add(right)
        .ok_or_else(|| mismatch("stock_cash_audit_share_overflow", "share totals overflow"))
}
fn normal_lot(symbol: &str) -> (i64, i64, i64) {
    if symbol.ends_with(".SH") && (symbol.starts_with("688") || symbol.starts_with("689")) {
        (200, 1, 50_000)
    } else {
        (100, 100, i64::MAX)
    }
}

struct FormationTarget {
    weight: f64,
    priority: Option<usize>,
}

struct Market<'a> {
    input: &'a Input,
    sessions: Vec<NaiveDate>,
    range: std::ops::Range<usize>,
    symbols: BTreeMap<&'a str, usize>,
    stocks: BTreeSet<&'a str>,
    suspensions: BTreeSet<(&'a str, &'a str)>,
    valuation_halts: BTreeSet<(&'a str, &'a str)>,
    formations: BTreeMap<NaiveDate, BTreeMap<usize, FormationTarget>>,
}
impl<'a> Market<'a> {
    fn new(input: &'a Input, explicit_orders: bool) -> Result<Self> {
        if !positive(input.initial_cash)
            || !positive(input.cost_multiple)
            || !explicit_orders && !matches!(input.delay, 1 | 2)
            || input
                .slippage_bps
                .is_some_and(|v| !v.is_finite() || !(0.0..10000.0).contains(&v))
            || input.dividend_income && input.withdrawal
        {
            return Err(source(
                "unsupported cash account funding or execution contract",
            ));
        }
        let sessions = input
            .sessions
            .iter()
            .map(|day| date(day))
            .collect::<Result<Vec<_>>>()?;
        let start = date(&input.start)?;
        let end = date(&input.end)?;
        let range = sessions.partition_point(|day| *day < start)
            ..sessions.partition_point(|day| *day <= end);
        let symbols = input
            .codes
            .iter()
            .map(String::as_str)
            .zip(0..)
            .collect::<BTreeMap<_, _>>();
        let stocks = input
            .stocks
            .iter()
            .map(String::as_str)
            .collect::<BTreeSet<_>>();
        let minimum_sessions = if explicit_orders { 1 } else { 2 };
        if range.len() < minimum_sessions
            || sessions.windows(2).any(|pair| pair[0] >= pair[1])
            || symbols.len() != input.codes.len()
            || stocks.iter().any(|code| !symbols.contains_key(code))
            || input.prices().len() != sessions.len()
            || input.prices().iter().any(|row| row.len() != symbols.len())
        {
            return Err(source("market axes or calendar"));
        }
        let mut formations: BTreeMap<_, BTreeMap<_, _>> = BTreeMap::new();
        let explicit_priority =
            input.dividend_income && input.targets.iter().any(|row| row.priority.is_some());
        for row in &input.targets {
            let code = *symbols
                .get(row.ts_code.as_str())
                .ok_or_else(|| source(&row.ts_code))?;
            let formation = date(&row.formation_date)?;
            if sessions.binary_search(&formation).is_err()
                || !row.target_weight.is_finite()
                || row.target_weight < 0.0
                || formations
                    .entry(formation)
                    .or_default()
                    .insert(
                        code,
                        FormationTarget {
                            weight: row.target_weight,
                            priority: if explicit_priority {
                                row.priority
                            } else {
                                None
                            },
                        },
                    )
                    .is_some()
            {
                return Err(source("untrusted formation row or duplicate target"));
            }
        }
        for group in formations.values() {
            let mut seen = BTreeSet::new();
            if group.values().map(|target| target.weight).sum::<f64>() > 1.0 + 1e-9
                || explicit_priority
                    && group
                        .values()
                        .any(|target| target.priority.is_none() || !seen.insert(target.priority))
            {
                return Err(source("invalid formation allocation or explicit priority"));
            }
        }
        let suspensions = input
            .suspensions
            .iter()
            .map(|(day, code)| (day.as_str(), code.as_str()))
            .collect();
        Ok(Self {
            input,
            sessions,
            range,
            symbols,
            stocks,
            suspensions,
            valuation_halts: input.valuation_halts.iter().map(|(d,c)| (d.as_str(), c.as_str())).collect(),
            formations,
        })
    }
    fn index(&self, day: NaiveDate) -> Result<usize> {
        self.sessions
            .binary_search(&day)
            .ok()
            .filter(|day| self.range.contains(day))
            .ok_or_else(|| schema("ledger date is outside funded sessions"))
    }
    fn formation(&self, index: usize) -> Option<&BTreeMap<usize, FormationTarget>> {
        let session = self.sessions[index.checked_sub(self.input.delay)?];
        if self.input.policy == Policy::DailyCarry {
            self.formations
                .range(..=session)
                .next_back()
                .map(|(_, group)| group)
        } else {
            self.formations.get(&session)
        }
    }
    fn symbol(&self, row: &Row) -> Result<usize> {
        self.symbols
            .get(row.text("ts_code")?)
            .copied()
            .ok_or_else(|| schema("ledger instrument is outside market universe"))
    }
    fn stock(&self, code: usize) -> bool {
        self.stocks.contains(self.input.codes[code].as_str())
    }
    fn suspended(&self, index: usize, code: usize) -> bool {
        self.suspensions.contains(&(
            self.input.sessions[index].as_str(),
            self.input.codes[code].as_str(),
        ))
    }
    fn is_delisted(&self, index: usize, code: usize) -> bool {
        self.input.delist_dates().get(&self.input.codes[code]).is_some_and(|end| end <= &self.input.sessions[index])
    }
    fn sizing_price(&self, index: usize, code: usize) -> Option<f64> {
        let quote = self.input.prices()[index][code];
        (if self.input.opening_clock.legacy() { quote.open } else { quote.pre_close }).filter(|p| positive(*p))
    }
    fn lot(&self, code: usize) -> (i64,i64,i64) {
        if let Some(market) = &self.input.trend_market {
            return match market.instruments[code].board_lot_rule {
                crate::stock_cash_account::BoardLot::Main => (100,100,i64::MAX),
                crate::stock_cash_account::BoardLot::Star => (200,1,50_000),
            };
        }
        normal_lot(&self.input.codes[code])
    }
    fn can_fill(&self, index: usize, code: usize, quote: Quote, price: f64, buy: bool, modeled: bool) -> bool {
        self.block(index, code, quote, Some(price),buy,modeled).is_none()
    }
    fn block(
        &self,
        index: usize,
        code: usize,
        quote: Quote,
        price: Option<f64>, buy: bool, modeled: bool,
    ) -> Option<&'static str> {
        if self.is_delisted(index, code) {
            return Some("delisted");
        }
        if self.suspended(index, code) || self.input.trend_market.as_ref().is_some_and(|m| m.halt_status[index][code] != 0) {
            return Some("suspended");
        }
        let Some(price) = price.filter(|price| positive(*price)) else {
            return Some("missing_execution_quote");
        };
        if self.input.opening_clock.legacy() && !quote.volume.is_some_and(positive) {
            return Some("zero_volume");
        }
        if !quote.adv20.is_some_and(positive) {
            return Some("missing_prior_liquidity");
        }
        if let Some(m) = &self.input.trend_market {
            return match m.limit_status[index][code] {
                2 => None,
                1 => {
                    let (lo, hi) = (quote.down_limit.unwrap(), quote.up_limit.unwrap());
                    ((modeled && (price < lo || price > hi))
                        || (!modeled && ((buy && price >= hi) || (!buy && price <= lo))))
                        .then_some("stock_price_limit")
                }
                _ => Some("missing_native_limit"),
            };
        }
        if self.stock(code) {
            let Some((up, down)) = quote
                .up_limit
                .zip(quote.down_limit)
                .filter(|(up, down)| up.is_finite() && down.is_finite())
            else {
                return Some("missing_native_limit");
            };
            return (price >= up - CASH || price <= down + CASH).then_some("stock_price_limit");
        }
        let Some(reference) = quote.pre_close.filter(|reference| positive(*reference)) else {
            return Some("missing_fund_reference");
        };
        ((price / reference - 1.0).abs() >= 0.095).then_some("conservative_fund_band")
    }
    fn mark(&self, index: usize, code: usize, previous: Option<f64>) -> Result<f64> {
        if self.is_delisted(index, code) {
            return Ok(0.0);
        }
        if let Some(close) = self.input.prices()[index][code]
            .close
            .filter(|price| positive(*price))
        {
            return Ok(close);
        }
        let symbol = &self.input.codes[code];
        let day = &self.input.sessions[index];
        if !self.input.opening_clock.legacy() && (self.valuation_halts.contains(&(day.as_str(), symbol.as_str())) || self.input.trend_market.as_ref().is_some_and(|m| m.halt_status[index][code] == 2)) {
            if let Some(price) = self.input.prices()[index][code].open.filter(|p| positive(*p)).or(previous) {
                return Ok(price);
            }
        }
        if let Some(previous) = previous.filter(|_| {
            self.suspended(index, code) || self.input.pauses.get(symbol).is_some_and(|d| d <= day)
        }) {
            return Ok(previous);
        }
        Err(source(&format!(
            "unexplained held valuation gap: {day}/{symbol}"
        )))
    }
    fn fee(&self, index: usize, code: usize, fill: i64, price: f64) -> f64 {
        let notional = fill.unsigned_abs() as f64 * price;
        let iso = &self.input.sessions[index];
        let stamp = if self.stock(code) && fill < 0 {
            notional
                * if iso.as_str() < "2023-08-28" {
                    0.001
                } else {
                    0.0005
                }
        } else {
            0.0
        };
        let transfer = if let Some(m) = self.input.trend_market.as_ref().filter(|_| iso.as_str() < "2015-08-01") {
            let instrument = &m.instruments[code];
            match instrument.exchange {
                crate::stock_cash_account::StockExchange::SZSE => notional * 0.0000255,
                crate::stock_cash_account::StockExchange::SSE => fill.unsigned_abs() as f64 * instrument.face_value * 0.0003,
            }
        } else if self.stock(code) {
            notional
                * if iso.as_str() < "2022-04-29" {
                    0.00002
                } else {
                    0.00001
                }
        } else {
            0.0
        };
        if self.input.dividend_income || self.input.statutory_fixed {
            (notional * 0.001 * self.input.cost_multiple).max(5.0) + stamp + transfer
        } else {
            self.input.cost_multiple * ((notional * 0.001).max(5.0) + stamp + transfer)
        }
    }
    fn slip(&self) -> f64 {
        self.input
            .slippage_bps
            .map(|value| value / 10000.0)
            .unwrap_or_else(|| {
                if self.input.dividend_income {
                    0.0005 * self.input.cost_multiple
                } else {
                    0.0
                }
            })
    }
}

fn table_days<'a>(market: &Market, rows: &'a [Row]) -> Result<BTreeMap<usize, Vec<&'a Row>>> {
    let mut groups = BTreeMap::<_, Vec<_>>::new();
    let mut prior = None;
    for row in rows {
        let day = market.index(row.day("trade_date")?)?;
        if prior.is_some_and(|old| day < old) {
            return Err(schema("ledger trade dates are not ordered"));
        }
        groups.entry(day).or_default().push(row);
        prior = Some(day);
    }
    Ok(groups)
}
fn keyed_positions<'a>(
    market: &Market,
    rows: &'a [Row],
) -> Result<BTreeMap<(usize, usize), &'a Row>> {
    let mut result = BTreeMap::new();
    let mut prior = None;
    for row in rows {
        let day = market.index(row.day("trade_date")?)?;
        if market.input.share_exchange.is_some() && row.text("ts_code")? == RIGHTS {
            if prior.is_some_and(|old| day < old) {
                return Err(schema("positions must be chronological"));
            }
            prior = Some(day);
            continue;
        }
        let code = market.symbol(row)?;
        if prior.is_some_and(|old| day < old) || result.insert((day, code), row).is_some() {
            return Err(schema("positions must be unique and chronological"));
        }
        prior = Some(day);
    }
    Ok(result)
}

fn decimal(value: &str) -> Result<(i128, i128)> {
    let invalid = || source("unsupported source decimal encoding for money or shares");
    let (mantissa, exponent) = value.split_once(['e', 'E']).unwrap_or((value, "0"));
    let mantissa = if let Some(unsigned) = mantissa.strip_prefix('-') {
        if !unsigned.bytes().all(|byte| matches!(byte, b'0' | b'.')) { return Err(invalid()); }
        unsigned
    } else {
        mantissa.strip_prefix('+').unwrap_or(mantissa)
    };
    let (whole, part) = mantissa.split_once('.').unwrap_or((mantissa, ""));
    let digits = format!("{whole}{part}");
    if digits.is_empty() || !digits.bytes().all(|x| x.is_ascii_digit()) {
        return Err(invalid());
    }
    let numerator = digits.parse::<i128>().map_err(|_| invalid())?;
    let scale = (part.len() as i32)
        .checked_sub(exponent.parse::<i32>().map_err(|_| invalid())?)
        .ok_or_else(invalid)?;
    let power = 10_i128
        .checked_pow(scale.unsigned_abs())
        .ok_or_else(invalid)?;
    if scale < 0 {
        Ok((numerator.checked_mul(power).ok_or_else(invalid)?, 1))
    } else {
        Ok((numerator, power))
    }
}
fn rounded_amount(shares: i64, amount: &str, tenths: i128) -> Result<f64> {
    let overflow = || source("source dividend amount exceeds audit decimal precision");
    let (num, den) = decimal(amount)?;
    let n = i128::from(shares)
        .checked_mul(num)
        .and_then(|n| n.checked_mul(100 * tenths))
        .ok_or_else(overflow)?;
    let d = den.checked_mul(10).ok_or_else(overflow)?;
    let cents = n / d + i128::from(n % d >= d / 2);
    Ok(cents as f64 / 100.0)
}
#[derive(Clone, Copy)]
struct DividendBasis {
    numerator: i128,
    denominator: i128,
}

impl DividendBasis {
    fn source(action: &Action) -> Result<Self> {
        let overflow = || source("dividend tax basis exceeds exact audit decimal precision");
        let (cash, cash_den) = decimal(&action.cash_per_share.to_string())?;
        let (bonus, bonus_den) = decimal(&action.taxable_bonus_per_share.to_string())?;
        let denominator = cash_den.max(bonus_den);
        let numerator = cash
            .checked_mul(denominator / cash_den)
            .and_then(|value| {
                bonus
                    .checked_mul(denominator / bonus_den)
                    .and_then(|bonus| value.checked_add(bonus))
            })
            .ok_or_else(overflow)?;
        Ok(Self {
            numerator,
            denominator,
        })
    }

    fn per_share(self) -> f64 {
        self.numerator as f64 / self.denominator as f64
    }

    fn cents(self, shares: i64, rate_tenths: i128) -> Result<i128> {
        let overflow = || source("dividend lot tax exceeds exact audit decimal precision");
        let n = self
            .numerator
            .checked_mul(i128::from(shares))
            .and_then(|value| value.checked_mul(100 * rate_tenths))
            .ok_or_else(overflow)?;
        let d = self.denominator.checked_mul(10).ok_or_else(overflow)?;
        Ok(n / d + i128::from(n % d >= d / 2))
    }
}

#[derive(Clone, Copy)]
struct EventPosting<'a> {
    action: &'a Action,
    day: usize,
    symbol: usize,
    quantity: i64,
    adjustment: i64,
    cash: f64,
    fractional: Option<f64>,
    available: usize,
    after: Option<i64>,
}
#[derive(Default)]
struct CashActionDay<'a> {
    before_open: f64,
    at_close: f64,
    receivable_change: f64,
    ex: Vec<EventPosting<'a>>,
}
struct Corporate<'a> {
    by_day: BTreeMap<usize, CashActionDay<'a>>,
    tax_records: BTreeMap<usize, Vec<(usize, &'a Action)>>,
}

fn closing(positions: &BTreeMap<(usize, usize), &Row>, index: usize, code: usize) -> Result<i64> {
    positions
        .get(&(index, code))
        .map_or(Ok(0), |row| row.int("position_after"))
}
fn verify_post(
    row: &Row,
    expected: EventPosting,
    market: &Market,
    checks: &mut Checks,
) -> Result<()> {
    if market.index(row.day("trade_date")?)? != expected.day
        || market.symbol(row)? != expected.symbol
        || row.int("shares")? != expected.adjustment
    {
        return Err(mismatch(
            "stock_cash_audit_action",
            format!(
                "posting day, instrument or share count: {}",
                expected.action.event_id
            ),
        ));
    }
    checks.amount("corporate action cash", row.num("cash")?, expected.cash)?;
    let act = expected.action;
    if market.input.dividend_income {
        if row.int("entitled_quantity")? != expected.quantity
            || row.day("record_date")? != date(&act.record_date)?
            || row.day("ex_date")? != date(&act.ex_date)?
            || row.maybe_date("pay_date")? != act.pay_date.as_deref().map(date).transpose()?
            || row.maybe_date("pay_session")? != act.pay_session.as_deref().map(date).transpose()?
            || row.maybe_text("source_ref")? != act.source_ref.as_deref()
            || row.maybe_text("distribution_type")? != act.distribution_type.as_deref()
            || row.text("security_type")?
                != if market.stock(expected.symbol) {
                    "stock"
                } else {
                    "etf"
                }
        {
            return Err(mismatch(
                "stock_cash_audit_action",
                "entitlement source metadata differs",
            ));
        }
    }
    if let Some(remainder) = expected.fractional {
        checks.close(
            "share entitlement fractional remainder",
            row.num("fractional_share_lower_bound_loss")?,
            remainder,
            if market.input.trend_market.is_some() { 0.0 } else { RATE },
        )?;
    }
    if let Some(after) = expected.after {
        if row.int("shares_before")? != expected.quantity
            || row.int("shares_after")? != after
            || row.maybe_text("conversion_ratio")? != act.conversion_ratio.as_deref()
            || row.maybe_text("conversion_rounding")? != act.conversion_rounding.as_deref()
            || row.maybe_text("source_sha256")? != act.source_sha256.as_deref()
            || row.maybe_text("conversion_confirmation_sha256")?
                != act.conversion_confirmation_sha256.as_deref()
        {
            return Err(mismatch(
                "stock_cash_audit_action",
                "ETF share conversion evidence differs",
            ));
        }
    }
    Ok(())
}

fn corporate<'a>(
    market: &Market<'a>,
    positions: &BTreeMap<(usize, usize), &Row>,
    raw: &[Row],
    checks: &mut Checks,
) -> Result<Corporate<'a>> {
    let mut ids = BTreeSet::new();
    let mut tax_records = BTreeMap::<usize, Vec<_>>::new();
    let mut by_day = BTreeMap::<usize, CashActionDay>::new();
    let mut expected = BTreeMap::new();
    for action in market.input.market_actions() {
        let id = action.event_id.as_str();
        if id.is_empty() || !ids.insert(id) {
            return Err(source("duplicate corporate event identity"));
        }
        let Some(&symbol) = market.symbols.get(action.ts_code.as_str()) else {
            return Err(source(&action.ts_code));
        };
        let record = date(&action.record_date)?;
        let ex = date(&action.ex_date)?;
        if record >= ex {
            return Err(source(id));
        }
        let record_index = market.sessions.binary_search(&record).ok();
        if let Some(index) = record_index.filter(|index| market.range.contains(index)) {
            if market.stock(symbol) {
                if !matches!(
                    action.action_type.as_deref(),
                    None | Some("cash_dividend" | "cash_or_bonus")
                ) {
                    return Err(source(id));
                }
                tax_records.entry(index).or_default().push((symbol, action));
            }
        }
        let Ok(ex_index) = market.sessions.binary_search(&ex) else {
            if ex >= market.sessions[market.range.start]
                && ex <= market.sessions[market.range.end - 1]
            {
                return Err(source(id));
            }
            continue;
        };
        if !market.range.contains(&ex_index) {
            continue;
        }
        let quantity = record_index
            .filter(|index| market.range.contains(index))
            .map_or(Ok(0), |index| closing(positions, index, symbol))?;
        if quantity < 0 {
            return Err(schema("negative dividend record holding"));
        }
        if action.action_type.as_deref() == Some("etf_reverse_split") {
            if !market.input.dividend_income
                || market.stock(symbol)
                || !record_index.is_some_and(|record| record + 1 == ex_index)
                || action.pay_date.is_some()
                || action.pay_session.is_some()
                || action.conversion_rounding.as_deref() != Some("ceil_funded_by_manager")
                || action.cash_per_share.as_f64() != Some(0.0)
                || action.taxable_bonus_per_share.as_f64() != Some(0.0)
                || action.share_ratio != 0.0
            {
                return Err(source(id));
            }
            if quantity == 0 {
                continue;
            }
            let (ratio, unit) = decimal(
                action
                    .conversion_ratio
                    .as_deref()
                    .ok_or_else(|| source(id))?,
            )?;
            if ratio <= 0 || ratio >= unit {
                return Err(source(id));
            }
            let numerator = i128::from(quantity)
                .checked_mul(ratio)
                .ok_or_else(|| source(id))?;
            let after = i64::try_from(numerator / unit + i128::from(numerator % unit != 0))
                .map_err(|_| source(id))?;
            let posting = EventPosting {
                action,
                day: ex_index,
                symbol,
                quantity,
                adjustment: after - quantity,
                cash: 0.0,
                fractional: None,
                available: ex_index,
                after: Some(after),
            };
            expected.insert((id, "etf_reverse_split"), posting);
            by_day.entry(ex_index).or_default().ex.push(posting);
            continue;
        }
        if !matches!(
            action.action_type.as_deref(),
            None | Some("cash_dividend" | "cash_or_bonus")
        ) {
            return Err(source(id));
        }
        let pay = date(action.pay_date.as_deref().ok_or_else(|| source(id))?)?;
        let settled = date(action.pay_session.as_deref().ok_or_else(|| source(id))?)?;
        let pay_index = market.sessions.partition_point(|day| *day < pay);
        if pay < ex || market.sessions.get(pay_index).copied().unwrap_or(pay) != settled {
            return Err(source(id));
        }
        let cash_per_share = action
            .cash_per_share
            .as_f64()
            .filter(|amount| amount.is_finite() && *amount >= 0.0)
            .ok_or_else(|| source(id))?;
        let cash = if market.input.dividend_income {
            rounded_amount(quantity, &action.cash_per_share.to_string(), 10)?
        } else {
            quantity as f64 * cash_per_share
        };
        let exact = quantity as f64 * action.share_ratio;
        if !exact.is_finite() || exact < 0.0 || exact >= i64::MAX as f64 {
            return Err(source(id));
        }
        let bonus = (exact + 1e-9).floor() as i64;
        let fractional = (exact - bonus as f64).max(0.0);
        if market.input.dividend_income && market.input.trend_market.is_none() && fractional > 1e-9 {
            return Err(source(id));
        }
        let listing = if bonus > 0 {
            let listed = date(
                action
                    .share_available_date
                    .as_deref()
                    .ok_or_else(|| source(id))?,
            )?;
            if listed < ex || !market.stock(symbol) {
                return Err(source(id));
            }
            market.sessions.partition_point(|day| *day < listed)
        } else {
            ex_index
        };
        let posting = EventPosting {
            action,
            day: ex_index,
            symbol,
            quantity,
            adjustment: bonus,
            cash,
            fractional: Some(fractional),
            available: listing,
            after: None,
        };
        if quantity > 0 {
            expected.insert((id, "ex_entitlement"), posting);
            by_day.entry(ex_index).or_default().ex.push(posting);
        }
        by_day.entry(ex_index).or_default().receivable_change += cash;
        if market.range.contains(&pay_index) {
            let non_session = pay < settled;
            let phase = if non_session {
                "weekend_pay_open"
            } else {
                "pay_close"
            };
            if cash != 0.0 || non_session && !market.input.dividend_income {
                expected.insert(
                    (id, phase),
                    EventPosting {
                        day: pay_index,
                        adjustment: 0,
                        fractional: None,
                        ..posting
                    },
                );
            }
            let settlement = by_day.entry(pay_index).or_default();
            settlement.receivable_change -= cash;
            if non_session {
                settlement.before_open += cash;
            } else {
                settlement.at_close += cash;
            }
        }
    }
    for row in raw {
        let id = row.text("event_id")?;
        let phase = row.text("phase")?;
        let posting = expected.remove(&(id, phase)).ok_or_else(|| {
            mismatch(
                "stock_cash_audit_action",
                format!("unexpected or duplicate corporate posting {id}/{phase}"),
            )
        })?;
        verify_post(row, posting, market, checks)?;
    }
    if let Some(((event, phase), _)) = expected.first_key_value() {
        return Err(mismatch(
            "stock_cash_audit_action",
            format!("missing corporate posting {event}/{phase}"),
        ));
    }
    Ok(Corporate {
        by_day,
        tax_records,
    })
}

fn verify_issues(
    market: &Market,
    positions: &BTreeMap<(usize, usize), &Row>,
    rows: &[Row],
) -> Result<()> {
    let mixed = market.input.dividend_income;
    if mixed && rows.len() != market.input.market_issues().len() {
        return Err(mismatch(
            "stock_cash_audit_action",
            "unresolved issue inventory differs",
        ));
    }
    let first = market.sessions[market.range.start];
    let last = market.sessions[market.range.end - 1];
    for (i, issue_row) in market.input.market_issues().iter().enumerate() {
        let code = market.symbols.get(issue_row.ts_code.as_str()).copied();
        let record = issue_row.record_date.as_deref().map(date).transpose()?;
        let ex = issue_row.ex_date.as_deref().map(date).transpose()?;
        let pay = issue_row.pay_date.as_deref().map(date).transpose()?;
        let affected = if let Some(code) = code { if mixed {
            if let Some(record) = record {
                if record < first || record > last {
                    false
                } else {
                    let session = market.sessions.partition_point(|day| *day <= record) - 1;
                    closing(positions, session, code)? > 0
                }
            } else if let Some(ex) = ex {
                if ex < first || ex > last {
                    false
                } else if issue_row.exposure_basis.as_deref() == Some("ownership_at_delisting") {
                    let index = market.sessions.partition_point(|day| *day < ex);
                    let previous = index
                        .checked_sub(1)
                        .map_or(Ok(0), |day| closing(positions, day, code))?;
                    previous > 0
                        || market.sessions.get(index) == Some(&ex)
                            && closing(positions, index, code)? > 0
                } else {
                    let end = market
                        .sessions
                        .partition_point(|day| *day <= ex)
                        .min(market.range.end);
                    (market.range.start..end)
                        .any(|day| closing(positions, day, code).is_ok_and(|share| share > 0))
                }
            } else {
                market
                    .range
                    .clone()
                    .any(|day| closing(positions, day, code).is_ok_and(|share| share > 0))
            }
        } else {
            ex.and_then(|date| market.sessions.binary_search(&date).ok())
                .filter(|day| market.range.contains(day))
                .is_some_and(|day| {
                    positions
                        .get(&(day, code))
                        .is_some_and(|row| row.int("position_before").is_ok_and(|q| q > 0))
                })
        }} else { false };
        let delisting = market.input.trend_market.is_some() && issue_row.exposure_basis.as_deref()==Some("ownership_at_delisting")
            && issue_row.ex_date.is_some() && market.input.delist_dates().get(&issue_row.ts_code)==issue_row.ex_date.as_ref();
        if affected && !delisting {
            return Err(mismatch(
                "stock_cash_audit_action",
                format!("unresolved held corporate action: {}", issue_row.ts_code),
            ));
        }
        if mixed {
            let row = &rows[i];
            if row.yes("affects_positions")? != affected
                || row.text("ts_code")? != issue_row.ts_code
                || row.maybe_text("event_id")? != issue_row.event_id.as_deref()
                || row.maybe_date("record_date")? != record
                || row.maybe_date("ex_date")? != ex
                || row.maybe_date("pay_date")? != pay
                || row.text("error")? != issue_row.error
                || row.maybe_text("source_ref")? != issue_row.source_ref.as_deref()
            {
                return Err(mismatch(
                    "stock_cash_audit_action",
                    "unresolved issue row differs from the source",
                ));
            }
        }
    }
    Ok(())
}

#[derive(Default)]
struct TaxDay {
    assessment: f64,
    by_symbol: BTreeMap<usize, f64>,
    by_order: BTreeMap<usize, f64>,
    pending: Vec<TaxPayment>,
    potential: f64,
}

struct TaxPayment {
    due: Option<usize>,
    collected: Option<usize>,
    amount: f64,
}

fn age_band(bought: NaiveDate, sold: NaiveDate) -> i128 {
    if bought
        .checked_add_months(Months::new(1))
        .is_some_and(|expiry| sold <= expiry)
    {
        2
    } else if bought
        .checked_add_months(Months::new(12))
        .is_some_and(|expiry| sold <= expiry)
    {
        1
    } else {
        0
    }
}

#[derive(Clone, Copy)]
struct TaxEntitlement<'a> {
    event: &'a str,
    basis: DividendBasis,
}

struct AuditTaxLot<'a> {
    id: usize,
    acquired: usize,
    available: usize,
    shares: i64,
    legacy_basis: f64,
    recorded: Vec<TaxEntitlement<'a>>,
}

#[derive(Default)]
struct TaxLots<'a> {
    holdings: BTreeMap<usize, Vec<AuditTaxLot<'a>>>,
    legacy_records: BTreeMap<&'a str, Vec<(usize, i64)>>,
    next_id: usize,
}

struct ExpectedTax<'a> {
    code: usize,
    order: Option<usize>,
    acquired: NaiveDate,
    quantity: i64,
    basis: f64,
    rate: f64,
    amount: f64,
    event: Option<&'a str>,
}

impl<'a> TaxLots<'a> {
    fn buy(&mut self, code: usize, acquired: usize, available: usize, shares: i64) {
        self.holdings.entry(code).or_default().push(AuditTaxLot {
            id: self.next_id,
            acquired,
            available,
            shares,
            legacy_basis: 0.0,
            recorded: Vec::new(),
        });
        self.next_id += 1;
    }

    fn record(&mut self, code: usize, action: &'a Action, mixed: bool) -> Result<()> {
        let Some(lots) = self.holdings.get_mut(&code) else {
            return Ok(());
        };
        if lots.is_empty() {
            return Ok(());
        }
        if mixed {
            let basis = DividendBasis::source(action)?;
            if basis.numerator != 0 {
                let right = TaxEntitlement {
                    event: &action.event_id,
                    basis,
                };
                for lot in lots {
                    lot.recorded.push(right);
                }
            }
        } else {
            self.legacy_records.insert(
                &action.event_id,
                lots.iter().map(|lot| (lot.id, lot.shares)).collect(),
            );
        }
        Ok(())
    }

    fn ex(&mut self, market: &Market, event: &EventPosting<'a>) -> Result<()> {
        let code = event.symbol;
        if !market.stock(code) {
            return Ok(());
        }
        if !market.input.dividend_income {
            let event_id = event.action.event_id.as_str();
            let records = self.legacy_records.remove(event_id).unwrap_or_default();
            let reported = records
                .iter()
                .try_fold(0_i64, |sum, (_, shares)| count_add(sum, *shares))?;
            if reported != event.quantity {
                return Err(tax_mismatch(
                    "legacy ex-date tax basis lacks the reconstructed record-date lots",
                ));
            }
            let change = event
                .action
                .cash_per_share
                .as_f64()
                .ok_or_else(|| source(event_id))?
                + event
                    .action
                    .taxable_bonus_per_share
                    .as_f64()
                    .ok_or_else(|| source(event_id))?;
            let lots = self.holdings.entry(code).or_default();
            for (id, shares) in records {
                let lot = lots
                    .iter_mut()
                    .find(|lot| lot.id == id && lot.shares == shares)
                    .ok_or_else(|| {
                        tax_mismatch("legacy dividend lot changed between record and ex-date")
                    })?;
                lot.legacy_basis += change;
            }
        }
        if event.adjustment > 0 {
            self.buy(code, event.day, event.available, event.adjustment);
        }
        Ok(())
    }

    fn sell(
        &mut self,
        market: &Market,
        code: usize,
        day: usize,
        shares: i64,
        order: Option<usize>,
        expected: &mut Vec<ExpectedTax<'a>>,
    ) -> Result<()> {
        let lots = self
            .holdings
            .get_mut(&code)
            .ok_or_else(|| tax_mismatch("FIFO sale without a tax lot"))?;
        let mixed = market.input.dividend_income;
        let mut fifo: Vec<_> = (0..lots.len())
            .filter(|&index| lots[index].available <= day)
            .collect();
        // Execution and legacy tax sort available lots by acquired date and
        // then listing date. The mixed tax ledger uses acquisition insertion
        // order, including bonus lots added before that session's fills.
        if !mixed {
            fifo.sort_by_key(|&index| (lots[index].acquired, lots[index].available));
        }
        let mut remaining = shares;
        for index in fifo {
            if remaining == 0 {
                break;
            }
            let lot = &mut lots[index];
            let used = remaining.min(lot.shares);
            let acquired = market.sessions[lot.acquired];
            let band = age_band(acquired, market.sessions[day]);
            let rate = band as f64 / 10.0;
            if mixed {
                for right in &lot.recorded {
                    expected.push(ExpectedTax {
                        code,
                        order,
                        acquired,
                        quantity: used,
                        rate,
                        basis: right.basis.per_share(),
                        amount: right.basis.cents(used, band)? as f64 / 100.0,
                        event: Some(right.event),
                    });
                }
            } else if lot.legacy_basis != 0.0 {
                expected.push(ExpectedTax {
                    code,
                    order,
                    acquired,
                    quantity: used,
                    rate,
                    basis: lot.legacy_basis,
                    amount: used as f64 * lot.legacy_basis * rate,
                    event: None,
                });
            }
            lot.shares -= used;
            remaining -= used;
        }
        if remaining != 0 {
            return Err(tax_mismatch("FIFO sale exceeds available tax inventory"));
        }
        lots.retain(|lot| lot.shares != 0);
        Ok(())
    }

    fn validate_close(
        &self,
        market: &Market,
        positions: &BTreeMap<(usize, usize), &Row>,
        index: usize,
    ) -> Result<()> {
        let expected: BTreeMap<usize, i64> = self
            .holdings
            .iter()
            .filter(|(_, lots)| !lots.is_empty())
            .map(|(&code, lots)| {
                let shares = lots
                    .iter()
                    .try_fold(0_i64, |sum, lot| count_add(sum, lot.shares))?;
                Ok((code, shares))
            })
            .collect::<Result<_>>()?;
        let observed: BTreeMap<usize, i64> = positions
            .range((index, 0)..=(index, usize::MAX))
            .filter(|(&(_, code), _)| market.stock(code))
            .try_fold(BTreeMap::new(), |mut values, (&(_, code), row)| {
                let shares = row.int("position_after")?;
                if shares != 0 {
                    values.insert(code, shares);
                }
                Ok::<_, AuditError>(values)
            })?;
        if expected != observed {
            return Err(tax_mismatch(
                "closing settled tax-lot shares differ from stock holdings",
            ));
        }
        Ok(())
    }

    fn potential(&self, market: &Market, day: usize) -> Result<f64> {
        let mut cents = 0_i128;
        for lots in self.holdings.values() {
            for lot in lots {
                let band = age_band(market.sessions[lot.acquired], market.sessions[day]);
                for right in &lot.recorded {
                    cents = cents
                        .checked_add(right.basis.cents(lot.shares, band)?)
                        .ok_or_else(|| {
                            source("hypothetical liquidation tax exceeds audit decimal precision")
                        })?;
                }
            }
        }
        Ok(cents as f64 / 100.0)
    }
}

fn tax_mismatch(detail: &str) -> AuditError {
    mismatch("stock_cash_audit_tax", detail)
}

fn verify_tax_day(
    market: &Market,
    index: usize,
    expected: &[ExpectedTax<'_>],
    rows: &[&Row],
    potential: f64,
    checks: &mut Checks,
) -> Result<TaxDay> {
    if expected.len() != rows.len() {
        return Err(tax_mismatch(
            "FIFO tax row count differs from the source lots",
        ));
    }
    let mut tax = TaxDay {
        potential,
        ..TaxDay::default()
    };
    for (calculated, row) in expected.iter().zip(rows) {
        if market.symbol(row)? != calculated.code
            || row.day("acquired")? != calculated.acquired
            || row.int("quantity")? != calculated.quantity
        {
            return Err(tax_mismatch(
                "FIFO sold lot identity, acquired date or quantity differs",
            ));
        }
        if let Some(sequence) = calculated.order {
            let order_id = strategy_order_id(
                market.sessions[index],
                sequence,
                &market.input.codes[calculated.code],
            );
            if row.text("target_id")? != order_id {
                return Err(tax_mismatch("FIFO tax row refers to a different explicit order"));
            }
        }
        if let Some(event) = calculated.event {
            if row.text("event_id")? != event {
                return Err(tax_mismatch(
                    "FIFO dividend event basis is assigned to the wrong sold lot",
                ));
            }
            let due = row.maybe_date("deduction_due_date")?;
            if due != market.sessions.get(index + 1).copied() {
                return Err(tax_mismatch(
                    "tax deduction due date differs from next session",
                ));
            }
            let collected = row
                .maybe_date("collection_date")?
                .map(|day| market.index(day))
                .transpose()?;
            if collected.is_some_and(|day| day <= index || calculated.amount == 0.0) {
                return Err(tax_mismatch(
                    "tax collection precedes assessment eligibility",
                ));
            }
            if calculated.amount != 0.0 {
                tax.pending.push(TaxPayment {
                    due: due.map(|_| index + 1),
                    collected,
                    amount: calculated.amount,
                });
            }
        } else if row.has("event_id") || row.has("deduction_due_date") || row.has("collection_date")
        {
            return Err(tax_mismatch(
                "legacy lot carries mixed tax settlement fields",
            ));
        }
        let basis = row.num("taxable_per_share")?;
        if basis < 0.0 || (basis - calculated.basis).abs() > RATE {
            return Err(tax_mismatch(
                "FIFO sold lot per-share dividend basis differs",
            ));
        }
        checks.close("FIFO dividend basis", basis, calculated.basis, RATE)?;
        checks.close("FIFO tax age rate", row.num("rate")?, calculated.rate, RATE)?;
        checks.amount(
            "FIFO lot tax amount",
            row.num("tax_cny")?,
            calculated.amount,
        )?;
        tax.assessment += calculated.amount;
        if let Some(order) = calculated.order {
            *tax.by_order.entry(order).or_default() += calculated.amount;
        } else {
            *tax.by_symbol.entry(calculated.code).or_default() += calculated.amount;
        }
    }
    Ok(tax)
}

fn taxes(
    market: &Market,
    corporate: &Corporate,
    positions: &BTreeMap<(usize, usize), &Row>,
    orders: &BTreeMap<usize, Vec<&Row>>,
    rows: &[Row],
    mut exchange: Option<&mut ExchangeAudit>,
    explicit: bool,
    checks: &mut Checks,
) -> Result<BTreeMap<usize, TaxDay>> {
    if market.stocks.is_empty() {
        if !rows.is_empty() {
            return Err(tax_mismatch(
                "non-stock account contains stock dividend taxes",
            ));
        }
        return Ok(BTreeMap::new());
    }
    let mut by_day = table_days(market, rows)?;
    let mut days = BTreeMap::new();
    let mut lots = TaxLots::default();
    let mut locked_tax_lot = None;
    let mixed = market.input.dividend_income;
    for index in market.range.clone() {
        if let Some(exchange) = exchange.as_deref_mut() {
            exchange.tax_open(index, market, &mut lots, &mut locked_tax_lot)?;
        }
        if let Some(events) = corporate.by_day.get(&index) {
            for event in &events.ex {
                lots.ex(market, event)?;
            }
        }
        let mut expected = Vec::new();
        let mut seen = BTreeSet::new();
        if let Some(orders) = orders.get(&index) {
            for (sequence, row) in orders.iter().enumerate() {
                let code = market.symbol(row)?;
                if !market.stock(code) {
                    continue;
                }
                let fill = row.int("fill_quantity")?;
                if fill != 0
                    && exchange
                        .as_ref()
                        .is_some_and(|event| event.old_trading_closed(index, market, code))
                {
                    return Err(exchange_error(
                        "predecessor traded on or after the lock date",
                    ));
                }
                if !explicit && !seen.insert(code) {
                    return Err(tax_mismatch(
                        "more than one stock order on a net tax settlement day",
                    ));
                }
                if fill > 0 {
                    lots.buy(code, index, index + 1, fill);
                } else if fill < 0 {
                    lots.sell(
                        market,
                        code,
                        index,
                        fill.checked_neg()
                            .ok_or_else(|| tax_mismatch("FIFO sold lot size overflow"))?,
                        explicit.then_some(sequence),
                        &mut expected,
                    )?;
                }
            }
        }
        lots.validate_close(market, positions, index)?;
        if let Some(records) = corporate.tax_records.get(&index) {
            for &(code, action) in records {
                lots.record(code, action, mixed)?;
            }
        }
        if let Some(exchange) = exchange.as_deref_mut() {
            exchange.capture_tax_lot(index, market, &lots)?;
        }
        let potential = if mixed {
            lots.potential(market, index)?
        } else {
            0.0
        };
        let rows = by_day.remove(&index).unwrap_or_default();
        if !expected.is_empty() || !rows.is_empty() || potential != 0.0 {
            days.insert(
                index,
                verify_tax_day(market, index, &expected, &rows, potential, checks)?,
            );
        }
    }
    Ok(days)
}

#[derive(Clone, Copy)]
struct Lot {
    acquired: usize,
    available: usize,
    shares: i64,
}

fn qty(lots: &[Lot]) -> Result<i64> {
    lots.iter()
        .try_fold(0_i64, |sum, lot| count_add(sum, lot.shares))
}

fn available_shares(lots: &[Lot], day: usize) -> Result<i64> {
    lots.iter()
        .filter(|lot| lot.available <= day)
        .try_fold(0_i64, |sum, lot| count_add(sum, lot.shares))
}

fn sell(lots: &mut Vec<Lot>, day: usize, rules: (i64,i64,i64), shares: i64) -> Result<()> {
    let available = available_shares(lots, day)?;
    let (minimum, step, maximum) = rules;
    if shares > available
        || shares > maximum
        || shares < available && (shares < minimum || shares % step != 0)
    {
        return Err(mismatch(
            "stock_cash_audit_sellable",
            "sale exceeds available lots or board quantity",
        ));
    }
    let mut remaining = shares;
    lots.sort_by_key(|lot| (lot.acquired, lot.available));
    for lot in lots.iter_mut().filter(|lot| lot.available <= day) {
        let consumed = lot.shares.min(remaining);
        lot.shares -= consumed;
        remaining -= consumed;
    }
    lots.retain(|lot| lot.shares > 0);
    Ok(())
}

#[derive(Default)]
struct InstrumentDay {
    before: i64,
    adjustment: i64,
    fill: i64,
    price: f64,
    used_capacity: i64,
    signed_notional: f64,
    traded_cny: f64,
    trade_count: usize,
    attribution: f64,
}

fn apply_events(
    actions: Option<&CashActionDay>,
    index: usize,
    inventory: &mut BTreeMap<usize, Vec<Lot>>,
    movements: &mut BTreeMap<usize, InstrumentDay>,
) -> Result<()> {
    if let Some(actions) = actions {
        for event in &actions.ex {
            let code = event.symbol;
            if let Some(after) = event.after {
                let lots = inventory
                    .get_mut(&code)
                    .ok_or_else(|| source("reverse split inventory missing"))?;
                let acquired = lots
                    .iter()
                    .map(|lot| lot.acquired)
                    .min()
                    .ok_or_else(|| source("reverse split inventory empty"))?;
                if qty(lots)? != event.quantity || lots.iter().any(|lot| lot.available > index) {
                    return Err(mismatch(
                        "stock_cash_audit_action",
                        "reverse split record inventory changed or is unavailable",
                    ));
                }
                *lots = vec![Lot {
                    acquired,
                    available: index,
                    shares: after,
                }];
            } else if event.adjustment > 0 {
                inventory.entry(code).or_default().push(Lot {
                    acquired: index,
                    available: event.available,
                    shares: event.adjustment,
                });
            }
            let movement = movements.entry(code).or_default();
            movement.adjustment = count_add(movement.adjustment, event.adjustment)?;
            movement.attribution += event.cash;
        }
    }
    Ok(())
}

fn verify_targets(
    market: &Market,
    index: usize,
    requested: &[&Row],
    orders: &[&Row],
    movements: &BTreeMap<usize, InstrumentDay>,
    checks: &mut Checks,
) -> Result<()> {
    if requested.len() != orders.len() {
        return Err(mismatch(
            "stock_cash_audit_targets",
            "unmatched order/target counts",
        ));
    }
    let planned = market.formation(index);
    let mut symbols = BTreeSet::new();
    for (target, order) in requested.iter().zip(orders) {
        let code = market.symbol(target)?;
        let trade = target.day("trade_date")?;
        let signal = target.day("formation")?;
        let target_id = format!("{}:{}", trade.format("%Y%m%d"), market.input.codes[code]);
        if trade != market.sessions[index]
            || order.day("trade_date")? != trade
            || order.day("formation")? != signal
            || market.symbol(order)? != code
            || target.text("target_id")? != target_id
            || order.text("target_id")? != target_id
            || order.text("reason")? != target.text("reason")?
            || order.maybe_int("requested_quantity")? != target.maybe_int("requested_quantity")?
            || !symbols.insert(code)
            || index
                .checked_sub(market.input.delay)
                .map(|prior| market.sessions[prior])
                != Some(signal)
        {
            return Err(mismatch(
                "stock_cash_audit_targets",
                "target row, open clock or requested order differs",
            ));
        }
        if target.text("reason")? == "reserve_refill" {
            if !market.input.withdrawal
                || target.maybe_num("target_weight")?.is_some()
                || target.int("requested_quantity")? > 0
            {
                return Err(mismatch(
                    "stock_cash_audit_targets",
                    "invalid withdrawal reserve request",
                ));
            }
            continue;
        }
        let Some(group) = planned else {
            return Err(mismatch(
                "stock_cash_audit_targets",
                "order on an undeclared formation",
            ));
        };
        let weight = target.num("target_weight")?;
        if matches!(
            market.input.policy,
            Policy::CoreCash | Policy::Formation | Policy::DailyCarry
        ) {
            checks.close(
                "frozen target weight",
                weight,
                group.get(&code).map_or(0.0, |row| row.weight),
                RATE,
            )?;
        }
        if market.input.policy == Policy::CoreCash
            && market.input.codes[code] == "510880.SH"
            && weight == 1.0
            && (order.int("fill_quantity")? < 0
                || order
                    .maybe_int("requested_quantity")?
                    .is_some_and(|q| q < 0))
        {
            return Err(mismatch(
                "stock_cash_audit_targets",
                "full cash-only core generates an unauthorized sale",
            ));
        }
    }
    if let Some(planned) = planned {
        if !market.input.withdrawal
            && matches!(
                market.input.policy,
                Policy::CoreCash | Policy::Formation | Policy::DailyCarry
            )
        {
            let mut expected = planned.keys().copied().collect::<BTreeSet<_>>();
            for (&code, change) in movements {
                if count_add(change.before, change.adjustment)? > 0 {
                    expected.insert(code);
                }
            }
            if symbols != expected {
                return Err(mismatch(
                    "stock_cash_audit_targets",
                    "expected formation requests missing or duplicated",
                ));
            }
        }
    }
    Ok(())
}

fn verify_declared_orders(
    market: &Market,
    index: usize,
    formation: NaiveDate,
    declared: &[&StrategyOrder],
    targets: &[&Row],
    orders: &[&Row],
) -> Result<()> {
    let day = market.sessions[index];
    if targets.len() != declared.len() || orders.len() != declared.len() {
        return Err(schema("explicit source orders and ledger row counts differ"));
    }
    for (sequence, ((intent, target), order)) in declared.iter().zip(targets).zip(orders).enumerate() {
        let key = strategy_order_id(day, sequence, &intent.ts_code);
        let quantity = if intent.side == OrderSide::Buy {
            intent.quantity
        } else {
            -intent.quantity
        };
        for row in [target, order] {
            if row.text("target_id")? != key
                || row.day("trade_date")? != day
                || row.day("formation")? != formation
                || row.text("ts_code")? != intent.ts_code
                || row.int("requested_quantity")? != quantity
                || row.text("reason")? != STRATEGY_ORDER_REASON
            {
                return Err(schema(
                    "ledger date, symbol, side or quantity differs from explicit order",
                ));
            }
        }
        if target.maybe_num("target_weight")?.is_some()
            || order.text("price_rule")? != intent.price.rule()
            || order.maybe_num("limit_price")? != intent.price.limit()
        {
            return Err(schema("ledger price constraint differs from explicit order"));
        }
    }
    Ok(())
}

fn declared_execution(
    market: &Market,
    index: usize,
    code: usize,
    intent: &StrategyOrder,
    exchange: Option<&ExchangeAudit>,
    cash: f64,
    lots: &[Lot],
    used_capacity: i64,
    history: &FilledHistory,
    historical: Option<&HistoricalSizing<'_>>,
) -> Result<(i64, &'static str)> {
    if exchange.is_some_and(|event| event.old_trading_closed(index, market, code)) {
        return Ok((0, "old_share_exchange"));
    }
    let quote = market.input.prices()[index][code];
    if let Some(reason) = market.block(index, code, quote, quote.open,intent.side == OrderSide::Buy,false) {
        return Ok((0, reason));
    }
    let opening = quote.open.unwrap();
    let buy = intent.side == OrderSide::Buy;
    if let Some(rules) = historical {
        let holding = qty(lots)?;
        let liquidation = !buy && holding == intent.quantity && rules.weights.is_some_and(|weights| {
            weights.get(intent.ts_code.as_str()).copied().unwrap_or(0.0) == 0.0
        });
        let request = if buy { intent.quantity } else { -intent.quantity };
        if let Some(status) = history.deferral(index, code, request, opening, liquidation) {
            return Ok((0, status));
        }
    }
    let price = opening * (1.0 + if buy { market.slip() } else { -market.slip() });
    if let Some(reason) = market.block(index, code, quote, Some(price),buy,true) {
        let status = match reason {
            "stock_price_limit" => "slippage_stock_price_limit",
            "conservative_fund_band" => "slippage_conservative_fund_band",
            _ => "slippage_missing_execution_quote",
        };
        return Ok((0, status));
    }
    if intent.price.limit().is_some_and(|limit| {
        // Permit rounding in the opening price calculation at equality.
        if buy {
            price > limit.next_up().next_up()
        } else {
            price < limit.next_down().next_down()
        }
    }) {
        return Ok((0, "limit_price_not_met"));
    }
    let (minimum, step, maximum) = market.lot(code);
    let capacity = floor_shares(quote.adv20.unwrap() * 0.01 / opening, step)? - used_capacity;
    let ceiling = intent.quantity.min(capacity).min(maximum);
    let filled = if buy {
        affordable_buy(market, index, code, ceiling, price, cash)
    } else {
        let available = available_shares(lots, index)?;
        let uses = ceiling.min(available);
        let normalized = uses / step * step;
        if uses == available {
            uses
        } else if normalized >= minimum {
            normalized
        } else {
            0
        }
    };
    let status = if filled == intent.quantity {
        "filled"
    } else if filled == 0 {
        "lot_cash_or_t1"
    } else {
        "partial_capacity_or_cash"
    };
    Ok((if buy { filled } else { -filled }, status))
}

fn quantity_error(market: &Market, index: usize, code: usize, detail: &str) -> AuditError {
    mismatch(
        "stock_cash_audit_sizing",
        format!(
            "{}/{}: {detail}",
            market.sessions[index], market.input.codes[code]
        ),
    )
}

struct SizedIntent {
    code: usize,
    weight: f64,
    old: i64,
    priority: Option<usize>,
    held_only: bool,
    cash_only: bool,
    forced: bool,
    delta: Option<i64>,
}

fn floor_shares(shares: f64, step: i64) -> Result<i64> {
    let lots = (shares / step as f64).floor().max(0.0);
    if !lots.is_finite() || lots >= (i64::MAX / step) as f64 {
        return Err(source("order sizing exceeds the checked share range"));
    }
    Ok(lots as i64 * step)
}

fn affordable_buy(
    market: &Market,
    index: usize,
    code: usize,
    ceiling: i64,
    price: f64,
    budget: f64,
) -> i64 {
    let (minimum, step, _) = market.lot(code);
    let (mut lower, mut upper) = (0, ceiling / step);
    // Positive fees and prices make affordability monotone across board lots.
    while lower < upper {
        let width = upper - lower;
        let middle = lower + width / 2 + width % 2;
        let shares = middle * step;
        let total = shares as f64 * price + market.fee(index, code, shares, price);
        if total <= budget + 1e-8 {
            lower = middle;
        } else {
            upper = middle - 1;
        }
    }
    let shares = lower * step;
    if shares >= minimum {
        shares
    } else {
        0
    }
}

fn target_shares(
    market: &Market,
    index: usize,
    code: usize,
    open: f64,
    budget: f64,
) -> Result<i64> {
    let (_, step, _) = market.lot(code);
    Ok(affordable_buy(
        market,
        index,
        code,
        floor_shares(budget / open, step)?,
        open * (1.0 + market.slip()),
        budget,
    ))
}

fn reserve_sales(
    market: &Market,
    index: usize,
    mut required: f64,
    movements: &BTreeMap<usize, InstrumentDay>,
    marks: &BTreeMap<usize, f64>,
) -> Result<BTreeMap<usize, i64>> {
    let mut sales = BTreeMap::new();
    if required <= 0.0 { return Ok(sales); }
    let mut holdings = Vec::new();
    for (&code, movement) in movements {
        let shares = count_add(movement.before, movement.adjustment)?;
        if shares > 0 {
            holdings.push((code, shares, shares as f64 * marks.get(&code).copied().unwrap_or(0.0)));
        }
    }
    holdings.sort_by(|left, right| right.2.total_cmp(&left.2)
        .then_with(|| market.input.codes[left.0].cmp(&market.input.codes[right.0])));
    for (code, shares, _) in holdings {
        let Some(open) = market.sizing_price(index, code) else { continue };
        let mut price = open * 0.997;
        if market.input.slippage_bps.is_some() { price *= 1.0 - market.slip(); }
        let (minimum, step, maximum) = market.lot(code);
        let lots = ((required + 5.0) / price / step as f64).ceil();
        let quantity = floor_shares(lots * step as f64, step)?.clamp(minimum, maximum).min(shares);
        sales.insert(code, quantity);
        let proceeds = if market.input.slippage_bps.is_some() {
            quantity as f64 * price
        } else {
            quantity as f64 * open * 0.997
        };
        required -= proceeds - 5.0;
        if required <= 0.0 { break; }
    }
    Ok(sales)
}

fn sizing_plan(
    market: &Market,
    index: usize,
    budget: f64,
    opening_cash: f64,
    movements: &BTreeMap<usize, InstrumentDay>,
    mut forced_sales: BTreeMap<usize, i64>,
    orders: &[&Row],
) -> Result<Vec<SizedIntent>> {
    let formation = market.formation(index);
    if formation.is_none() && market.input.policy == Policy::DailyCarry {
        return Err(source("daily carry has no known formation for a funded session"));
    }
    let mut remaining_held = BTreeMap::new();
    for (&code, movement) in movements {
        let old = count_add(movement.before, movement.adjustment)?;
        if old > 0 {
            remaining_held.insert(code, old);
        }
    }
    let mut intents = Vec::new();
    for (&code, target) in formation.into_iter().flatten() {
        let old = remaining_held.remove(&code).unwrap_or(0);
        let forced = forced_sales.remove(&code);
        let cash_only = market.input.policy == Policy::CoreCash
            && market.input.codes[code] == "510880.SH"
            && target.weight == 1.0;
        let delta = if let Some(quantity) = forced {
            Some(if target.weight == 0.0 { -old } else { -quantity })
        } else if target.weight == 0.0 {
            Some(-old)
        } else if let Some(open) = market.sizing_price(index, code)
        {
            Some(if cash_only && !market.input.opening_clock.legacy() {
                target_shares(market, index, code, open, opening_cash)?
            } else if cash_only {
                0
            } else {
                target_shares(market, index, code, open, budget * target.weight)? - old
            })
        } else {
            None
        };
        let delta = if let Some(m) = market.input.trend_market.as_ref().filter(|_| !market.input.opening_clock.legacy()) {
            let t = index - market.input.delay;
            let q = m.quotes[t][code];
            let can_add = m.limit_status[t][code] == 2 || (m.limit_status[t][code] == 1
                && q.close.zip(q.up_limit).is_some_and(|(price, limit)| price < limit));
            delta.map(|quantity| if can_add { quantity } else { quantity.min(0) })
        } else { delta };
        intents.push(SizedIntent {
            code,
            weight: target.weight,
            old,
            priority: target.priority,
            held_only: false,
            cash_only: forced.is_none() && cash_only,
            forced: forced.is_some(),
            delta,
        });
    }
    for (code, old) in remaining_held {
        let forced = forced_sales.remove(&code);
        if formation.is_some() || forced.is_some() {
            intents.push(SizedIntent {
                code, old, weight: 0.0, priority: None, held_only: true, cash_only: false,
                forced: forced.is_some(), delta: Some(if formation.is_some() { -old } else { -forced.unwrap() }),
            });
        }
    }
    intents.sort_by(|left, right| {
        (!left.delta.is_some_and(|value| value < 0))
            .cmp(&!right.delta.is_some_and(|value| value < 0))
            .then_with(|| left.forced.cmp(&right.forced))
            .then_with(|| {
                if left.forced && right.forced { return std::cmp::Ordering::Equal; }
                let weight = || right.weight.partial_cmp(&left.weight).unwrap();
                if market.input.policy == Policy::DailyCarry {
                    weight()
                } else {
                    left.held_only.cmp(&right.held_only).then_with(|| {
                        left.priority
                            .zip(right.priority)
                            .map_or_else(weight, |(a, b)| a.cmp(&b))
                    })
                }
            })
            .then_with(|| market.input.compare_carriers(left.code,right.code))
    });
    if intents.len() != orders.len() {
        return Err(mismatch(
            "stock_cash_audit_sizing",
            format!(
                "{}: ordinary order count differs from formation and held inventory",
                market.sessions[index]
            ),
        ));
    }
    for (intent, order) in intents.iter().zip(orders) {
        if market.symbol(order)? != intent.code || (order.text("reason")? == "reserve_refill") != intent.forced {
            return Err(quantity_error(
                market,
                index,
                intent.code,
                "ordinary order sequence differs",
            ));
        }
    }
    Ok(intents)
}

#[derive(Default)]
struct FilledHistory(VecDeque<(usize, usize, i64)>);

impl FilledHistory {
    fn minimal_reversal(&self, day: usize, code: usize, request: i64) -> bool {
        let (mut last, mut days) = (None, 0);
        for &(session, symbol, fill) in self.0.iter().rev() {
            if session >= day {
                continue;
            }
            if last != Some(session) {
                days += 1;
                last = Some(session);
            }
            if days > 3 {
                break;
            }
            if symbol == code && fill.signum() != request.signum() {
                return true;
            }
        }
        false
    }

    fn deferral(
        &self,
        day: usize,
        code: usize,
        request: i64,
        open: f64,
        exempt: bool,
    ) -> Option<&'static str> {
        let notional = request.unsigned_abs() as f64 * open;
        if exempt {
            None
        } else if notional < 500.0 {
            Some("below_min_notional")
        } else if notional < 2000.0 && self.minimal_reversal(day, code, request) {
            Some("adjacent_reversal_cooldown")
        } else {
            None
        }
    }

    fn record_fill(&mut self, input: &Input, day: usize, code: usize, fill: i64) {
        let boundary = self.0.partition_point(|&(session, symbol, _)| {
            session < day || session==day && input.compare_carriers(symbol,code).is_lt()
        });
        // Ascending history is read in reverse. Inserting before equal keys
        // preserves the original earlier-fill priority at the cutoff.
        self.0.insert(boundary, (day, code, fill));
        if self.0.len() > 200 {
            self.0.pop_front();
        }
    }
}

struct SizingDay<'a> {
    intents: &'a [SizedIntent],
    exchange: Option<&'a ExchangeAudit>,
    omit: &'a super::stock_cash_account::ExecutionOmission<'a>,
}

impl SizingDay<'_> {
    fn fill(
        &self,
        market: &Market,
        index: usize,
        intent: &SizedIntent,
        order: &Row,
        cash: f64,
        slots: usize,
        lots: &[Lot],
        history: &FilledHistory,
    ) -> Result<i64> {
        let code = intent.code;
        let quote = market.input.prices()[index][code];
        let delta = if market.input.opening_clock.legacy() && intent.cash_only && intent.delta == Some(0) {
            Some(target_shares(
                market,
                index,
                code,
                quote.open.unwrap(),
                cash,
            )?)
        } else {
            intent.delta
        };
        if order.maybe_int("requested_quantity")? != delta {
            return Err(quantity_error(
                market,
                index,
                code,
                "requested quantity differs",
            ));
        }
        let Some(request) = delta.filter(|value| *value != 0) else {
            return Ok(0);
        };
        if self
            .exchange
            .is_some_and(|event| event.old_trading_closed(index, market, code))
        {
            return Ok(0);
        }
        let Some(open) = quote
            .open
            .filter(|price| market.can_fill(index, code, quote, *price,request>0,false))
        else {
            return Ok(0);
        };
        if request > 0 && intent.old == 0 && slots >= market.input.slot_limit.unwrap_or(100000) {
            return Ok(0);
        }
        // Determine eligibility from inputs and preceding verified fills. The
        // reported status and its explanation never drive this calculation.
        if history.deferral(index, code, request, open, intent.forced || request < 0 && intent.weight == 0.0).is_some() {
            return Ok(0);
        }
        let omitted = (self.omit)(&market.input.sessions[index], &market.input.codes[code], request > 0);
        if omitted != (order.text("status")? == "stress_order_omitted") {
            return Err(quantity_error(market, index, code, "stress order omission differs"));
        }
        if omitted {
            return Ok(0);
        }
        let price = open * (1.0 + market.slip() * request.signum() as f64);
        if market.input.slippage_bps.is_some() && !market.can_fill(index, code, quote, price,request>0,true) {
            return Ok(0);
        }
        let (minimum, step, maximum) = market.lot(code);
        let capacity = floor_shares(quote.adv20.unwrap() * 0.01 / open, step)?;
        if request > 0 {
            return Ok(affordable_buy(
                market,
                index,
                code,
                request.min(capacity).min(maximum),
                price,
                cash,
            ));
        }
        let available = available_shares(lots, index)?;
        let shares = (-request).min(capacity).min(maximum).min(available);
        if shares == available {
            return Ok(-shares);
        }
        let rounded = shares / step * step;
        Ok(if rounded >= minimum { -rounded } else { 0 })
    }
}

#[derive(Default)]
struct OrderDay {
    notional: f64,
    traded: f64,
    costs: f64,
    filled: usize,
    forced: usize,
}

struct HistoricalSizing<'a> {
    weights: Option<&'a BTreeMap<&'a str, f64>>,
}

struct ExplicitSizingDay<'a> {
    intents: &'a [&'a StrategyOrder],
    exchange: Option<&'a ExchangeAudit>,
    historical: Option<HistoricalSizing<'a>>,
}

/// Recover the largest affordable common fraction on [0,1] from the independent
/// lot, fee and opening-eligibility reconstruction. Positive IEEE doubles are
/// ordered by their bits, so this searches every representable fraction.
fn audit_opening_buys(market: &Market, day: usize, basket: &[crate::stock_cash_account::OpeningBuy],
                      seats: usize, available: f64) -> BTreeMap<usize, i64> {
    let mut weights: Vec<_> = basket.iter().filter(|b| b.new_slot).map(|b| b.weight).collect();
    weights.sort_by(|a,b| b.total_cmp(a));
    let first_excluded = weights.get(seats);
    let eligible: Vec<_> = basket.iter().filter(|b| !b.new_slot || first_excluded.is_none_or(|w| b.weight > *w)).collect();
    let quantity = |b: &crate::stock_cash_account::OpeningBuy, scale: f64| {
        let lots = ((b.shares / b.step) as f64 * scale).floor() as i64;
        let shares = lots * b.step;
        if shares < b.minimum { 0 } else { shares }
    };
    let affordable = |bits| {
        let scale = f64::from_bits(bits);
        let mut debit: Vec<_> = eligible.iter().map(|b| {
            let n = quantity(b,scale);
            if n == 0 { 0.0 } else { n as f64 * b.price + market.fee(day,b.code,n,b.price) }
        }).collect();
        debit.sort_by(f64::total_cmp);
        debit.iter().sum::<f64>() <= available
    };
    let mut upper = 1.0_f64.to_bits();
    let mut lower = if affordable(upper) { upper } else { 0 };
    while lower < upper {
        let middle = lower + (upper - lower).div_ceil(2);
        if affordable(middle) { lower = middle; } else { upper = middle - 1; }
    }
    eligible.iter().map(|b| (b.code,quantity(b,f64::from_bits(lower)))).collect()
}

fn verify_orders(
    market: &Market,
    index: usize,
    orders: &[&Row],
    tax: Option<&TaxDay>,
    reserve: f64,
    mut payable: f64,
    cash: &mut f64,
    inventory: &mut BTreeMap<usize, Vec<Lot>>,
    movements: &mut BTreeMap<usize, InstrumentDay>,
    sizing: Option<SizingDay>,
    explicit: Option<ExplicitSizingDay<'_>>,
    history: &mut FilledHistory,
    checks: &mut Checks,
) -> Result<OrderDay> {
    let mut totals = OrderDay::default();
    let mut first_buy = false;
    let mut buy_caps = None;
    let mut consumed_tax = BTreeSet::new();
    let mut slots = inventory
        .values()
        .filter(|lots| lots.iter().any(|lot| lot.shares > 0))
        .count();
    let capture_prices =
        market.input.dividend_income || market.input.slippage_bps.is_some() || explicit.is_some();
    let track_history = explicit.as_ref().is_none_or(|orders| orders.historical.is_some());
    for (row, order) in orders.iter().enumerate() {
        let code = market.symbol(order)?;
        let quote = market.input.prices()[index][code];
        let movement = movements.entry(code).or_default();
        let before = count_add(
            count_add(movement.before, movement.adjustment)?,
            movement.fill,
        )?;
        let fill = order.int("fill_quantity")?;
        if let Some(explicit) = &explicit {
            let available = (*cash - reserve - payable).max(0.0);
            let lots = inventory.get(&code).map_or(&[][..], Vec::as_slice);
            let (expected_fill, expected_status) = declared_execution(
                market, index, code, explicit.intents[row], explicit.exchange,
                available, lots, movement.used_capacity, history, explicit.historical.as_ref(),
            )?;
            if fill != expected_fill
                || order.text("status")? != expected_status
                || fill == 0 && order.maybe_num("execution_price")?.is_some()
            {
                return Err(quantity_error(
                    market,
                    index,
                    code,
                    "explicit order fill, status or empty execution price differs from source",
                ));
            }
            checks.count += 3;
        }
        if let Some(sizing) = &sizing {
            let available = (*cash - reserve - payable).max(0.0);
            let lots = inventory.get(&code).map_or(&[][..], Vec::as_slice);
            if market.input.trend_market.is_some() && buy_caps.is_none() && sizing.intents[row].delta.is_some_and(|n| n > 0) {
                use crate::stock_cash_account::OpeningBuy;
                let mut basket = Vec::new();
                for (candidate, record) in sizing.intents[row..].iter().zip(&orders[row..]) {
                    if !candidate.delta.is_some_and(|n| n > 0) { continue; }
                    let c = candidate.code;
                    let holding = inventory.get(&c).map_or(&[][..], Vec::as_slice);
                    let n = sizing.fill(market,index,candidate,record,f64::MAX,0,holding,history)?;
                    if n > 0 {
                        let (minimum,step,_) = market.lot(c);
                        let price = market.input.prices()[index][c].open.unwrap() * (1.0 + market.slip());
                        basket.push(OpeningBuy { code:c, shares:n, price, minimum, step, weight:candidate.weight, new_slot:candidate.old==0 });
                    }
                }
                let seats = market.input.slot_limit.unwrap_or(usize::MAX).saturating_sub(slots);
                buy_caps = Some(audit_opening_buys(market,index,&basket,seats,available));
            }
            let expected = sizing.fill(
                market,
                index,
                &sizing.intents[row],
                order,
                available,
                slots,
                lots,
                history,
            )?;
            let expected = if sizing.intents[row].delta.is_some_and(|n| n > 0) {
                buy_caps.as_ref().map_or(expected, |caps| caps.get(&code).copied().unwrap_or(0))
            } else { expected };
            if fill != expected {
                return Err(quantity_error(
                    market,
                    index,
                    code,
                    &format!("filled quantity {fill} differs from {expected}"),
                ));
            }
            checks.count += 2;
        }
        let fee = order.num("fee_cny")?;
        let assessed = order.num("dividend_tax_cny")?;
        if order.int("old_quantity")? != before
            || fee < 0.0
            || assessed < 0.0
            || fill != 0
                && !order
                    .maybe_int("requested_quantity")?
                    .is_some_and(|request| {
                        request.signum() == fill.signum()
                            && request.unsigned_abs() >= fill.unsigned_abs()
                    })
        {
            return Err(mismatch(
                "stock_cash_audit_execution",
                "order positions, direction, size or costs invalid",
            ));
        }
        if capture_prices && order.maybe_num("raw_open_price")? != quote.open
            || order.maybe_num("adv20_cny")? != quote.adv20
        {
            return Err(mismatch(
                "stock_cash_audit_execution",
                "raw order quote or ADV differs",
            ));
        }
        if fill != 0 {
            if explicit.is_none() && fill < 0 && first_buy {
                return Err(mismatch(
                    "stock_cash_audit_execution",
                    "sale filled after an opening buy",
                ));
            }
            let price = order.num("execution_price")?;
            let opening = quote
                .open
                .ok_or_else(|| source("order raw opening quote is absent"))?;
            let modeled = opening * (1.0 + market.slip() * fill.signum() as f64);
            if !market.can_fill(index, code, quote, opening,fill>0,false)
                || (market.input.slippage_bps.is_some() || explicit.is_some())
                    && !market.can_fill(index, code, quote, modeled,fill>0,true)
            {
                return Err(mismatch(
                    "stock_cash_audit_execution",
                    "filled on a suspended, unavailable or band-limited source quote",
                ));
            }
            checks.close("source modeled open", price, modeled, 1e-10)?;
            if capture_prices {
                checks.amount(
                    "explicit slippage attribution",
                    order.num("slippage_cny")?,
                    fill.unsigned_abs() as f64 * (price - opening).abs(),
                )?;
            }
            checks.amount(
                "source transaction fee",
                fee,
                market.fee(index, code, fill, price),
            )?;
            let units = fill.checked_abs().ok_or_else(|| quantity_error(
                market, index, code, "filled quantity exceeds checked range",
            ))?;
            let instrument_units = count_add(movement.used_capacity, units)?;
            if instrument_units as f64 * opening > quote.adv20.unwrap() * 0.01 + 1e-5 {
                return Err(mismatch(
                    "stock_cash_audit_execution",
                    "fill exceeds the frozen one-percent ADV cap",
                ));
            }
            let signed = fill as f64 * price;
            let book = inventory.entry(code).or_default();
            if fill > 0 {
                first_buy = true;
                let (minimum, step, maximum) = market.lot(code);
                if fill < minimum
                    || fill % step != 0
                    || fill > maximum
                    || signed + fee > (*cash - reserve - payable).max(0.0) + CASH
                {
                    return Err(mismatch(
                        "stock_cash_audit_execution",
                        "buy violates board lots or available cash",
                    ));
                }
                book.push(Lot {
                    acquired: index,
                    available: index + 1,
                    shares: fill,
                });
            } else {
                sell(book, index, market.lot(code), -fill)?;
            }
            let expected_tax = if fill < 0 {
                consumed_tax.insert(code);
                tax.and_then(|tax| {
                    if explicit.is_some() {
                        tax.by_order.get(&row)
                    } else {
                        tax.by_symbol.get(&code)
                    }
                }).copied().unwrap_or(0.0)
            } else {
                0.0
            };
            checks.amount("order dividend tax vs tax ledger", assessed, expected_tax)?;
            if (explicit.is_some() || market.input.trend_market.is_some()) && market.input.dividend_income {
                payable += expected_tax;
            }
            *cash -= signed
                + fee
                + if market.input.dividend_income {
                    0.0
                } else {
                    assessed
                };
            movement.fill = count_add(movement.fill, fill)?;
            movement.price = price;
            if explicit.is_some() {
                movement.used_capacity = instrument_units;
                movement.signed_notional += signed;
                movement.traded_cny += signed.abs();
                movement.trade_count += 1;
            }
            movement.attribution -= fee + assessed;
            totals.notional += signed;
            totals.traded += signed.abs();
            totals.costs += fee + assessed;
            totals.filled += 1;
            if before == 0 && fill > 0 {
                slots += 1;
            } else if before > 0 && fill == -before {
                slots -= 1;
            }
            totals.forced += usize::from(fill < 0 && order.text("reason")? == "reserve_refill");
        } else {
            checks.amount("unfilled order fees", fee, 0.0)?;
            checks.amount("unfilled order taxes", assessed, 0.0)?;
            if capture_prices {
                checks.amount("unfilled order slippage", order.num("slippage_cny")?, 0.0)?;
            }
        }
        checks.amount(
            "cash after individual order",
            order.num("cash_after")?,
            *cash,
        )?;
        if track_history && fill != 0 {
            history.record_fill(market.input, index, code, fill);
        }
    }
    if tax.is_some_and(|tax| {
        tax.by_symbol
            .keys()
            .any(|code| !consumed_tax.contains(code))
    }) {
        return Err(mismatch(
            "stock_cash_audit_tax",
            "tax lot exists without a corresponding sale",
        ));
    }
    Ok(totals)
}

fn reconcile_positions<'a>(
    market: &Market,
    index: usize,
    positions: &[&'a Row],
    movements: &BTreeMap<usize, InstrumentDay>,
    inventory: &BTreeMap<usize, Vec<Lot>>,
    last_marks: &mut BTreeMap<usize, f64>,
    prior_nav: f64,
    exchange: Option<(&ExchangeAudit, &RightsDay)>,
    explicit: bool,
    historical: bool,
    checks: &mut Checks,
) -> Result<(f64, f64, usize, Option<&'a Row>)> {
    let mut seen = BTreeSet::new();
    let (mut total, mut pnl, mut holding_count) = (0.0, 0.0, 0);
    let mut rights_row = None;
    for row in positions {
        if exchange.is_some() && row.text("ts_code")? == RIGHTS {
            if rights_row.replace(*row).is_some() {
                return Err(exchange_error("duplicate noncash rights position"));
            }
            if explicit {
                checks.amount("untraded rights signed fill", row.num("signed_fill_notional")?, 0.0)?;
                checks.amount("untraded rights turnover", row.num("traded_cny")?, 0.0)?;
            }
            continue;
        }
        let code = market.symbol(row)?;
        let movement = movements.get(&code).ok_or_else(|| {
            mismatch(
                "stock_cash_audit_positions",
                "position has no inventory movement or entitlement",
            )
        })?;
        if !seen.insert(code) {
            return Err(schema("position duplicated"));
        }
        let held = inventory.get(&code).map_or(Ok(0), |lots| qty(lots))?;
        if row.int("position_before")? != movement.before
            || row.int("position_after")? != held
            || row.int("fill_quantity")? != movement.fill
            || row.int("position_adjustment")? != movement.adjustment
            || held
                != count_add(
                    count_add(movement.before, movement.adjustment)?,
                    movement.fill,
                )?
            || held == 0
                && movement.before == 0
                && movement.fill == 0
                && movement.adjustment == 0
                && movement.used_capacity == 0
                && (!market.input.dividend_income || movement.attribution == 0.0)
        {
            return Err(mismatch(
                "stock_cash_audit_positions",
                "share movements or position inventory differs",
            ));
        }
        let prior = last_marks.get(&code).copied();
        let mark =
            if exchange.is_some_and(|(event, _)| event.old_trading_closed(index, market, code)) {
                0.0
            } else if held > 0 || movement.before > 0 {
                market.mark(index, code, prior)?
            } else {
                0.0
            };
        let value = held as f64 * mark;
        let prior_mark = prior.unwrap_or(mark);
        let transfer = if let Some((event, rights)) = exchange {
            event.verify_security(code, rights, row, checks)?
        } else {
            0.0
        };
        let execution_pnl = if movement.used_capacity > 0 && !(historical && movement.trade_count == 1) {
            movement.fill as f64 * mark - movement.signed_notional
        } else {
            movement.fill as f64 * (mark - movement.price)
        };
        let expected_pnl = movement.attribution
            + movement.before as f64 * (mark - prior_mark)
            + execution_pnl
            + movement.adjustment as f64 * mark
            - transfer;
        if explicit {
            checks.amount("instrument signed fill", row.num("signed_fill_notional")?, movement.signed_notional)?;
            checks.amount("instrument turnover", row.num("traded_cny")?, movement.traded_cny)?;
        }
        checks.amount("position raw close mark", row.num("valuation_price")?, mark)?;
        checks.amount("position market value", row.num("market_value")?, value)?;
        checks.amount(
            "position PnL contribution",
            row.num("pnl_contribution_cny")?,
            expected_pnl,
        )?;
        checks.close(
            "position weight",
            row.num("weight")?,
            value / prior_nav,
            RATE,
        )?;
        let stale = held > 0 && (market.is_delisted(index, code)
            || !market.input.prices()[index][code].close.is_some_and(positive));
        if row.yes("stale_valuation")? != stale {
            return Err(mismatch(
                "stock_cash_audit_positions",
                "stale-valuation marker differs from source",
            ));
        }
        if held > 0 {
            last_marks.insert(code, mark);
            holding_count += 1;
        } else {
            last_marks.remove(&code);
        }
        total += value;
        pnl += expected_pnl;
    }
    for (&code, item) in movements {
        if (item.before != 0
            || item.fill != 0
            || item.used_capacity != 0
            || item.adjustment != 0
            || market.input.dividend_income && item.attribution != 0.0)
            && !seen.contains(&code)
        {
            return Err(mismatch(
                "stock_cash_audit_positions",
                "missing expected position row",
            ));
        }
    }
    Ok((total, pnl, holding_count, rights_row))
}

/// Verify the names, byte sizes and SHA-256 of all native cash-account members,
/// then reconcile the saved books against a separately trusted account input.
/// Extra formation or evaluation artifacts must be verified by their owner.
pub fn audit(
    input: &Input,
    root: &Path,
    references: &BTreeMap<String, TableRef>,
) -> Result<Report> {
    audit_tables(
        input,
        references.len(),
        |name| verified_table(root, references, name),
        &|_, _, _| false,
        None,
    )
}

/// Preserve the native ledger and independently link each executable
/// pre-match request to the order stream. Zero/null rows remain diagnostics.
pub(crate) fn audit_formed_orders(
    input: &Input,
    orders: &[StrategyOrder],
    root: &Path,
    references: &BTreeMap<String, TableRef>,
) -> Result<Report> {
    let mut stream = orders.iter();
    let expected = audit_tables(input, references.len(), |name| {
        let rows = verified_table(root, references, name)?;
        if name == "orders" {
            for row in &rows {
                let Some(quantity) = row.maybe_int("requested_quantity")?.filter(|&value| value != 0) else { continue; };
                let day = row.day("trade_date")?.to_string();
                let symbol = row.text("ts_code")?;
                if !stream.next().is_some_and(|order| order.trade_date == day && order.ts_code == symbol
                    && order.quantity as u64 == quantity.unsigned_abs() && (order.side == OrderSide::Buy) == (quantity > 0)
                    && order.price.limit().is_none()) {
                    return Err(schema("frozen order stream differs from audited stock ledger"));
                }
            }
        }
        Ok(rows)
    }, &|_, _, _| false, None)?;
    if stream.next().is_some() { return Err(schema("unconsumed frozen stock orders")); }
    Ok(expected)
}

/// Verify hashed ledger members against the independently supplied market and
/// explicit orders for one account.
pub fn audit_orders(
    input: &Input,
    orders: &[StrategyOrder],
    root: &Path,
    references: &BTreeMap<String, TableRef>,
) -> Result<Report> {
    audit_frozen_orders(input, orders, None, root, references)
}

pub(crate) fn audit_orders_with_formation(
    input: &Input,
    orders: &[StrategyOrder],
    rules: &FormationOrderRules,
    root: &Path,
    references: &BTreeMap<String, TableRef>,
) -> Result<Report> {
    audit_frozen_orders(input, orders, Some(rules), root, references)
}

fn audit_frozen_orders(
    input: &Input,
    orders: &[StrategyOrder],
    rules: Option<&FormationOrderRules>,
    root: &Path,
    references: &BTreeMap<String, TableRef>,
) -> Result<Report> {
    let templates = crate::stock_cash_tables::encode_book(
        &crate::stock_cash_account::Book::empty_order_book(input),
        input.slippage_bps.is_some(),
    ).map_err(|err| issue("stock_cash_audit_schema", err.to_string()))?;
    audit_tables(
        input,
        references.len(),
        |name| {
            let raw = verified_table_bytes(root, references, name)?;
            let template = templates.get(name).ok_or_else(|| schema(name))?;
            checked_parquet_rows(name, raw, Some(template))
        },
        &|_, _, _| false,
        Some((orders, rules)),
    )
}

pub(crate) fn audit_with_omission(
    input: &Input,
    files: BTreeMap<&'static str, Vec<u8>>,
    omit: &super::stock_cash_account::ExecutionOmission<'_>,
) -> Result<Report> {
    let mut files = files;
    audit_tables(
        input,
        files.len(),
        |name| {
            let raw = files
                .remove(name)
                .ok_or_else(|| issue("stock_cash_audit_reference", name))?;
            parquet_rows(name, Bytes::from(raw))
        },
        omit,
        None,
    )
}

fn audit_tables(
    input: &Input,
    table_count: usize,
    mut read: impl FnMut(&str) -> Result<Vec<Row>>,
    omit: &super::stock_cash_account::ExecutionOmission<'_>,
    explicit: Option<(&[StrategyOrder], Option<&FormationOrderRules>)>,
) -> Result<Report> {
    let market = Market::new(input, explicit.is_some())?;
    let history_rules = explicit.and_then(|(_, rules)| rules)
        .map(|rules| FormationOrderSchedule::new(input, rules)
            .map_err(|err| issue("stock_cash_audit_source", err.to_string())))
        .transpose()?;
    let explicit = explicit
        .map(|(orders, _)| {
            index_orders(input, orders, &market.range)
                .map_err(|err| issue("stock_cash_audit_source", err.to_string()))
        })
        .transpose()?;
    if let Some((rules, days)) = history_rules.as_ref().zip(explicit.as_ref()) {
        rules.require_order_days(input, days.keys().copied())
            .map_err(|err| issue("stock_cash_audit_source", err.to_string()))?;
    }
    let required =
        7 + usize::from(input.dividend_income) + usize::from(input.share_exchange.is_some());
    if table_count != required {
        return Err(issue(
            "stock_cash_audit_reference",
            "ledger inventory differs from approved scope",
        ));
    }
    let daily = read("daily_equity")?;
    let accounting = read("accounting")?;
    let order_rows = read("orders")?;
    if input.policy == Policy::CoreCash && order_rows.is_empty() {
        return Err(mismatch(
            "stock_cash_audit_execution",
            "cash-only core account is missing its required initial order",
        ));
    }
    let position_rows = read("positions")?;
    let action_rows = read("corporate_actions")?;
    let tax_rows = read("tax_ledger")?;
    let target_rows = read("targets")?;
    let exchange_rows = if input.share_exchange.is_some() {
        read("share_exchange_ledger")?
    } else {
        Vec::new()
    };
    let issues = if input.dividend_income {
        read("corporate_action_issues")?
    } else {
        Vec::new()
    };
    if daily.len() != market.range.len() || accounting.len() != daily.len() {
        return Err(schema(
            "daily equity and accounting must cover every funded session",
        ));
    }
    let orders = table_days(&market, &order_rows)?;
    let targets = table_days(&market, &target_rows)?;
    let positions = table_days(&market, &position_rows)?;
    let closing_positions = keyed_positions(&market, &position_rows)?;
    let mut exchange = ExchangeAudit::new(&market, &closing_positions)?;
    let exchange_days = table_days(&market, &exchange_rows)?;
    let mut previous_rights_mark = None;
    let mut checks = Checks::default();
    let corporate = corporate(&market, &closing_positions, &action_rows, &mut checks)?;
    verify_issues(&market, &closing_positions, &issues)?;
    let mut tax = taxes(
        &market,
        &corporate,
        &closing_positions,
        &orders,
        &tax_rows,
        exchange.as_mut(),
        explicit.is_some(),
        &mut checks,
    )?;
    let mut inventory: BTreeMap<usize, Vec<Lot>> = BTreeMap::new();
    let mut marks = BTreeMap::new();
    let mut pending_tax: Vec<TaxPayment> = Vec::new();
    let (mut cash, mut previous_nav) = (input.initial_cash, input.initial_cash);
    let (mut receivables, mut payable, mut total_withdrawals) = (0.0, 0.0, 0.0);
    let mut filled_orders = 0;
    let mut previous_month = None;
    let mut history = FilledHistory::default();
    let (mut sized_sessions, mut sized_orders) = (0, 0);
    let mut sizing_skipped_tax_aware_sessions = 0;
    let first = market.sessions[market.range.start];
    let reserve = if input.withdrawal {
        input.initial_cash * 0.08
    } else {
        0.0
    };
    for (index, (equity, account)) in market.range.clone().zip(daily.iter().zip(&accounting)) {
        let day = market.sessions[index];
        if equity.day("trade_date")? != day || account.day("trade_date")? != day {
            return Err(schema("funded session order differs"));
        }
        let before_cash = cash;
        let before_payable = payable;
        let month = (day.year(), day.month());
        let scheduled = if input.withdrawal && previous_month != Some(month) {
            let years = (day.year() - first.year() - i32::from(day.month() < first.month())).max(0);
            input.initial_cash * 0.04 * 1.02_f64.powf(f64::from(years)) / 12.0
        } else {
            0.0
        };
        let day_events = corporate.by_day.get(&index);
        let early_dividends = day_events.map_or(0.0, |events| events.before_open);
        let late_dividends = day_events.map_or(0.0, |events| events.at_close);
        cash += early_dividends;
        receivables += day_events.map_or(0.0, |events| events.receivable_change);
        let mut collected = 0.0;
        let mut outstanding = Vec::new();
        for payment in pending_tax.drain(..) {
            if payment.due.is_some_and(|day| day <= index)
                && collected + payment.amount <= cash + CASH
            {
                if payment.collected != Some(index) {
                    return Err(mismatch(
                        "stock_cash_audit_tax",
                        "tax collection timing disagrees with opening cash and due amount",
                    ));
                }
                collected += payment.amount;
            } else {
                if payment.collected == Some(index) {
                    return Err(mismatch(
                        "stock_cash_audit_tax",
                        "tax collected before it was payable from cash",
                    ));
                }
                outstanding.push(payment);
            }
        }
        pending_tax = outstanding;
        payable -= collected;
        cash -= collected;
        let mut day_tax = tax.remove(&index);
        let mut movement = BTreeMap::new();
        for (&code, lots) in &inventory {
            let before = qty(lots)?;
            if before > 0 {
                movement.insert(
                    code,
                    InstrumentDay {
                        before,
                        ..InstrumentDay::default()
                    },
                );
            }
        }
        let rights = exchange
            .as_ref()
            .map(|event| event.day(index, &market))
            .transpose()?;
        let exchange_day = exchange.as_ref().zip(rights.as_ref());
        if let Some((event, rights)) = exchange_day {
            event.open(rights, index, &mut inventory, &mut movement)?;
        }
        apply_events(day_events, index, &mut inventory, &mut movement)?;
        let sized = targets.get(&index).map_or(&[][..], Vec::as_slice);
        let orders = orders.get(&index).map_or(&[][..], Vec::as_slice);
        let declared = explicit
            .as_ref()
            .map(|intents| intents.get(&index).map_or(&[][..], Vec::as_slice));
        let historical_formation = history_rules.as_ref().and_then(|rules| rules.formation(index));
        if let Some(declared) = declared {
            let formed = historical_formation.map_or(day, |(formed, _)| market.sessions[formed]);
            verify_declared_orders(&market, index, formed, declared, sized, orders)?;
        } else {
            verify_targets(&market, index, sized, orders, &movement, &mut checks)?;
        }
        let intents = if declared.is_some() {
            sized_sessions += 1;
            sized_orders += orders.len();
            None
        } else if input.policy == Policy::TaxAware {
            if !input.opening_clock.legacy() {
                for row in sized {
                    let code = market.symbol(row)?;
                    let old = movement.get(&code).map(|m| count_add(m.before, m.adjustment)).transpose()?.unwrap_or(0);
                    let weight = row.num("target_weight")?;
                    let frozen = market.formation(index).and_then(|g| g.get(&code)).map_or(0., |t| t.weight);
                    if weight != frozen { return Err(quantity_error(&market, index, code, "tax-aware weight differs")); }
                    let expected = if weight == 0. { Some(-old) } else {
                        market.sizing_price(index, code).map(|price|
                            target_shares(&market, index, code, price, previous_nav * weight).map(|n| n - old)
                        ).transpose()?
                    };
                    if expected != row.maybe_int("requested_quantity")? {
                        return Err(quantity_error(&market, index, code, "tax-aware pre-open quantity differs"));
                    }
                }
                sized_sessions += 1;
                sized_orders += sized.len();
            } else {
                sizing_skipped_tax_aware_sessions += 1;
            }
            None
        } else {
            sized_sessions += 1;
            sized_orders += orders.len();
            let forced = if scheduled > 0.0 {
                reserve_sales(&market, index, reserve + scheduled - cash, &movement, &marks)?
            } else { BTreeMap::new() };
            Some(sizing_plan(
                &market,
                index,
                (previous_nav - reserve).max(0.0),
                (cash - reserve - payable).max(0.0),
                &movement,
                forced,
                orders,
            )?)
        };
        let fills = verify_orders(
            &market,
            index,
            orders,
            day_tax.as_ref(),
            reserve,
            payable,
            &mut cash,
            &mut inventory,
            &mut movement,
            intents.as_deref().map(|intents| SizingDay {
                intents,
                exchange: exchange.as_ref(),
                omit,
            }),
            declared.map(|intents| ExplicitSizingDay {
                intents,
                exchange: exchange.as_ref(),
                historical: history_rules.as_ref().map(|_| HistoricalSizing {
                    weights: historical_formation.map(|(_, weights)| weights),
                }),
            }),
            &mut history,
            &mut checks,
        )?;
        filled_orders += fills.filled;
        if input.dividend_income {
            if let Some(day_tax) = day_tax.as_mut() {
                payable += day_tax.assessment;
                pending_tax.append(&mut day_tax.pending);
            }
        }
        cash += late_dividends;
        let withdrawal = (cash - payable).max(0.0).min(scheduled);
        cash -= withdrawal;
        total_withdrawals += withdrawal;
        let position_rows = positions.get(&index).map_or(&[][..], Vec::as_slice);
        let (security_value, contributions, position_count, rights_row) = reconcile_positions(
            &market,
            index,
            position_rows,
            &movement,
            &inventory,
            &mut marks,
            previous_nav,
            exchange_day,
            explicit.is_some(),
            history_rules.is_some(),
            &mut checks,
        )?;
        let (rights_value, rights_pnl) = if let Some((event, rights)) = exchange_day {
            let rows = exchange_days.get(&index).map_or(&[][..], Vec::as_slice);
            event.verify_day(
                &market,
                index,
                rights,
                rows,
                rights_row,
                &mut previous_rights_mark,
                previous_nav,
                &mut checks,
            )?
        } else {
            (0.0, 0.0)
        };
        let value = security_value + rights_value;
        let nav = cash + value + receivables - payable;
        if cash < -CASH
            || receivables < -CASH
            || payable < -CASH
            || !positive(nav)
            || equity.int("positions")?
                != i64::try_from(position_count).map_err(|_| schema("positions"))?
            || equity.int("forced_sale_count")?
                != i64::try_from(fills.forced).map_err(|_| schema("forced_sale_count"))?
            || equity.yes("reserve_breach")?
                != (input.withdrawal && cash < (reserve - scheduled).max(0.0) - CASH)
        {
            return Err(mismatch(
                "stock_cash_audit_balances",
                "invalid funded balance, position count or reserve status",
            ));
        }
        for (table, fields) in [
            (
                account,
                &[
                    ("cash_before", before_cash),
                    ("cash_after", cash),
                    ("signed_fill_notional", fills.notional),
                    ("cost", fills.costs),
                    ("market_value", value),
                    ("reported_nav", nav),
                    ("external_cashflow", -withdrawal),
                    ("settlement_cashflow", early_dividends + late_dividends),
                    ("receivables", receivables),
                ][..],
            ),
            (
                equity,
                &[
                    ("nav_cny", nav),
                    ("cash_cny", cash),
                    ("receivable_cny", receivables),
                    ("market_value_cny", value),
                    ("cost_cny", fills.costs),
                    ("traded_cny", fills.traded),
                    ("withdrawal_cny", withdrawal),
                    ("unmet_withdrawal_cny", scheduled - withdrawal),
                    ("total_wealth_cny", nav + total_withdrawals),
                ][..],
            ),
        ] {
            for (field, amount) in fields {
                checks.amount(field, table.num(field)?, *amount)?;
            }
        }
        checks.close(
            "withdrawal-adjusted return",
            equity.num("daily_return")?,
            (nav + withdrawal) / previous_nav - 1.0,
            RATE,
        )?;
        checks.close(
            "market exposure",
            equity.num("exposure")?,
            value / nav,
            RATE,
        )?;
        checks.amount(
            "daily instrument contribution rollup",
            contributions + rights_pnl,
            nav + withdrawal - previous_nav,
        )?;
        if exchange.is_some() {
            for (table, field, amount) in [
                (equity, "security_market_value_cny", security_value),
                (equity, "rights_market_value_cny", rights_value),
                (account, "security_market_value", security_value),
                (account, "rights_market_value", rights_value),
                (account, "noncash_transfer_net_cny", 0.0),
            ] {
                checks.amount(field, table.num(field)?, amount)?;
            }
            checks.close(
                "security exposure",
                equity.num("security_exposure")?,
                security_value / nav,
                RATE,
            )?;
        } else if equity.has("rights_market_value_cny") || account.has("noncash_transfer_net_cny") {
            return Err(schema("undeclared exchange fields"));
        }
        if input.dividend_income {
            let potential = day_tax.as_ref().map_or(0.0, |tax| tax.potential);
            let reported_potential = equity.num("potential_dividend_tax_cny")?;
            if reported_potential < 0.0 || (reported_potential - potential).abs() > CASH {
                return Err(tax_mismatch(
                    "hypothetical liquidation tax differs from remaining dividend lots",
                ));
            }
            checks.amount(
                "hypothetical liquidation tax",
                reported_potential,
                potential,
            )?;
            checks.amount(
                "tax payable accounting",
                account.num("dividend_tax_payable_cny")?,
                payable,
            )?;
            checks.amount(
                "tax payable movement",
                account.num("dividend_tax_payable_change_cny")?,
                payable - before_payable,
            )?;
            checks.amount(
                "tax payable equity",
                equity.num("dividend_tax_payable_cny")?,
                payable,
            )?;
            checks.amount(
                "tax payment",
                equity.num("dividend_tax_paid_cny")?,
                collected,
            )?;
            checks.amount(
                "net liquidation NAV",
                equity.num("net_liquidation_nav_cny")?,
                nav - potential,
            )?;
        } else if account.has("dividend_tax_payable_cny") || equity.has("dividend_tax_payable_cny")
        {
            return Err(schema("legacy account carries mixed dividend tax fields"));
        }
        previous_nav = nav;
        previous_month = Some(month);
    }
    Ok(Report {
        status:"passed",
        scope:"verified native stock cash ledger members and source-based financial reconciliation",
        sessions:daily.len(), filled_orders, orders:order_rows.len(),
        action_postings:action_rows.len(),tax_rows:tax_rows.len(),exchange_rows:exchange_rows.len(),checks:checks.count,
        max_residual_cny:checks.max_cny,evaluated_lag:if explicit.is_some() {
            history_rules.as_ref().map_or(0, |rules| rules.delay)
        } else { input.delay },
        sized_sessions,sized_orders,sizing_skipped_reserve_sessions:0,sizing_skipped_tax_aware_sessions,
        limitations:vec![
            "no independent strategy formation, economic evaluation or service qualification",
            "cross-security exchange checked only for the frozen FIRE 601989 integer protocol; no theoretical Treasury execution",
            "hypothetical liquidation tax applies only to the mixed dividend contract; the legacy ledger has no such field",
            if explicit.is_some() {
                if history_rules.is_some() {
                    "explicit orders use the frozen formation clock only to evaluate historical liquidation exemptions"
                } else {
                    "explicit orders execute in submission order against the daily opening auction"
                }
            } else if !input.opening_clock.legacy() {
                "pre-open quantities checked; tax-aware strategy selection and unfilled reason text are not audited"
            } else {
                "ordinary sizing excludes TaxAware and possible withdrawal reserve-liquidation sessions; status and unfilled reason text are not audited"
            },
        ],
    })
}

#[cfg(test)]
mod explicit_order_tests {
    use super::*;
    use crate::{stock_cash_account, stock_cash_tables};
    use serde_json::{json, Value};

    #[test]
    fn delisted_target_sale_cannot_convert_a_stale_open_to_cash() {
        let mut account: Value = serde_json::from_str(include_str!("../examples/order-input.json")).unwrap();
        account["start"] = json!("2024-01-03");
        account["delay"] = json!(1);
        account["delisted"] = json!({"600000.SH":"2024-01-04"});
        account["quotes"][2][0]["close"] = Value::Null;
        for day in account["quotes"].as_array_mut().unwrap() { day[0]["adv20"] = json!(2000000); }
        account["targets"] = json!([
            {"formation_date":"2024-01-02","ts_code":"600000.SH","target_weight":0.5},
            {"formation_date":"2024-01-03","ts_code":"600000.SH","target_weight":0.0}
        ]);
        let input: Input = serde_json::from_value(account.clone()).unwrap();
        let orders = stock_cash_account::form_orders(&input).unwrap();
        let book = stock_cash_account::replay_formed_orders(&input,&orders).unwrap();
        let rows = serde_json::to_value(&book).unwrap();
        assert_eq!(rows["orders"][1]["fill_quantity"],0);
        assert_eq!(rows["orders"][1]["status"],"delisted");
        assert_eq!(rows["daily_equity"][1]["nav_cny"],5994.96);
        let audit = |mut files: stock_cash_tables::Members| audit_tables(&input, files.len(),
            |name| checked_parquet_rows(name, Bytes::from(files.remove(name).unwrap()), None),
            &|_,_,_|false, None);
        assert!(audit(stock_cash_tables::encode_book(&book,true).unwrap()).is_ok());
        account["delisted"] = json!({});
        account["quotes"][2][0]["close"] = json!(10.0);
        let tradable: Input = serde_json::from_value(account).unwrap();
        let wrong = stock_cash_account::replay_formed_orders(&tradable,&orders).unwrap();
        assert!(audit(stock_cash_tables::encode_book(&wrong,true).unwrap()).is_err());
    }

    #[test]
    fn u5_pre_open_parallel_world_and_auditor_rejects_open_sized_ledger() {
        for code in ["600000.SH", "510880.SH", "511010.SH", "513100.SH"] {
            for opening in [9.6, 10.4] {
                for volume in [Some(100000.), Some(0.), None] {
                    let mut source = two_stock_account(10.);
                    source["codes"][0] = json!(code);
                    source["stocks"] = if code == "600000.SH" { json!([code]) } else { json!([]) };
                    source["initial_cash"] = json!(100500.);
                    source["opening_clock"] = json!("pre_open_v2");
                    source["targets"] = json!([{"formation_date":"2024-01-02","ts_code":code,"target_weight":0.5}]);
                    let quote = &mut source["quotes"][1][0];
                    quote["open"] = json!(opening);
                    quote["close"] = Value::Null;
                    quote["volume"] = json!(volume);
                    quote["adv20"] = json!(100000000.);
                    source["valuation_halts"] = json!([["2024-01-03",code]]);
                    let input: Input = serde_json::from_value(source.clone()).unwrap();
                    let orders = stock_cash_account::form_orders(&input).unwrap();
                    assert_eq!(orders[0].quantity, 5000);
                    let book = stock_cash_account::replay_formed_orders(&input, &orders).unwrap();
                    let rows = serde_json::to_value(&book).unwrap();
                    assert_eq!(rows["orders"][0]["requested_quantity"], 5000);
                    assert_eq!(rows["orders"][0]["fill_quantity"], 5000);
                    let audit = |mut tables: stock_cash_tables::Members| audit_tables(&input, tables.len(),
                        |name| checked_parquet_rows(name, Bytes::from(tables.remove(name).unwrap()), None),
                        &|_,_,_|false, None);
                    audit(stock_cash_tables::encode_book(&book,true).unwrap()).unwrap();
                    if opening == 10.4 && volume.is_none() {
                        let mut full = input.clone();
                        full.targets[0].target_weight = 1.;
                        let orders = stock_cash_account::form_orders(&full).unwrap();
                        let book = stock_cash_account::replay_formed_orders(&full, &orders).unwrap();
                        assert_eq!(orders[0].quantity, 10000);
                        assert_eq!(serde_json::to_value(book).unwrap()["orders"][0]["fill_quantity"], 9600);
                    }
                    source["quotes"][1][0]["pre_close"] = json!(opening);
                    let wrong: Input = serde_json::from_value(source).unwrap();
                    let forged = stock_cash_account::replay(&wrong).unwrap();
                    assert_eq!(audit(stock_cash_tables::encode_book(&forged,true).unwrap()).unwrap_err().code,
                        "stock_cash_audit_sizing");
                }
            }
        }
    }

    fn two_stock_account(second_price: f64) -> Value {
        let mut input: Value = serde_json::from_str(include_str!("../examples/order-input.json")).unwrap();
        let sessions = ["2024-01-02","2024-01-03","2024-01-04","2024-01-05"];
        let quote = |p: f64| json!({"open":p,"close":p,"pre_close":p,"volume":10000,
            "adv20":2000000,"up_limit":p*1.1,"down_limit":p*0.9});
        input["sessions"] = json!(sessions);
        input["start"] = json!(sessions[1]);
        input["end"] = json!(sessions[3]);
        input["delay"] = json!(1);
        input["codes"] = json!(["600000.SH","600001.SH"]);
        input["stocks"] = input["codes"].clone();
        input["quotes"] = json!(vec![json!([quote(10.0),quote(second_price)]);4]);
        input
    }

    #[test]
    fn ordinary_dividend_ledger_rejects_fractional_bonus() {
        let mut account = two_stock_account(10.);
        account["dividend_income"] = json!(true);
        account["actions"] = json!([{"event_id":"fraction","ts_code":"600000.SH",
            "record_date":"2024-01-03","ex_date":"2024-01-04","pay_date":"2024-01-05",
            "pay_session":"2024-01-05","share_available_date":"2024-01-05","cash_per_share":0,
            "share_ratio":0.4974568,"taxable_bonus_per_share":0}]);
        account["targets"] = json!([{"formation_date":"2024-01-02","ts_code":"600000.SH","target_weight":0.25}]);
        let input: Input = serde_json::from_value(account).unwrap();
        let error = stock_cash_account::form_orders(&input).unwrap_err();
        assert!(error.to_string().contains("Fractional bonus entitlement"), "{error}");
    }

    #[test]
    fn trend_formation_close_limit_caps_held_and_unfilled_seats() {
        use stock_cash_account::{StockInstrument, StockTrendMarket};
        for (opening, next_weight) in [(12., 0.2), (10., 0.5), (10., 0.05)] {
            let mut raw = two_stock_account(10.);
            raw["opening_clock"] = json!("pre_open_v2");
            raw["initial_cash"] = json!(100000);
            raw["targets"] = json!([
                {"formation_date":"2024-01-02","ts_code":"600000.SH","target_weight":0.2},
                {"formation_date":"2024-01-03","ts_code":"600000.SH","target_weight":next_weight},
                {"formation_date":"2024-01-03","ts_code":"600001.SH","target_weight":0.2}
            ]);
            for day in raw["quotes"].as_array_mut().unwrap() {
                day[0]["adv20"] = json!(1e9);
            }
            raw["quotes"][1][0]["open"] = json!(opening);
            raw["quotes"][1][0]["close"] = json!(12.);
            raw["quotes"][1][0]["up_limit"] = json!(12.);
            raw["quotes"][2][0]["pre_close"] = json!(12.);
            let mut input: Input = serde_json::from_value(raw).unwrap();
            let instruments: Vec<StockInstrument> = (0..2).map(|i| serde_json::from_value(json!({
                "exchange":"SSE", "board_lot_rule":"main", "face_value":1., "ledger_id":i
            })).unwrap()).collect();
            input.trend_market = Some(std::sync::Arc::new(StockTrendMarket {
                instruments, quotes:input.quotes.clone(), actions:vec![], issues:vec![], delisted:BTreeMap::new(),
                limit_status:vec![vec![1;2];4], halt_status:vec![vec![0;2];4],
            }));
            let orders = stock_cash_account::form_orders(&input).unwrap();
            let book = stock_cash_account::replay_formed_orders(&input, &orders).unwrap();
            let rows = serde_json::to_value(&book).unwrap();
            let order = rows["orders"].as_array().unwrap().iter().find(|o|
                o["trade_date"] == "2024-01-04" && o["ts_code"] == "600000.SH").unwrap();
            let qty = order["requested_quantity"].as_i64().unwrap();
            if next_weight < 0.2 { assert!(qty < 0); } else { assert_eq!(qty, 0); }
            let mut files = stock_cash_tables::encode_book(&book,true).unwrap();
            audit_tables(&input,files.len(),|name| checked_parquet_rows(name,
                Bytes::from(files.remove(name).unwrap()),None),&|_,_,_|false,None).unwrap();
        }
    }

    #[test]
    fn delisted_close_cannot_fund_the_next_target() {
        let mut account = two_stock_account(10.0);
        account["delisted"] = json!({"600000.SH":"2024-01-04"});
        account["targets"] = json!([
            {"formation_date":"2024-01-02","ts_code":"600000.SH","target_weight":0.45},
            {"formation_date":"2024-01-03","ts_code":"600000.SH","target_weight":0.0},
            {"formation_date":"2024-01-04","ts_code":"600001.SH","target_weight":0.5}
        ]);
        let input: Input = serde_json::from_value(account).unwrap();
        let orders = stock_cash_account::form_orders(&input).unwrap();
        let next = orders.iter().find(|o| o.ts_code == "600001.SH").unwrap();
        assert_eq!(next.quantity,200);
        let book = stock_cash_account::replay_formed_orders(&input,&orders).unwrap();
        let rows = serde_json::to_value(&book).unwrap();
        assert_eq!(rows["daily_equity"][1]["nav_cny"],5994.96);
        let marks: Vec<_> = rows["positions"].as_array().unwrap().iter()
            .filter(|p| p["ts_code"] == "600000.SH" && p["trade_date"] != "2024-01-03").collect();
        assert_eq!(marks.len(),2);
        for p in marks {
            assert_eq!(p["valuation_price"],0.0);
            assert_eq!(p["stale_valuation"],true);
        }
        let mut tables = stock_cash_tables::encode_book(&book,true).unwrap();
        audit_tables(&input,tables.len(),|name| checked_parquet_rows(name,
            Bytes::from(tables.remove(name).unwrap()),None),&|_,_,_|false,None).unwrap();
    }

    #[test]
    fn subcent_cash_carries_deferred_dividend_tax_into_the_next_session() {
        let mut account = two_stock_account(10.52);
        account["initial_cash"] = json!(10016.49433884);
        account["slippage_bps"] = json!(5);
        account["statutory_fixed"] = json!(true);
        account["dividend_income"] = json!(true);
        for day in [2,3] {
            account["quotes"][day][0] = json!({"open":9.5,"close":9.5,"pre_close":9.5,"volume":10000,
                "adv20":2000000,"up_limit":10.45,"down_limit":8.55});
        }
        account["actions"] = json!([{"event_id":"d","ts_code":"600000.SH","record_date":"2024-01-03",
            "ex_date":"2024-01-04","pay_date":"2024-01-08","pay_session":"2024-01-08",
            "cash_per_share":0.5,"share_ratio":0.0,"taxable_bonus_per_share":0.0,
            "distribution_type":"stock_cash","action_type":"cash_dividend"}]);
        account["targets"] = json!([
            {"formation_date":"2024-01-02","ts_code":"600000.SH","target_weight":1.0},
            {"formation_date":"2024-01-03","ts_code":"600000.SH","target_weight":0.0},
            {"formation_date":"2024-01-03","ts_code":"600001.SH","target_weight":1.0}
        ]);
        let input: Input = serde_json::from_value(account).unwrap();
        let orders = stock_cash_account::form_orders(&input).unwrap();
        let book = stock_cash_account::replay_formed_orders(&input,&orders).unwrap();
        let rows = serde_json::to_value(&book).unwrap();
        let last = &rows["daily_equity"][2];
        let cash = last["cash_cny"].as_f64().unwrap();
        assert!(0.0 < cash && cash < 0.01);
        assert_eq!(last["dividend_tax_payable_cny"],100.0);
        assert_eq!(last["dividend_tax_paid_cny"],0.0);
        let mut tables = stock_cash_tables::encode_book(&book,true).unwrap();
        audit_tables(&input,tables.len(),|name| checked_parquet_rows(name,
            Bytes::from(tables.remove(name).unwrap()),None),&|_,_,_|false,None).unwrap();
    }

    #[test]
    fn closed_stock_position_cannot_supply_a_stale_mark_on_reentry() {
        let mut account: Value = serde_json::from_str(include_str!("../examples/order-input.json")).unwrap();
        let days = ["2024-01-02","2024-01-03","2024-01-04","2024-01-05","2024-01-08"];
        let symbol = "600000.SH";
        let quote = |p: f64| json!({"open":p,"close":p,"pre_close":p,"volume":100000,
            "adv20":100000000,"up_limit":p*1.1,"down_limit":p*0.9});
        account["sessions"] = json!(days);
        account["start"] = json!(days[1]);
        account["end"] = json!(days[4]);
        account["initial_cash"] = json!(20000);
        account["quotes"] = json!([[quote(100.)],[quote(100.)],[quote(100.)],[quote(10.)],[quote(10.)]]);
        account["pauses"] = json!({(symbol):days[4]});
        let orders = [(1,"buy"),(2,"sell"),(4,"buy")].map(|(i,side)| serde_json::from_value::<StrategyOrder>(json!({
            "trade_date":days[i],"ts_code":symbol,"side":side,"quantity":100,"price":{"rule":"market_open"}
        })).unwrap());
        account["quotes"][4][0]["close"] = json!(100.0);
        let quoted: Input = serde_json::from_value(account.clone()).unwrap();
        let mut overstated = serde_json::to_value(stock_cash_account::replay_orders(&quoted,&orders).unwrap()).unwrap();
        overstated["positions"].as_array_mut().unwrap().last_mut().unwrap()["stale_valuation"] = json!(true);
        account["quotes"][4][0]["close"] = Value::Null;
        let gap: Input = serde_json::from_value(account).unwrap();
        for sequence in [&orders[..],&orders[2..]] {
            assert!(stock_cash_account::replay_orders(&gap,sequence).err().unwrap().to_string()
                .contains("Unexplained held stock cash quote gap"));
        }
        let files = stock_cash_tables::encode_book_rows(&overstated,false).unwrap();
        assert!(audit_fixture(&gap,&orders,files).unwrap_err().detail.contains("unexplained held valuation gap"));
    }

    #[test]
    fn fire_reserve_sale_meets_the_board_minimum_and_funds_withdrawals() {
        let mut account = two_stock_account(100.);
        let mut days = vec!["2024-01-30".to_owned(),"2024-01-31".to_owned()];
        for month in 1..32 {
            days.push(format!("{}-{:02}-01",2024 + month/12,month%12+1));
        }
        account["sessions"] = json!(days);
        account["start"] = json!(days[1]);
        account["end"] = json!(days.last());
        account["initial_cash"] = json!(100000);
        account["withdrawal"] = json!(true);
        account["codes"] = json!(["688001.SH","600000.SH"]);
        account["stocks"] = account["codes"].clone();
        let quote = |p: f64| json!({"open":p,"close":p,"pre_close":p,"volume":100000,
            "adv20":100000000,"up_limit":p*1.1,"down_limit":p*0.9});
        account["quotes"] = json!(vec![json!([quote(200.),quote(100.)]);days.len()]);
        account["targets"] = json!([
            {"formation_date":days[0],"ts_code":"688001.SH","target_weight":0.65},
            {"formation_date":days[0],"ts_code":"600000.SH","target_weight":0.35}
        ]);
        let input: Input = serde_json::from_value(account).unwrap();
        let orders = stock_cash_account::form_orders(&input).unwrap();
        let book = stock_cash_account::replay_formed_orders(&input,&orders).unwrap();
        let rows = serde_json::to_value(&book).unwrap();
        let sale = rows["orders"].as_array().unwrap().iter().find(|o| o["reason"]=="reserve_refill").unwrap();
        assert_eq!(sale["ts_code"],"688001.SH");
        assert_eq!(sale["requested_quantity"],-200);
        assert_eq!(sale["fill_quantity"],-200);
        for equity in rows["daily_equity"].as_array().unwrap() {
            assert_eq!(equity["unmet_withdrawal_cny"],0.0);
            assert_eq!(equity["reserve_breach"],false);
        }
        let mut files = stock_cash_tables::encode_book(&book,true).unwrap();
        audit_tables(&input,files.len(),|name| checked_parquet_rows(name,
            Bytes::from(files.remove(name).unwrap()),None),&|_,_,_|false,None).unwrap();
    }

    #[test]
    fn historical_order_rules_recompute_liquidation_and_recent_fills() {
        let day = vec![
            json!({"open":4.0,"close":4.0,"pre_close":4.0,"volume":10000.0,"adv20":1000000.0});
            4
        ];
        let sessions = [
            "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05",
            "2024-01-08", "2024-01-09", "2024-01-10",
        ];
        let input: Input = serde_json::from_value(json!({
            "sessions":sessions, "codes":["A","B","C","D"], "stocks":[],
            "quotes":vec![day; sessions.len()], "actions":[], "action_issues":[],
            "delisted":{}, "pauses":{}, "suspensions":[], "policy":"formation", "targets":[],
            "execution_units":"a_share_board_v1", "start":sessions[1], "end":sessions[6],
            "initial_cash":10000.0, "cost_multiple":1.0, "delay":0, "dividend_income":false,
            "withdrawal":false
        })).unwrap();
        let mut rules: FormationOrderRules = serde_json::from_value(json!({
            "schema":"qr-legacy-formation-v1", "source_sha256":"a".repeat(64), "formation_delay":1,
            "targets":[
                {"formation_date":sessions[0],"ts_code":"A","target_weight":0.2},
                {"formation_date":sessions[0],"ts_code":"B","target_weight":0.2},
                {"formation_date":sessions[0],"ts_code":"C","target_weight":0.2},
                {"formation_date":sessions[1],"ts_code":"A","target_weight":0.0},
                {"formation_date":sessions[1],"ts_code":"B","target_weight":0.2},
                {"formation_date":sessions[2],"ts_code":"B","target_weight":0.0},
                {"formation_date":sessions[5],"ts_code":"B","target_weight":0.2}
            ]
        })).unwrap();
        let order = |day, symbol, side, quantity| {
            serde_json::from_value::<StrategyOrder>(json!({
                "trade_date":sessions[day], "ts_code":symbol, "side":side, "quantity":quantity,
                "price":{"rule":"market_open"}
            })).unwrap()
        };
        let orders = vec![
            order(1,"A","buy",300), order(1,"B","buy",300), order(1,"C","buy",300),
            order(2,"A","sell",300), order(2,"B","sell",300), order(2,"C","sell",200),
            order(2,"D","buy",100), order(6,"B","sell",300),
        ];
        stock_cash_account::validate_orders_with_formation(&input, &orders, &rules).unwrap();
        let book = stock_cash_account::replay_orders_with_formation(&input, &orders, &rules).unwrap();
        let mut historical = serde_json::to_value(&book).unwrap();
        let rows = historical["orders"].as_array().unwrap();
        assert_eq!(rows[3]["fill_quantity"], -300);
        assert_eq!(rows[3]["formation"], sessions[1]);
        // A later zero target on the execution day is not the lagged formation.
        assert_eq!(rows[4]["status"], "adjacent_reversal_cooldown");
        // A sale of only part of the existing holding is not liquidation.
        assert_eq!(rows[5]["status"], "adjacent_reversal_cooldown");
        assert_eq!(rows[6]["status"], "below_min_notional");
        // Three empty sessions do not age the last account trading days.
        assert_eq!(rows[7]["status"], "adjacent_reversal_cooldown");
        let files = stock_cash_tables::encode_book(&book, false).unwrap();
        assert_eq!(audit_fixture_with_formation(&input, &orders, Some(&rules), files.clone())
            .unwrap().filled_orders, 4);
        historical["orders"][4]["status"] = json!("filled");
        let files = stock_cash_tables::encode_book_rows(&historical, false).unwrap();
        assert!(audit_fixture_with_formation(&input, &orders, Some(&rules), files).is_err());
        rules.targets.retain(|row| row.formation_date != sessions[5]);
        assert!(stock_cash_account::validate_orders_with_formation(&input, &orders, &rules)
            .unwrap_err().to_string().contains("no lagged formation"));
        assert!(stock_cash_account::replay_orders_with_formation(&input, &orders, &rules)
            .err().unwrap().to_string().contains("no lagged formation"));
        let actual = stock_cash_tables::encode_book(&book, false).unwrap();
        assert!(audit_fixture_with_formation(&input, &orders, Some(&rules), actual)
            .unwrap_err().detail.contains("no lagged formation"));

        let book = stock_cash_account::replay_orders(&input, &orders).unwrap();
        let standard = serde_json::to_value(&book).unwrap();
        let rows = standard["orders"].as_array().unwrap();
        assert_eq!(rows[4]["fill_quantity"], -300);
        assert_eq!(rows[5]["fill_quantity"], -200);
        assert_eq!(rows[6]["fill_quantity"], 100);
        let files = stock_cash_tables::encode_book(&book, false).unwrap();
        assert_eq!(audit_fixture(&input, &orders, files).unwrap().filled_orders, 7);
    }

    #[test]
    fn historical_order_audit_expires_entries_at_the_intraday_cutoff() {
        let sessions = ["2024-01-02", "2024-01-03", "2024-01-04"];
        let quote = json!({
            "open":6.0,"close":6.0,"pre_close":6.0,"volume":200000.0,"adv20":20000000.0
        });
        let day = json!([quote, quote]);
        let input: Input = serde_json::from_value(json!({
            "sessions":sessions, "codes":["FILLER","OLD"], "stocks":[], "quotes":[day, day, day],
            "actions":[], "action_issues":[], "delisted":{}, "pauses":{}, "suspensions":[],
            "policy":"formation", "targets":[], "execution_units":"a_share_board_v1",
            "start":sessions[1], "end":sessions[2], "initial_cash":1000000.0,
            "cost_multiple":1.0, "delay":0, "dividend_income":false, "withdrawal":false
        })).unwrap();
        let rules: FormationOrderRules = serde_json::from_value(json!({
            "schema":"qr-legacy-formation-v1", "source_sha256":"b".repeat(64), "formation_delay":1,
            "targets":[
                {"formation_date":sessions[0],"ts_code":"OLD","target_weight":0.1},
                {"formation_date":sessions[1],"ts_code":"OLD","target_weight":0.1}
            ]
        })).unwrap();
        let order = |day, symbol, side, quantity| {
            serde_json::from_value::<StrategyOrder>(json!({
                "trade_date":sessions[day], "ts_code":symbol, "side":side, "quantity":quantity,
                "price":{"rule":"market_open"}
            })).unwrap()
        };
        let filler = order(2, "FILLER", "buy", 100);
        let reversal = order(2, "OLD", "sell", 100);
        let mut orders = vec![order(1, "OLD", "buy", 200)];
        orders.extend(std::iter::repeat_n(filler.clone(), 199));
        orders.extend([reversal.clone(), filler, reversal, order(2, "OLD", "buy", 100)]);

        let book = stock_cash_account::replay_orders_with_formation(&input, &orders, &rules).unwrap();
        let value = serde_json::to_value(&book).unwrap();
        let rows = value["orders"].as_array().unwrap();
        assert_eq!(rows[200]["status"], "adjacent_reversal_cooldown");
        assert_eq!(rows[201]["fill_quantity"], 100);
        assert_eq!(rows[202]["fill_quantity"], -100);
        // The previous sale counts toward the capacity but not toward cooldown.
        assert_eq!(rows[203]["fill_quantity"], 100);
        let files = stock_cash_tables::encode_book(&book, false).unwrap();
        let report = audit_fixture_with_formation(&input, &orders, Some(&rules), files).unwrap();
        assert_eq!((report.orders, report.filled_orders), (204, 203));
    }

    fn audit_fixture(input: &Input, orders: &[StrategyOrder], files: stock_cash_tables::Members)
        -> Result<Report>
    {
        audit_fixture_with_formation(input, orders, None, files)
    }

    fn audit_fixture_with_formation(
        input: &Input,
        orders: &[StrategyOrder],
        rules: Option<&FormationOrderRules>,
        mut files: stock_cash_tables::Members,
    ) -> Result<Report> {
        let templates = stock_cash_tables::encode_book(
            &stock_cash_account::Book::empty_order_book(input), false,
        ).unwrap();
        audit_tables(
            input,
            files.len(),
            |name| checked_parquet_rows(
                name, Bytes::from(files.remove(name).unwrap()), Some(&templates[name]),
            ),
            &|_, _, _| false,
            Some((orders, rules)),
        )
    }

    #[test]
    fn opening_orders_reconcile_against_frozen_intent_and_market() {
        let quote = json!({
            "open": 10.0, "close": 10.0, "pre_close": 10.0, "volume": 9000.0,
            "adv20": 400000.0, "up_limit": 11.0, "down_limit": 9.0
        });
        let day = json!([quote, quote, quote]);
        let mut input: Input = serde_json::from_value(json!({
            "sessions": ["2024-01-02", "2024-01-03", "2024-01-04"],
            "codes": ["600000.SH", "510300.SH", "600001.SH"],
            "stocks": ["600000.SH", "600001.SH"],
            "quotes": [day, day, day],
            "actions": [{
                "event_id": "test-dividend", "ts_code": "600000.SH", "record_date": "2024-01-02",
                "ex_date": "2024-01-03", "pay_date": "2024-01-04", "pay_session": "2024-01-04",
                "cash_per_share": 0.1, "share_ratio": 0.0, "taxable_bonus_per_share": -0.0
            }],
            "action_issues": [{"ts_code":"000001.SZ","error":"outside this account"}], "delisted": {}, "pauses": {},
            "suspensions": [["2024-01-02", "600001.SH"]],
            "policy": "formation", "targets": [], "execution_units": "a_share_board_v1",
            "start": "2024-01-02", "end": "2024-01-04", "initial_cash": 2100.0,
            "cost_multiple": 1.0, "delay": 0, "dividend_income": true,
            "withdrawal": false, "slippage_bps": 10.0
        })).unwrap();
        let order = |date, code, side, quantity, price: Value| {
            serde_json::from_value::<StrategyOrder>(json!({
                "trade_date": date, "ts_code": code, "side": side, "quantity": quantity,
                "price": price
            })).unwrap()
        };
        let market = json!({"rule": "market_open"});
        let limit = |limit_price| json!({"rule": "open_limit", "limit_price": limit_price});
        let orders = vec![
            order("2024-01-02", "600000.SH", "buy", 100, limit(10.02)),
            order("2024-01-02", "600000.SH", "buy", 100, limit(10.03)),
            order("2024-01-02", "600000.SH", "sell", 100, market.clone()),
            order("2024-01-02", "600000.SH", "buy", 100, limit(10.0)),
            order("2024-01-02", "600001.SH", "buy", 100, market.clone()),
            order("2024-01-03", "510300.SH", "buy", 100, market.clone()),
            order("2024-01-03", "600000.SH", "sell", 100, limit(9.98)),
            order("2024-01-03", "510300.SH", "buy", 100, market.clone()),
            order("2024-01-03", "600000.SH", "sell", 100, market.clone()),
            order("2024-01-03", "600000.SH", "buy", 100, market.clone()),
            order("2024-01-04", "510300.SH", "sell", 100, limit(10.0)),
            order("2024-01-04", "600000.SH", "sell", 100, market.clone()),
            order("2024-01-04", "600000.SH", "buy", 100, market),
        ];
        stock_cash_account::validate_orders(&input, &orders).unwrap();
        input.delay = 2;
        assert!(stock_cash_account::validate_orders(&input, &orders).is_err());
        input.delay = 0;
        let book = stock_cash_account::replay_orders(&input, &orders).unwrap();
        let mut book = serde_json::to_value(book).unwrap();
        let rows = book["orders"].as_array().unwrap();
        assert_eq!(rows[0]["target_id"], "20240102:1:600000.SH");
        assert_eq!(rows[1]["target_id"], "20240102:2:600000.SH");
        assert_eq!(rows[1]["old_quantity"], 100);
        assert_eq!(rows[2]["status"], "lot_cash_or_t1");
        assert_eq!(rows[3]["status"], "limit_price_not_met");
        assert_eq!(rows[3]["limit_price"], 10.0);
        assert!(rows[3]["execution_price"].is_null());
        assert_eq!(rows[4]["status"], "suspended");
        assert_eq!(rows[5]["fill_quantity"], 0);
        assert_eq!(rows[6]["fill_quantity"], -100);
        assert_eq!(rows[7]["fill_quantity"], 100);
        assert_eq!(rows[8]["old_quantity"], 100);
        assert_eq!(rows[10]["status"], "limit_price_not_met");
        assert_eq!(rows[6]["dividend_tax_cny"], 2.0);
        assert_eq!(rows[8]["dividend_tax_cny"], 2.0);
        assert_eq!(book["daily_equity"][2]["dividend_tax_paid_cny"], 4.0);
        let position = book["positions"].as_array().unwrap().iter().find(|position| {
            position["trade_date"] == "2024-01-04" && position["ts_code"] == "600000.SH"
        }).unwrap();
        assert_eq!(position["fill_quantity"], 0);
        assert_eq!(position["position_after"], 100);
        assert!((position["signed_fill_notional"].as_f64().unwrap() - 2.0).abs() < 1e-8);
        assert!((position["traded_cny"].as_f64().unwrap() - 2000.0).abs() < 1e-8);
        assert!(position["pnl_contribution_cny"].as_f64().unwrap() < -10.0);

        let audit = |book: &Value| audit_fixture(
            &input, &orders, stock_cash_tables::encode_book_rows(book, false).unwrap()
        );
        let report = audit(&book).unwrap();
        assert_eq!(report.orders, 13);
        assert_eq!(report.filled_orders, 8);
        assert_eq!(report.action_postings, 2);
        assert_eq!(report.tax_rows, 2);
        let old_order_id = book["tax_ledger"][1]["target_id"].clone();
        book["tax_ledger"][1]["target_id"] = book["tax_ledger"][0]["target_id"].clone();
        assert!(audit(&book).is_err());
        book["tax_ledger"][1]["target_id"] = old_order_id;
        assert!(serde_json::from_value::<stock_cash_account::OrderPrice>(json!({
            "rule":"market_open","limit_price":10.0
        })).is_err());
        book["orders"][3]["status"] = json!("suspended");
        assert!(audit(&book).is_err());
        book["orders"][3]["status"] = json!("limit_price_not_met");
        book["orders"][3]["limit_price"] = json!(10.01);
        assert!(audit(&book).is_err());
        book["orders"][3]["limit_price"] = json!(10.0);
        book["corporate_action_issues"][0]["ts_code"] = json!("600000.SH");
        assert!(audit(&book).is_err());
        assert_eq!(decimal("-0.0").unwrap().0,0);
        assert!(decimal("-0.01").is_err());
        assert_eq!(decimal("+0.5").unwrap(),(5,10));

        let empty = stock_cash_account::replay_orders(&input, &[]).unwrap();
        let mut files = stock_cash_tables::encode_book(&empty, false).unwrap();
        assert_eq!(audit_fixture(&input, &[], files.clone()).unwrap().orders, 0);
        files.insert("orders", files["positions"].clone());
        assert_eq!(audit_fixture(&input, &[], files).unwrap_err().code, "stock_cash_audit_schema");
    }

    #[test]
    fn opening_limits_handle_tick_equality_and_share_one_daily_capacity() {
        let quotes = json!([
            {"open":4.4,"close":4.4,"pre_close":4.4,"volume":10000.0,"adv20":100000.0},
            {"open":16.4,"close":16.4,"pre_close":16.4,"volume":100000.0,"adv20":2000000.0}
        ]);
        let input: Input = serde_json::from_value(json!({
            "sessions":["2024-01-02","2024-01-03"], "codes":["510300.SH","510500.SH"],
            "stocks":[], "quotes":[quotes,quotes], "actions":[], "action_issues":[],
            "delisted":{}, "pauses":{}, "suspensions":[], "policy":"formation", "targets":[],
            "execution_units":"a_share_board_v1", "start":"2024-01-02", "end":"2024-01-03",
            "initial_cash":10000.0, "cost_multiple":1.0, "delay":0, "dividend_income":false,
            "withdrawal":false, "slippage_bps":25.0
        })).unwrap();
        let order = |trade_date, ts_code, side, quantity, limit_price: Option<f64>| {
            let price = limit_price.map_or(json!({"rule":"market_open"}), |price| {
                json!({"rule":"open_limit","limit_price":price})
            });
            serde_json::from_value::<StrategyOrder>(json!({
                "trade_date":trade_date, "ts_code":ts_code, "side":side, "quantity":quantity,
                "price":price
            })).unwrap()
        };
        let orders = vec![
            order("2024-01-02", "510300.SH", "buy", 100, Some(4.411)),
            order("2024-01-02", "510300.SH", "buy", 100, Some(4.410)),
            order("2024-01-02", "510300.SH", "buy", i64::MAX, None),
            order("2024-01-02", "510300.SH", "buy", 100, None),
            order("2024-01-02", "510500.SH", "buy", 200, None),
            order("2024-01-03", "510500.SH", "sell", 100, Some(16.360)),
            order("2024-01-03", "510500.SH", "sell", 100, Some(16.359)),
        ];
        let book = stock_cash_account::replay_orders(&input, &orders).unwrap();
        let rows = serde_json::to_value(&book).unwrap();
        let quantity: Vec<_> = rows["orders"].as_array().unwrap().iter()
            .map(|row| row["fill_quantity"].as_i64().unwrap()).collect();
        assert_eq!(quantity, [100, 0, 100, 0, 200, 0, -100]);
        assert_eq!(rows["orders"][1]["status"], "limit_price_not_met");
        assert_eq!(rows["orders"][2]["status"], "partial_capacity_or_cash");
        assert_eq!(rows["orders"][5]["status"], "limit_price_not_met");
        let files = stock_cash_tables::encode_book(&book, false).unwrap();
        assert_eq!(audit_fixture(&input, &orders, files).unwrap().filled_orders, 4);
    }
}
