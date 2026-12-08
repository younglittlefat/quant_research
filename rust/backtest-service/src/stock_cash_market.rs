//! Input-only projection of admitted mainland cash account source contracts.
use crate::{
    dividend_definition::{self, RULES as DCS_RULES},
    stock_cash_account::{Action, Exchange, ExecutionClockVersion, ExecutionUnits, Input, Issue, Policy, Quote, Target},
    trend_signal_rolling::rolling_mean,
};
use bytes::Bytes;
use chrono::{DateTime, NaiveDate, Utc};
use parquet::{
    file::reader::{FileReader, SerializedFileReader},
    record::{Field, Row},
};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet},
    io::{Cursor, Read},
};

#[path = "dividend_search_market.rs"]
mod search;
pub use search::{dividend_search_targets, load_dividend_search_market, DividendSearchMarket};
#[path = "fire_native197_market.rs"]
mod fire_native197;
pub use fire_native197::{load_fire_native197_market, FireNative197FormationInput, FireNative197Market};
#[cfg(test)]
pub use fire_native197::load_fire43_exchange_audit_market;
#[path = "fire49_formation.rs"]
mod fire49;
pub use fire49::{form_fire49, Fire49Formation, Fire49Input};
#[path = "fire_paid_cash.rs"]
mod fire_paid_cash;
#[path = "fire65_formation.rs"]
mod fire65;
pub use fire65::form_fire65;
#[path = "fire54_formation.rs"]
mod fire54;
pub use fire54::form_fire54;
#[path = "fire66_formation.rs"]
mod fire66;
pub use fire66::form_fire66;
#[path = "fire_amount_formation.rs"]
mod fire_amount;
pub use fire_amount::{FireAmountInputs, FireAmountRule};
#[path = "fire_deployed_signal.rs"]
mod fire_deployed;
pub use fire_deployed::{form_deployed_fire, FireBaseFormation};
#[path = "fire_daily_inverse_risk.rs"]
mod fire_inverse_risk;
pub use fire_inverse_risk::{form_fire_inverse_risk, FireDailyFormation};
#[path = "fire_service_market.rs"]
mod fire_service_market;
pub(crate) use fire_service_market::{form_daily_service_market, FireServiceMarket};
#[cfg(test)]
#[path = "fire_representative_witness.rs"]
mod fire_representative_witness;
#[cfg(test)]
pub use fire_representative_witness::{load_fire_special_comparison, FireSpecialComparison};

#[derive(Debug)]
pub struct MarketError(String);
impl std::fmt::Display for MarketError {
    fn fmt(&self, out: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        out.write_str(&self.0)
    }
}
impl std::error::Error for MarketError {}

type Result<T> = std::result::Result<T, MarketError>;

fn invalid(message: impl Into<String>) -> MarketError {
    MarketError(message.into())
}

pub(crate) fn service_source_error(message: impl Into<String>) -> MarketError {
    invalid(message)
}
fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}
fn hash(value: &Value) -> Result<String> {
    serde_json::to_vec(value)
        .map(|bytes| digest(&bytes))
        .map_err(|error| invalid(error.to_string()))
}
fn json(bytes: &[u8]) -> Result<Value> {
    serde_json::from_slice(bytes)
        .map_err(|error| invalid(format!("Stock cash source JSON: {error}")))
}
fn hex_hash(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|digit| digit.is_ascii_digit() || (b'a'..=b'f').contains(&digit))
}
fn as_text(value: &Value) -> Result<&str> {
    value
        .as_str()
        .filter(|value| !value.is_empty())
        .ok_or_else(|| invalid("Expected a nonempty stock cash source string"))
}
fn array(value: &Value) -> Result<&[Value]> {
    value
        .as_array()
        .map(Vec::as_slice)
        .ok_or_else(|| invalid("Expected a stock cash source array"))
}
fn object(value: &Value) -> Result<&Map<String, Value>> {
    value
        .as_object()
        .ok_or_else(|| invalid("Expected a stock cash source object"))
}
fn fields(value: &Value, names: &[&str]) -> Result<()> {
    let map = object(value)?;
    if map.len() != names.len() || names.iter().any(|key| !map.contains_key(*key)) {
        return Err(invalid(format!(
            "Stock cash source differs from declared fields: {names:?}"
        )));
    }
    Ok(())
}
fn positive(value: f64) -> bool {
    value.is_finite() && value > 0.0
}

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SourceRef {
    pub sha256: String,
    pub bytes: usize,
}
impl SourceRef {
    fn check(&self, raw: &[u8], name: &str) -> Result<()> {
        if self.bytes == 0 || self.bytes != raw.len() || self.sha256 != digest(raw) {
            Err(invalid(format!(
                "Stock cash source hash or size differs: {name}"
            )))
        } else {
            Ok(())
        }
    }
}

fn parse_date(raw: &str) -> Result<NaiveDate> {
    let (text, format) = match raw.len() {
        8 => (raw, "%Y%m%d"),
        10 => (raw, "%Y-%m-%d"),
        19 if raw.ends_with(" 00:00:00") => (&raw[..10], "%Y-%m-%d"),
        _ => {
            return Err(invalid(format!(
                "Unsupported stock cash calendar date: {raw}"
            )))
        }
    };
    NaiveDate::parse_from_str(text, format)
        .ok()
        .filter(|value| value.format(format).to_string() == text)
        .ok_or_else(|| invalid(format!("Invalid stock cash calendar date: {raw}")))
}
fn day(value: &Value) -> Result<NaiveDate> {
    parse_date(as_text(value)?)
}
fn empty_quote() -> Quote {
    Quote {
        open: None,
        close: None,
        pre_close: None,
        volume: None,
        adv20: None,
        up_limit: None,
        down_limit: None,
    }
}
fn calendar(values: Vec<NaiveDate>) -> Result<Vec<String>> {
    if values.len() < 2 || values.windows(2).any(|pair| pair[0] >= pair[1]) {
        return Err(invalid(
            "Stock cash calendar is empty, repeated or out of order",
        ));
    }
    Ok(values.into_iter().map(|date| date.to_string()).collect())
}

fn read_rows(raw: &[u8], mut visit: impl FnMut(Row) -> Result<()>) -> Result<()> {
    let fail = |error: parquet::errors::ParquetError| {
        invalid(format!("Stock cash source Parquet: {error}"))
    };
    let reader = SerializedFileReader::new(Bytes::copy_from_slice(raw)).map_err(fail)?;
    for row in reader.get_row_iter(None).map_err(fail)? {
        visit(row.map_err(fail)?)?;
    }
    Ok(())
}
fn column<'a>(row: &'a Row, name: &str) -> Result<&'a Field> {
    row.get_column_iter()
        .find_map(|(key, field)| (key == name).then_some(field))
        .ok_or_else(|| invalid(format!("Stock cash source Parquet field absent: {name}")))
}
fn text<'a>(row: &'a Row, name: &str) -> Result<&'a str> {
    match column(row, name)? {
        Field::Str(value) if !value.is_empty() => Ok(value),
        _ => Err(invalid(format!(
            "Stock cash source Parquet field {name} must be nonempty text"
        ))),
    }
}
fn parquet_date(row: &Row, name: &str) -> Result<NaiveDate> {
    match column(row, name)? {
        Field::Str(value) => parse_date(value),
        Field::Long(value) if value.rem_euclid(86_400_000_000_000) == 0 => {
            DateTime::<Utc>::from_timestamp(value / 1_000_000_000, 0)
                .map(|value| value.date_naive())
                .ok_or_else(|| invalid(format!("Stock cash timestamp out of range: {name}")))
        }
        _ => Err(invalid(format!(
            "Stock cash field is not a text date or midnight timestamp: {name}"
        ))),
    }
}
fn optional_number(row: &Row, name: &str) -> Result<Option<f64>> {
    match column(row, name)? {
        Field::Null => Ok(None),
        Field::Double(value) if value.is_nan() => Ok(None),
        Field::Double(value) if value.is_finite() => Ok(Some(*value)),
        _ => Err(invalid(format!(
            "Stock cash source Parquet field {name} must be a nullable float64"
        ))),
    }
}
fn number(row: &Row, name: &str) -> Result<f64> {
    optional_number(row, name)?.ok_or_else(|| invalid(format!("Missing stock cash quote: {name}")))
}

#[derive(Clone)]
struct Market {
    sessions: Vec<String>,
    codes: Vec<String>,
    stocks: Vec<String>,
    quotes: Vec<Vec<Quote>>,
    actions: Vec<Action>,
    issues: Vec<Issue>,
    suspensions: Vec<(String, String)>,
    delisted: BTreeMap<String, String>,
    pauses: BTreeMap<String, String>,
}
fn plan_clock(execution: &Value) -> Result<ExecutionClockVersion> {
    execution.get("opening_clock").cloned().map(serde_json::from_value).transpose()
        .map(|value| value.unwrap_or_default()).map_err(|_| invalid("Unknown execution clock"))
}

struct AccountTerms {
    start: String,
    end: String,
    capital: f64,
    cost: f64,
    delay: usize,
    policy: Policy,
    withdrawal: bool,
    mixed: bool,
    exchange: Option<Exchange>,
    live_cost: bool,
}
impl Market {
    fn account(self, targets: Vec<Target>, terms: AccountTerms) -> Result<Input> {
        let start = parse_date(&terms.start)?.to_string();
        let end = parse_date(&terms.end)?.to_string();
        let first = self.sessions.partition_point(|session| session < &start);
        let after = self.sessions.partition_point(|session| session <= &end);
        if self.sessions.first().is_none_or(|day| day > &start)
            || self.sessions.last().is_none_or(|day| day < &end)
            || after.saturating_sub(first) < 2
            || first < terms.delay
        {
            return Err(invalid(
                "Stock cash funded window or preceding execution clock is missing",
            ));
        }
        let codes: BTreeSet<_> = self.codes.iter().map(String::as_str).collect();
        let mut groups = BTreeMap::<String, (f64, BTreeSet<usize>, bool)>::new();
        let mut keys = BTreeSet::new();
        for target in &targets {
            if !codes.contains(target.ts_code.as_str())
                || self.sessions.binary_search(&target.formation_date).is_err()
                || !target.target_weight.is_finite()
                || target.target_weight < 0.0
                || !keys.insert((&target.formation_date, &target.ts_code))
            {
                return Err(invalid(format!(
                    "Invalid stock cash target: {}/{}",
                    target.formation_date, target.ts_code
                )));
            }
            let (gross, ranks, core) = groups.entry(target.formation_date.to_owned()).or_default();
            *gross += target.target_weight;
            *core |= target.ts_code == CORE;
            if *gross > 1.0 + 1e-9
                || terms.mixed
                    && !target
                        .priority
                        .is_some_and(|priority| ranks.insert(priority))
            {
                return Err(invalid(format!(
                    "Stock cash target weight or rank differs: {}",
                    target.formation_date
                )));
            }
        }
        if groups.is_empty()
            || terms.policy == Policy::CoreCash && groups.values().any(|(_, _, core)| !core)
            || terms.policy == Policy::DailyCarry
                && !groups.contains_key(&self.sessions[first - terms.delay])
        {
            return Err(invalid(
                "Stock cash formation policy is missing its admitted source rows",
            ));
        }
        Ok(Input {
            trend_market: None,
            opening_clock: ExecutionClockVersion::default(),
            valuation_halts: Vec::new(),
            sessions: self.sessions,
            codes: self.codes,
            stocks: self.stocks,
            quotes: self.quotes,
            actions: self.actions,
            action_issues: self.issues,
            suspensions: self.suspensions,
            delisted: self.delisted,
            pauses: self.pauses,
            targets,
            policy: terms.policy,
            start,
            end,
            execution_units: ExecutionUnits::AShareBoardV1,
            initial_cash: terms.capital,
            cost_multiple: terms.cost,
            delay: terms.delay,
            dividend_income: terms.mixed,
            withdrawal: terms.withdrawal,
            slippage_bps: terms.live_cost.then_some(5.0 * terms.cost),
            statutory_fixed: terms.live_cost,
            slot_limit: (terms.policy == Policy::Formation && !terms.mixed).then_some(14),
            share_exchange: terms.exchange,
            trailing_yields: None,
        })
    }
}

const CORE: &str = "510880.SH";
const ALTERNATE: &str = "515180.SH";
const DCS_NAMES: [&str; 8] = [
    "input/calendar.parquet",
    "input/etf_master.parquet",
    "input/510880-warmup.parquet",
    "input/quotes_verified/510880.SH.parquet",
    "input/quotes_verified/515180.SH.parquet",
    "input/suspensions.parquet",
    "prepared/fund-notices.json",
    "prepared/issues.json",
];
const DCS_STUDY: &str = "dividend-income-core-satellite-20261201";
const DCS_ROLES: [&str; 3] = ["candidate", "base", "control"];
const DCS_SCENARIOS: [&str; 4] = ["normal", "high_cost", "delayed", "capital_500k"];
const DCS_HISTORY: &str = "2019-11-01";
const DCS_END: &str = "2026-11-30";

fn dcs_window(cohort: &str) -> Result<(String, String)> {
    if cohort == "continuous" {
        return Ok(("2020-01-01".into(), DCS_END.into()));
    }
    let year = cohort
        .strip_prefix("cash_start_")
        .and_then(|year| year.parse::<i32>().ok())
        .filter(|year| (2020..=2026).contains(year) && cohort == format!("cash_start_{year}"))
        .ok_or_else(|| invalid("Unknown stock cash dividend cohort"))?;
    Ok((
        format!("{year}-01-01"),
        if year == 2026 {
            DCS_END.into()
        } else {
            format!("{year}-12-31")
        },
    ))
}

fn dcs_scenario(scenario: &str) -> Result<(f64, f64, usize)> {
    match scenario {
        "normal" => Ok((1_000_000.0, 1.0, 1)),
        "high_cost" => Ok((1_000_000.0, 2.0, 1)),
        "delayed" => Ok((1_000_000.0, 1.0, 2)),
        "capital_500k" => Ok((500_000.0, 1.0, 1)),
        _ => Err(invalid("Unknown stock cash dividend execution scenario")),
    }
}

#[derive(Serialize)]
pub struct DcsDistribution {
    code: String,
    id: String,
    visible: String,
    record: String,
    ex: String,
    pay: String,
    amount: f64,
    source_sha256: String,
}
#[derive(Serialize)]
pub struct DcsHistory {
    pub sessions: Vec<String>,
    pub close: BTreeMap<String, Vec<Option<f64>>>,
    pub distributions: Vec<DcsDistribution>,
    pub conversions: Vec<Value>,
    pub cash_history_start: BTreeMap<String, String>,
}
pub struct DcsMarket {
    clock: ExecutionClockVersion,
    market: Market,
    pub history: DcsHistory,
    pub candidate: String,
    pub rule: String,
    pub control: String,
    pub core_weight: f64,
}
impl DcsMarket {
    pub fn account(
        &self,
        role: &str,
        cohort: &str,
        scenario: &str,
        targets: Vec<Target>,
    ) -> Result<Input> {
        if !DCS_ROLES.contains(&role) {
            return Err(invalid("Unknown stock cash dividend account role"));
        }
        // Signal warmup begins before the execution market. The Python
        // account only observes formations on its own session calendar.
        let first = self.market.sessions.first()
            .ok_or_else(|| invalid("Missing DCS execution sessions"))?.clone();
        let mut executable = Vec::with_capacity(targets.len());
        for target in targets {
            let parsed = parse_date(&target.formation_date)?;
            if parsed.to_string() != target.formation_date {
                return Err(invalid("Noncanonical DCS formation date"));
            }
            if target.formation_date >= first { executable.push(target); }
        }
        let (start, end) = dcs_window(cohort)?;
        let (capital, cost, delay) = dcs_scenario(scenario)?;
        let mut input = self.market.clone().account(
            executable,
            AccountTerms {
                start,
                end,
                capital,
                cost,
                delay,
                policy: Policy::CoreCash,
                withdrawal: false,
                mixed: true,
                exchange: None,
                live_cost: false,
            },
        )?;
        input.opening_clock = self.clock;
        Ok(input)
    }
}

fn dcs_definition(plan: &Value, raw: &[u8]) -> Result<(String, usize, f64, Map<String, Value>)> {
    let execution = &plan["execution"];
    let templated=execution.get("template_plan_sha256").is_some();
    let mut names = vec!["definition_ref", "candidate", "sources"];
    if templated { names.push("template_plan_sha256"); }
    if execution.get("opening_clock").is_some() { names.push("opening_clock"); }
    fields(execution, &names)?;
    let source_ref: SourceRef = serde_json::from_value(execution["definition_ref"].clone())
        .map_err(|error| invalid(error.to_string()))?;
    source_ref.check(raw, "dividend definition")?;
    let definition = json(raw)?;
    let cohort = std::iter::once("continuous".to_owned())
        .chain((2020..=2026).map(|year| format!("cash_start_{year}")))
        .collect::<Vec<_>>();
    let cohorts = cohort
        .iter()
        .map(|name| {
            let (start, end) = dcs_window(name)?;
            Ok((name.clone(), serde_json::json!([start, end])))
        })
        .collect::<Result<Map<String, Value>>>()?;
    let scenarios = DCS_SCENARIOS
        .iter()
        .map(|name| {
            let (capital, cost, delay) = dcs_scenario(name)?;
            Ok((
                name.to_string(),
                serde_json::json!([capital as u64, cost as u64, delay]),
            ))
        })
        .collect::<Result<Map<String, Value>>>()?;
    let rules: Map<_, _> = DCS_RULES
        .iter()
        .enumerate()
        .map(|(index, (rule, control))| {
            (
                format!("DCS{:02}", index + 1),
                serde_json::json!([rule, control]),
            )
        })
        .collect();
    let expected_source = json(include_bytes!(
        "../../../src/quant_research_backtest_service/dividend_core_satellite_sources.json"
    ))?;
    let candidate = as_text(&execution["candidate"])?;
    let (study,weight,rule) = if definition["schema"] == "qr-dividend-core-satellite-v1" {
        fields(&definition, &["schema","lane","market_history_start","core_etf","alternate_etf",
            "cohorts","scenarios","study_id","core_weight","source_sha256","candidates"])?;
        let rule_name = as_text(&definition["candidates"][candidate][0])?;
        let rule = DCS_RULES.iter().position(|entry| entry.0 == rule_name)
            .ok_or_else(|| invalid("Unapproved dividend core-satellite rule"))?;
        if templated || definition["study_id"] != DCS_STUDY || definition["lane"] != plan["lane"]
            || definition["market_history_start"] != DCS_HISTORY || definition["core_weight"] != "0.70"
            || definition["alternate_etf"] != ALTERNATE || definition["core_etf"] != CORE
            || definition["cohorts"].as_object() != Some(&cohorts)
            || definition["scenarios"].as_object() != Some(&scenarios)
            || definition["candidates"].as_object() != Some(&rules)
            || definition["source_sha256"] != expected_source {
            return Err(invalid("Unpinned dividend core-satellite v1 contract"));
        }
        (DCS_STUDY,0.70,rule)
    } else {
        dividend_definition::validate_variant(&definition).map_err(invalid)?;
        if templated && !execution["template_plan_sha256"].as_str().is_some_and(hex_hash) {
            return Err(invalid("Invalid dividend template identity"));
        }
        let study=as_text(&definition["study_id"])?;
        let rule_name=as_text(&definition["candidates"][candidate])?;
        let rule=DCS_RULES.iter().position(|entry|entry.0==rule_name)
            .ok_or_else(||invalid("Unapproved dividend core-satellite candidate"))?;
        let weight=as_text(&definition["core_weight"])?.parse::<f64>()
            .map_err(|_|invalid("Invalid dividend core weight"))?;
        (study,weight,rule)
    };
    let approved = plan["accounts"]
        .as_array()
        .ok_or_else(|| invalid("Dividend account matrix is absent"))?;
    let mut account_keys = BTreeSet::new();
    for row in approved {
        fields(row, &["role", "cohort", "scenario"])?;
        let role = as_text(&row["role"])?;
        let scenario = as_text(&row["scenario"])?;
        let cohort = as_text(&row["cohort"])?;
        dcs_window(cohort)?;
        dcs_scenario(scenario)?;
        if !DCS_ROLES.contains(&role) || !account_keys.insert((role, cohort, scenario)) {
            return Err(invalid(
                "Dividend registered account matrix contains an unsupported row",
            ));
        }
    }
    if plan["lane"] != "a_share_dividend_income"
        || plan["runner"] != "dividend_core_satellite"
        || plan["task_id"] != study
        || plan["trial_id"] != format!("{study}:{candidate}")
        || account_keys.len() != 96
        || plan["definition_sha256"] != hash(&serde_json::json!({"definition_sha256":source_ref.sha256,"candidate":candidate}))?
        || plan["plan_revision"] != hash(execution)?
    {
        return Err(invalid("Unpinned dividend core-satellite account contract"));
    }
    fields(&execution["sources"], &DCS_NAMES)?;
    Ok((
        candidate.to_owned(),
        rule,
        weight,
        object(&execution["sources"])?.clone(),
    ))
}

#[derive(Clone, PartialEq)]
struct RawEtfQuote {
    date: NaiveDate,
    open: f64,
    close: f64,
    pre_close: f64,
    volume: f64,
    amount: f64,
    up_limit: Option<f64>,
    down_limit: Option<f64>,
}
impl RawEtfQuote {
    fn equal_history(&self, other: &Self) -> bool {
        self.date == other.date
            && self.open == other.open
            && self.close == other.close
            && self.pre_close == other.pre_close
            && self.volume == other.volume
            && self.amount == other.amount
    }
}

fn etf_prices(raw: &[u8], code: &str, warmup: bool) -> Result<Vec<RawEtfQuote>> {
    let mut quotes = Vec::new();
    read_rows(raw, |row| {
        if text(&row, "ts_code")? != code {
            return Err(invalid(format!("Unexpected security in {code} quote file")));
        }
        let date = parquet_date(&row, "trade_date")?;
        let (open, close, pre_close, volume, amount) = (
            number(&row, "open")?,
            number(&row, "close")?,
            number(&row, "pre_close")?,
            number(&row, "volume")?,
            number(&row, "amount")?,
        );
        if ![open, close, pre_close, volume, amount]
            .into_iter()
            .all(positive)
        {
            return Err(invalid(format!(
                "Unusable dividend raw quote: {date}/{code}"
            )));
        }
        let (up_limit, down_limit) = if warmup {
            (None, None)
        } else {
            (
                optional_number(&row, "up_limit")?,
                optional_number(&row, "down_limit")?,
            )
        };
        quotes.push(RawEtfQuote {
            date,
            open,
            close,
            pre_close,
            volume,
            amount,
            up_limit,
            down_limit,
        });
        Ok(())
    })?;
    if !warmup {
        quotes.sort_by_key(|quote| quote.date);
    }
    Ok(quotes)
}

fn check_quote_scope(
    raw: &[RawEtfQuote],
    expected: &[NaiveDate],
    code: &str,
    event_days: &BTreeSet<(String, NaiveDate)>,
) -> Result<()> {
    if raw
        .iter()
        .map(|quote| quote.date)
        .ne(expected.iter().copied())
    {
        return Err(invalid(format!("Dividend quote calendar differs: {code}")));
    }
    for pair in raw.windows(2) {
        if (pair[0].close - pair[1].pre_close).abs() > 0.00101
            && !event_days.contains(&(code.to_owned(), pair[1].date))
        {
            return Err(invalid(format!(
                "Unexplained dividend reference reset: {}/{}",
                pair[1].date, code
            )));
        }
    }
    Ok(())
}

fn next_session(days: &[NaiveDate], date: NaiveDate, after: bool) -> Result<NaiveDate> {
    let index = days.partition_point(|day| *day < date || after && *day == date);
    days.get(index)
        .copied()
        .ok_or_else(|| invalid(format!("Stock cash ex/payment clock missing after {date}")))
}

/// Load the eight operator-approved DCS v1 or v2 source members. The caller supplies
/// an authenticated plan and a CAS reader. This function verifies every member
/// before projecting it and never calls the signal or account engines.
pub fn load_dcs_market(
    plan: &Value,
    definition: &[u8],
    read: impl Fn(&SourceRef) -> Result<Vec<u8>>,
) -> Result<DcsMarket> {
    let (candidate, rule_index, core_weight, refs) = dcs_definition(plan, definition)?;
    let expected = json(include_bytes!(
        "../../../src/quant_research_backtest_service/dividend_core_satellite_sources.json"
    ))?;
    let mut sources = BTreeMap::new();
    for name in DCS_NAMES {
        let reference: SourceRef = serde_json::from_value(refs[name].clone())
            .map_err(|error| invalid(error.to_string()))?;
        if expected[name] != reference.sha256 {
            return Err(invalid(format!("Unpinned DCS market source: {name}")));
        }
        let raw = read(&reference)?;
        reference.check(&raw, name)?;
        sources.insert(name, raw);
    }
    let codes = [CORE, ALTERNATE];
    let mut days = Vec::new();
    read_rows(&sources["input/calendar.parquet"], |row| {
        match column(&row, "is_open")? {
            Field::Long(1) => days.push(parquet_date(&row, "cal_date")?),
            Field::Long(0) => (),
            _ => return Err(invalid("Unsupported DCS calendar open flag")),
        }
        Ok(())
    })?;
    let all_sessions = calendar(days.clone())?;
    let history_start = parse_date(DCS_HISTORY)?;
    let end = parse_date(DCS_END)?;
    let start_index = days.partition_point(|day| *day < history_start);
    let sessions = &days[start_index..];
    if sessions.first() != Some(&history_start) || sessions.last() != Some(&end) {
        return Err(invalid(
            "DCS market coverage differs from its frozen calendar",
        ));
    }
    let mut listings = BTreeMap::new();
    read_rows(&sources["input/etf_master.parquet"], |row| {
        let code = text(&row, "ts_code")?;
        if codes.contains(&code) {
            if !matches!(column(&row, "delist_date")?, Field::Null)
                || listings
                    .insert(code.to_owned(), parquet_date(&row, "list_date")?)
                    .is_some()
            {
                return Err(invalid(format!("Unsupported DCS listing: {code}")));
            }
        }
        Ok(())
    })?;
    if listings.len() != codes.len() {
        return Err(invalid("A DCS listing is missing"));
    }

    let notice = json(&sources["prepared/fund-notices.json"])?;
    let coverage = day(&notice["discovery_from"])?;
    if day(&notice["observation_cutoff"])? != end {
        return Err(invalid("DCS source notice cutoff differs"));
    }
    let issues = json(&sources["prepared/issues.json"])?;
    for source in [
        &notice["unresolved_cash_actions"],
        &notice["share_actions"],
        &issues,
    ] {
        for event in array(source)? {
            if codes.contains(&as_text(&event["ts_code"])?) {
                return Err(invalid(format!(
                    "Unresolved DCS corporate action: {}",
                    event["ts_code"]
                )));
            }
        }
    }
    read_rows(&sources["input/suspensions.parquet"], |row| {
        if codes.contains(&text(&row, "ts_code")?)
            && matches!(column(&row,"suspend_type")?, Field::Str(value) if value == "S")
        {
            return Err(invalid(
                "DCS instrument suspension needs separate session evidence",
            ));
        }
        Ok(())
    })?;

    let mut declared = BTreeSet::new();
    let mut event_days = BTreeSet::new();
    let mut history_distributions = Vec::new();
    let mut actions = Vec::new();
    for row in array(&notice["cash_actions"])? {
        let symbol = as_text(&row["ts_code"])?;
        if !codes.contains(&symbol) {
            continue;
        }
        let id = as_text(&row["event_id"])?;
        let source = as_text(&row["source_sha256"])?;
        let source_ref = as_text(&row["source_ref"])?;
        let record = day(&row["record_date"])?;
        let ex = day(&row["ex_date"])?;
        let pay = day(&row["pay_date"])?;
        let visible = next_session(&days, day(&row["announcement_date"])?, true)?;
        let amount = row["cash_per_record_share"]
            .as_str()
            .and_then(|amount| amount.parse::<f64>().ok())
            .or_else(|| row["cash_per_record_share"].as_f64())
            .filter(|value| positive(*value))
            .ok_or_else(|| {
                invalid(format!(
                    "DCS cash distribution lacks a positive amount: {id}"
                ))
            })?;
        if !declared.insert(id)
            || !hex_hash(source)
            || visible > record
            || listings[symbol] > record
            || record >= ex
            || ex > pay
            || pay > end
        {
            return Err(invalid(format!(
                "DCS entitlement chronology or identity differs: {id}"
            )));
        }
        event_days.insert((symbol.to_owned(), ex));
        history_distributions.push(DcsDistribution {
            code: symbol.to_owned(),
            id: id.to_owned(),
            visible: visible.to_string(),
            record: record.to_string(),
            ex: ex.to_string(),
            pay: pay.to_string(),
            amount,
            source_sha256: source.to_owned(),
        });
        if ex >= history_start {
            let source_amount = row["cash_per_record_share"]
                .as_str()
                .map(str::parse)
                .transpose()
                .map_err(|error| invalid(format!("DCS decimal source amount: {error}")))?
                .or_else(|| row["cash_per_record_share"].as_number().cloned())
                .ok_or_else(|| invalid("Missing DCS decimal cash amount"))?;
            if days.binary_search(&record).is_err() || days.binary_search(&ex).is_err() {
                return Err(invalid(format!(
                    "DCS entitlement dates leave the market sessions: {id}"
                )));
            }
            actions.push(Action {
                event_id: id.to_owned(),
                ts_code: symbol.to_owned(),
                record_date: record.to_string(),
                ex_date: ex.to_string(),
                pay_date: Some(pay.to_string()),
                pay_session: Some(next_session(&days, pay, false)?.to_string()),
                share_available_date: Some(ex.to_string()),
                cash_per_share: source_amount,
                share_ratio: 0.0,
                taxable_bonus_per_share: 0.into(),
                source_ref: Some(source_ref.to_owned()),
                distribution_type: Some("fund_notice".into()),
                action_type: None,
                source_sha256: None,
                conversion_ratio: None,
                conversion_rounding: None,
                conversion_confirmation_sha256: None,
            });
        }
    }

    let warmup = etf_prices(&sources["input/510880-warmup.parquet"], CORE, true)?;
    let warmup_end =
        days.partition_point(|day| *day <= NaiveDate::from_ymd_opt(2019, 12, 31).unwrap());
    check_quote_scope(&warmup, &days[..warmup_end], CORE, &event_days)?;
    let mut quotes = vec![vec![empty_quote(); codes.len()]; sessions.len()];
    let mut close = BTreeMap::new();
    for (column, code) in codes.into_iter().enumerate() {
        let name = format!("input/quotes_verified/{code}.parquet");
        let source = etf_prices(&sources[name.as_str()], code, false)?;
        let listing = sessions.partition_point(|day| *day < listings[code]);
        check_quote_scope(&source, &sessions[listing..], code, &event_days)?;
        let mut marks = vec![None; days.len()];
        if code == CORE {
            let mut overlap = 0;
            for row in &warmup {
                let index = days.binary_search(&row.date).unwrap();
                if index < start_index {
                    marks[index] = Some(row.close);
                }
                if let Ok(index) = source.binary_search_by_key(&row.date, |quote| quote.date) {
                    overlap += 1;
                    if !row.equal_history(&source[index]) {
                        return Err(invalid(
                            "DCS signal warmup differs from raw execution quote",
                        ));
                    }
                }
            }
            if overlap != 43 {
                return Err(invalid("DCS quote warmup overlap differs"));
            }
        }
        let amounts = source
            .iter()
            .map(|quote| quote.amount * 1000.0)
            .collect::<Vec<_>>();
        let means = rolling_mean(&amounts, 20);
        for (index, row) in source.into_iter().enumerate() {
            let i = listing + index;
            marks[start_index + i] = Some(row.close);
            quotes[i][column] = Quote {
                open: Some(row.open),
                close: Some(row.close),
                pre_close: Some(row.pre_close),
                volume: Some(row.volume),
                adv20: index.checked_sub(1).and_then(|index| means[index]),
                up_limit: row.up_limit,
                down_limit: row.down_limit,
            };
        }
        close.insert(code.to_owned(), marks);
    }
    let cash_history_start = listings
        .into_iter()
        .map(|(code, day)| (code, day.max(coverage).to_string()))
        .collect();
    Ok(DcsMarket {
        clock: plan_clock(&plan["execution"])?,
        market: Market {
            sessions: all_sessions[start_index..].to_vec(),
            codes: codes.map(str::to_owned).to_vec(),
            stocks: Vec::new(),
            quotes,
            actions,
            issues: Vec::new(),
            suspensions: Vec::new(),
            delisted: BTreeMap::new(),
            pauses: BTreeMap::new(),
        },
        history: DcsHistory {
            sessions: all_sessions,
            close,
            distributions: history_distributions,
            conversions: Vec::new(),
            cash_history_start,
        },
        candidate,
        rule: DCS_RULES[rule_index].0.to_owned(),
        control: DCS_RULES[rule_index].1.to_owned(),
        core_weight,
    })
}

const FIRE_V5: &str = "34d39db5c43c6957565bbd209f16994f48a51da3cf41e7a34ff739507e310675";
const FIRE_STRATEGY: &str = "bank_fire_i9a3_exdiv_reentry_margin_veto";
const FIRE_SOURCE: &str = "33fbbecca246921dfbccdb96c518d38c6a193c120d310d7e1767eca3f9c12673";
const FIRE_MATRIX_NAMES: [&str; 7] = [
    "open.npy",
    "close.npy",
    "pre_close.npy",
    "volume.npy",
    "adv20.npy",
    "up_limit.npy",
    "down_limit.npy",
];
const FIRE_ENTRY_NAMES: [&str; 3] = ["market.json", "quotes.npz", "base_targets.parquet"];

fn hash_ref(value: &Value, bytes: &[u8], label: &str) -> Result<()> {
    let expected = as_text(&value["sha256"])?;
    if !hex_hash(expected)
        || digest(bytes) != expected
        || value
            .get("bytes")
            .is_some_and(|size| size.as_u64() != Some(bytes.len() as u64))
    {
        return Err(invalid(format!("FIRE frozen reference changed: {label}")));
    }
    Ok(())
}

fn fire_manifest(raw: &[u8], expected: &str) -> Result<Value> {
    let manifest = json(raw)?;
    if manifest["schema"] != "quant_snapshot.v1"
        || manifest["domain"] != "fire"
        || hash(&manifest)? != expected
    {
        return Err(invalid("FIRE execution snapshot identity differs"));
    }
    fields(&manifest["entries"], &FIRE_ENTRY_NAMES)?;
    for name in FIRE_ENTRY_NAMES {
        let reference = &manifest["entries"][name];
        fields(reference, &["file", "sha256"])?;
        if reference["file"] != name || !hex_hash(as_text(&reference["sha256"])?) {
            return Err(invalid(format!(
                "FIRE execution snapshot member differs: {name}"
            )));
        }
    }
    Ok(manifest)
}

fn normalize_date_field(row: &mut Value, field: &str, optional: bool) -> Result<()> {
    let map = row
        .as_object_mut()
        .ok_or_else(|| invalid("Expected FIRE event or issue object"))?;
    if optional && map.get(field).is_none_or(Value::is_null) {
        return Ok(());
    }
    let date = day(map
        .get(field)
        .ok_or_else(|| invalid(format!("Missing FIRE event date: {field}")))?)?;
    map.insert(field.to_owned(), Value::String(date.to_string()));
    Ok(())
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FireMarketJson {
    calendar: Vec<String>,
    codes: Vec<String>,
    stocks: Vec<String>,
    funds: Vec<String>,
    actions: Vec<Value>,
    action_issues: Vec<Value>,
    suspensions: Vec<(String, String)>,
    delisted: BTreeMap<String, String>,
    pauses: BTreeMap<String, String>,
}

fn validated_symbols(codes: &[String], stocks: &[String], funds: &[String]) -> Result<()> {
    let universe: BTreeSet<_> = codes.iter().collect();
    let known: BTreeSet<_> = stocks.iter().chain(funds).collect();
    if universe.len() != codes.len()
        || known.len() != stocks.len() + funds.len()
        || known != universe
        || universe.is_empty()
        || universe.contains(&String::new())
    {
        return Err(invalid(
            "FIRE raw market securities or stock/fund classification differs",
        ));
    }
    Ok(())
}

fn read_npy(
    mut reader: impl Read,
    expected: (usize, usize),
    mut receive: impl FnMut(usize, usize, Option<f64>),
) -> Result<()> {
    let read_error = |error: std::io::Error| invalid(format!("FIRE NumPy matrix: {error}"));
    let mut prefix = [0_u8; 10];
    reader.read_exact(&mut prefix).map_err(read_error)?;
    if &prefix[..8] != b"\x93NUMPY\x01\x00" {
        return Err(invalid("Unsupported FIRE NumPy matrix version"));
    }
    let length = usize::from(u16::from_le_bytes([prefix[8], prefix[9]]));
    if !(1..=4096).contains(&length) {
        return Err(invalid("FIRE NumPy header length differs"));
    }
    let mut header = vec![0; length];
    reader.read_exact(&mut header).map_err(read_error)?;
    let header =
        std::str::from_utf8(&header).map_err(|_| invalid("Invalid FIRE NumPy header text"))?;
    let wanted = format!(
        "{{'descr': '<f8', 'fortran_order': False, 'shape': ({}, {}), }}",
        expected.0, expected.1
    );
    if header.trim_end() != wanted || !header.ends_with('\n') {
        return Err(invalid(
            "FIRE NumPy matrix must be little-endian float64, row-major and on frozen axes",
        ));
    }
    let mut bytes = vec![
        0;
        expected
            .1
            .checked_mul(8)
            .ok_or_else(|| invalid("FIRE NumPy matrix too wide"))?
    ];
    for row in 0..expected.0 {
        reader.read_exact(&mut bytes).map_err(read_error)?;
        for (column, raw) in bytes.chunks_exact(8).enumerate() {
            let number = f64::from_le_bytes(raw.try_into().unwrap());
            if number.is_infinite() {
                return Err(invalid("FIRE raw quote matrix contains infinity"));
            }
            receive(row, column, (!number.is_nan()).then_some(number));
        }
    }
    if reader.read(&mut bytes[..1]).map_err(read_error)? != 0 {
        return Err(invalid("Trailing bytes after declared FIRE NumPy matrix"));
    }
    Ok(())
}

fn fire_quotes(raw: &[u8], days: usize, codes: usize) -> Result<Vec<Vec<Quote>>> {
    let bad = |error: zip::result::ZipError| invalid(format!("FIRE quote archive: {error}"));
    let mut archive = zip::ZipArchive::new(Cursor::new(raw)).map_err(bad)?;
    if archive.len() != FIRE_MATRIX_NAMES.len()
        || FIRE_MATRIX_NAMES
            .into_iter()
            .any(|name| !archive.file_names().any(|file| file == name))
    {
        return Err(invalid("FIRE quote archive member set differs"));
    }
    let matrix_bytes = days
        .checked_mul(codes)
        .and_then(|size| size.checked_mul(8))
        .ok_or_else(|| invalid("FIRE quote matrix size overflow"))?;
    if matrix_bytes > 100_000_000 {
        return Err(invalid("FIRE quote matrix exceeds frozen market bound"));
    }
    let mut quotes = vec![vec![empty_quote(); codes]; days];
    for (field, name) in FIRE_MATRIX_NAMES.into_iter().enumerate() {
        let member = archive.by_name(name).map_err(bad)?;
        let size = member.size();
        if size <= matrix_bytes as u64
            || size > matrix_bytes as u64 + 4106
            || member.compression() != zip::CompressionMethod::Deflated
        {
            return Err(invalid(format!(
                "FIRE quote archive member size or compression differs: {name}"
            )));
        }
        read_npy(member, (days, codes), |day, code, value| {
            let quote = &mut quotes[day][code];
            match field {
                0 => quote.open = value,
                1 => quote.close = value,
                2 => quote.pre_close = value,
                3 => quote.volume = value,
                4 => quote.adv20 = value,
                5 => quote.up_limit = value,
                _ => quote.down_limit = value,
            }
        })?;
    }
    Ok(quotes)
}

fn fire_market(market_raw: &[u8], quotes_raw: &[u8]) -> Result<Market> {
    let data: FireMarketJson =
        serde_json::from_slice(market_raw).map_err(|error| invalid(error.to_string()))?;
    let sessions = calendar(
        data.calendar
            .iter()
            .map(|date| parse_date(date))
            .collect::<Result<_>>()?,
    )?;
    validated_symbols(&data.codes, &data.stocks, &data.funds)?;
    let known: BTreeSet<_> = data.codes.iter().map(String::as_str).collect();
    let mut actions = Vec::new();
    let mut action_ids = BTreeSet::new();
    for mut row in data.actions {
        for field in [
            "record_date",
            "ex_date",
            "pay_date",
            "pay_session",
            "share_available_date",
        ] {
            normalize_date_field(&mut row, field, false)?;
        }
        let action: Action =
            serde_json::from_value(row).map_err(|error| invalid(error.to_string()))?;
        if !known.contains(action.ts_code.as_str()) || !action_ids.insert(action.event_id.clone()) {
            return Err(invalid(format!(
                "FIRE event symbol or identity differs: {}",
                action.event_id
            )));
        }
        actions.push(action);
    }
    let mut issues = Vec::new();
    for mut row in data.action_issues {
        for field in ["record_date", "ex_date", "pay_date"] {
            normalize_date_field(&mut row, field, true)?;
        }
        let issue: Issue =
            serde_json::from_value(row).map_err(|error| invalid(error.to_string()))?;
        if !known.contains(issue.ts_code.as_str()) {
            return Err(invalid(format!(
                "FIRE affected issue symbol is absent: {}",
                issue.ts_code
            )));
        }
        issues.push(issue);
    }
    let mut suspensions = Vec::new();
    for (day, symbol) in data.suspensions {
        let day = parse_date(&day)?.to_string();
        if !known.contains(symbol.as_str()) {
            return Err(invalid("FIRE suspension instrument is absent"));
        }
        // Historical per-day membership only sees suspensions on the source axis.
        if sessions.binary_search(&day).is_ok() {
            suspensions.push((day, symbol));
        }
    }
    let dates = |values: BTreeMap<String, String>| -> Result<BTreeMap<String, String>> {
        values
            .into_iter()
            .filter(|(symbol, _)| known.contains(symbol.as_str()))
            .map(|(symbol, date)| Ok((symbol, parse_date(&date)?.to_string())))
            .collect()
    };
    let delisted = dates(data.delisted)?;
    let pauses = dates(data.pauses)?;
    let quotes = fire_quotes(quotes_raw, sessions.len(), data.codes.len())?;
    Ok(Market {
        sessions,
        codes: data.codes,
        stocks: data.stocks,
        quotes,
        actions,
        issues,
        suspensions,
        delisted,
        pauses,
    })
}

pub struct FireFrozen<'a> {
    pub campaign_plan: &'a [u8],
    pub target_catalog: &'a [u8],
    pub market_manifest: &'a [u8],
    pub market: &'a [u8],
    pub quotes: &'a [u8],
    pub role_targets: &'a [u8],
}

fn fire_target_rows(bytes: &[u8], lower: &str, end: &str) -> Result<Vec<Target>> {
    let mut targets = Vec::new();
    read_rows(bytes, |row| {
        let day = parquet_date(&row, "formation_date")?.to_string();
        if day.as_str() >= lower && day.as_str() < end {
            targets.push(Target {
                formation_date: day,
                ts_code: text(&row, "ts_code")?.to_owned(),
                target_weight: number(&row, "target_weight")?,
                priority: None,
            });
        }
        Ok(())
    })?;
    targets.sort_by(|left, right| left.formation_date.cmp(&right.formation_date));
    Ok(targets)
}

/// Admit one role/scenario from the pinned FIRE v5 historical provider. Source
/// data and formations are supplied by their authenticated frozen references.
/// Special exchange amendments and reconstructed runners have separate input
/// contracts and must pass their own admission before reaching this boundary.
pub fn load_fire_historical_account(
    approved: &Value,
    frozen: FireFrozen<'_>,
    job_name: &str,
) -> Result<Input> {
    let execution = &approved["execution"];
    if approved["lane"] != "bank_fire_cashflow"
        || approved["runner"] != "historical"
        || execution["schema"] != "historical_legacy_campaign_replay_v1"
        || execution.get("cost_policy").is_some()
        || execution.get("share_exchange_amendment").is_some()
    {
        return Err(invalid(
            "Unsupported FIRE historical runner, execution costs or share exchange",
        ));
    }
    hash_ref(
        &execution["plan_ref"],
        frozen.campaign_plan,
        "campaign plan",
    )?;
    let campaign = json(frozen.campaign_plan)?;
    let binding = &campaign["delivery_contract"];
    let provider = &binding["base_provider"];
    let config = &provider["config"];
    if campaign["lane"] != approved["lane"]
        || campaign["initial_cash"].as_f64() != Some(1_000_000.0)
        || provider["entrypoint"]["sha256"] != FIRE_V5
        || provider["function"] != "prepare"
        || config["strategy_id"] != FIRE_STRATEGY
        || config["source_identity"] != FIRE_SOURCE
        || config.get("share_exchange_ref").is_some()
    {
        return Err(invalid(
            "FIRE historical plan uses another provider, market snapshot or account contract",
        ));
    }
    let snapshot = fire_manifest(frozen.market_manifest, FIRE_SOURCE)?;
    hash_ref(
        &snapshot["entries"]["market.json"],
        frozen.market,
        "market.json",
    )?;
    hash_ref(
        &snapshot["entries"]["quotes.npz"],
        frozen.quotes,
        "quotes.npz",
    )?;
    hash_ref(
        &config["target_catalog_ref"],
        frozen.target_catalog,
        "target catalog",
    )?;
    let catalog = json(frozen.target_catalog)?;
    if catalog["coherent_streams"] != true {
        return Err(invalid("FIRE frozen target catalog is not coherent"));
    }

    let identifier = as_text(&execution["comparison_id"])?;
    let (plan_id, item) = identifier
        .strip_prefix("campaign:")
        .and_then(|value| value.split_once(':'))
        .ok_or_else(|| invalid("Invalid FIRE historical comparison identity"))?;
    if plan_id != hash(&campaign)?
        || !array(&campaign["experiments"])?
            .iter()
            .any(|candidate| candidate["item_id"] == item)
    {
        return Err(invalid(
            "FIRE historical comparison differs from the frozen plan",
        ));
    }
    let base = job_name.starts_with("base:");
    let job = job_name.strip_prefix("base:").unwrap_or(job_name);
    let mut matches = array(&campaign["account_jobs"])?
        .iter()
        .filter(|row| row[0] == job);
    let definition = matches
        .next()
        .ok_or_else(|| invalid("FIRE requested account job is not registered"))?;
    if matches.next().is_some() || array(definition)?.len() != 5 {
        return Err(invalid("Ambiguous FIRE account job"));
    }
    let role = as_text(&definition[1])?;
    let cost = definition[2]
        .as_f64()
        .filter(|value| matches!(value, 1.0 | 2.0))
        .ok_or_else(|| invalid("Unsupported FIRE cost multiplier"))?;
    let delay = definition[3]
        .as_u64()
        .filter(|value| matches!(value, 1 | 2))
        .ok_or_else(|| invalid("Unsupported FIRE execution lag"))? as usize;
    let withdrawal = definition[4]
        .as_bool()
        .ok_or_else(|| invalid("FIRE account withdrawal rule is absent"))?;
    let suffix = job
        .strip_prefix(role)
        .unwrap_or("")
        .trim_start_matches([':', '_']);
    let scenario = if suffix.is_empty() && job == role {
        "normal"
    } else if !suffix.is_empty() {
        suffix
    } else {
        return Err(invalid("Unrecognized FIRE account scenario label"));
    };
    let logical_role = if base {
        if role != "candidate" {
            return Err(invalid("Invalid FIRE deployed Base alias"));
        }
        format!("base:{role}")
    } else {
        role.to_owned()
    };
    let cohort = as_text(&execution["cohort"])?;
    if array(&approved["accounts"])?
        .iter()
        .filter(|cell| {
            cell["cohort"] == cohort && cell["scenario"] == scenario && cell["role"] == logical_role
        })
        .count()
        != 1
    {
        return Err(invalid(
            "FIRE requested role, scenario and cohort differ from the registered matrix",
        ));
    }

    let scope = array(&binding["sessions"])?;
    let start = day(scope
        .first()
        .ok_or_else(|| invalid("FIRE supplied window is empty"))?)?
    .to_string();
    let end = day(scope
        .last()
        .ok_or_else(|| invalid("FIRE supplied window is empty"))?)?
    .to_string();
    // The first two pre-cohort sessions belong to the source calendar and do not fund a separate account.
    let raw = json(frozen.market)?;
    let raw_days = array(&raw["calendar"])?;
    let market_days = calendar(raw_days.iter().map(day).collect::<Result<_>>()?)?;
    let first = market_days
        .binary_search(&start)
        .map_err(|_| invalid("FIRE opening session not in execution market"))?;
    let last = market_days
        .binary_search(&end)
        .map_err(|_| invalid("FIRE closing session not in execution market"))?;
    let lower = market_days
        .get(
            first
                .checked_sub(2)
                .ok_or_else(|| invalid("FIRE two-session formation history absent"))?,
        )
        .ok_or_else(|| invalid("FIRE prior session absent"))?;
    if first >= last
        || market_days[first..=last]
            .iter()
            .map(String::as_str)
            .ne(scope.iter().map(|value| value.as_str().unwrap_or("")))
    {
        return Err(invalid(
            "FIRE funded calendar differs from the source sessions",
        ));
    }

    let (policy, expected_dates) = if base {
        hash_ref(
            &snapshot["entries"]["base_targets.parquet"],
            frozen.role_targets,
            "deployed target stream",
        )?;
        (Policy::DailyCarry, None)
    } else {
        let direction = campaign["target_directions"][role]
            .as_i64()
            .ok_or_else(|| invalid("FIRE planned direction is absent"))?
            .to_string();
        let item = &catalog["items"][item];
        let selected = &item["directions"][&direction];
        let daily = item["actual_mode"] == "deployed_daily_carry";
        if selected["coherent_stream"] != true
            || selected["status"] != "coherent_source_targets_prepared_pending_native_admission"
            || daily && selected["actual_mode"] != "deployed_daily_carry"
            || !daily && !matches!(item["actual_mode"].as_str(), None | Some("formation60"))
        {
            return Err(invalid(
                "FIRE candidate lacks a supported coherent formation schedule",
            ));
        }
        hash_ref(
            &selected["targets_ref"],
            frozen.role_targets,
            "role target stream",
        )?;
        if !daily {
            for gap in array(&selected["source_gaps"])? {
                let date = day(&gap["date"])?.to_string();
                if date >= *lower && date < end {
                    return Err(invalid(format!("FIRE unfilled source date: {date}")));
                }
            }
        }
        (
            if daily {
                Policy::DailyCarry
            } else {
                Policy::Formation
            },
            Some(if daily {
                &selected["expected_dates"]
            } else {
                &catalog["global_formations"]
            }),
        )
    };
    let targets = fire_target_rows(frozen.role_targets, lower, &end)?;
    if let Some(expected) = expected_dates {
        let observed: BTreeSet<_> = targets
            .iter()
            .map(|row| row.formation_date.clone())
            .collect();
        let expected: BTreeSet<_> = array(expected)?
            .iter()
            .map(|value| day(value).map(|date| date.to_string()))
            .collect::<Result<BTreeSet<_>>>()?
            .into_iter()
            .filter(|date| date >= lower && date < &end)
            .collect();
        if observed != expected {
            return Err(invalid(
                "FIRE formation schedule differs from its frozen scope",
            ));
        }
    }
    fire_market(frozen.market, frozen.quotes)?.account(
        targets,
        AccountTerms {
            start,
            end,
            capital: 1_000_000.0,
            cost,
            delay,
            policy,
            withdrawal,
            mixed: false,
            exchange: None,
            live_cost: false,
        },
    )
}
