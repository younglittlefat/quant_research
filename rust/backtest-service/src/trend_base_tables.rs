//! Typed Parquet projection for the frozen native TREND62 cash/share book.
//!
//! This module only encodes an already formed in-memory engineering book.
//! It does not authenticate inputs, audit the account, write files, register
//! objects, produce an evaluation, sign evidence or admit a runner.
use crate::{error::{Error, Result}, parquet_output::{self, Column, Values}};
use chrono::NaiveDate;
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy)]
enum Kind { Text, Int, Float, Boolean, Timestamp }

const DAILY: &[(&str, Kind)] = &[
    ("trade_date", Kind::Text), ("cash_before", Kind::Float),
    ("signed_fill_notional", Kind::Float), ("cost", Kind::Float),
    ("settlement_cashflow", Kind::Float), ("cash_after", Kind::Float),
    ("receivables", Kind::Float), ("market_value", Kind::Float),
    ("reported_nav", Kind::Float), ("nav", Kind::Float), ("position_count", Kind::Int),
];
const EQUITY: &[(&str, Kind)] = &[
    ("trade_date", Kind::Timestamp), ("equity", Kind::Float), ("daily_return", Kind::Float),
];
const DECISIONS: &[(&str, Kind)] = &[
    ("formation_date", Kind::Text), ("portfolio_json", Kind::Text),
    ("result_json", Kind::Text), ("execution_in_window", Kind::Boolean),
];
const CONTRACT: &[(&str, Kind)] = &[
    ("delay", Kind::Int), ("cost", Kind::Float), ("initial_cash", Kind::Float),
    ("engine_version", Kind::Text),
];
const OBSERVED_CONTRACT: &[(&str, Kind)] = &[
    ("delay", Kind::Int), ("cost", Kind::Float), ("initial_cash", Kind::Float),
    ("engine_version", Kind::Text), ("opening_guard", Kind::Text), ("slippage_bps", Kind::Int),
];
const FILLS: &[(&str, Kind)] = &[
    ("trade_date", Kind::Text), ("formation_date", Kind::Text), ("order_id", Kind::Text),
    ("ts_code", Kind::Text), ("side", Kind::Text), ("requested_quantity", Kind::Int),
    ("fill_quantity", Kind::Int), ("cancelled_quantity", Kind::Int), ("open", Kind::Float),
    ("execution_price", Kind::Float), ("fill_notional", Kind::Float), ("cost", Kind::Float),
    ("slippage_cost", Kind::Float), ("reason", Kind::Text), ("status", Kind::Text),
];
const POSITIONS: &[(&str, Kind)] = &[
    ("trade_date", Kind::Text), ("ts_code", Kind::Text), ("position_before", Kind::Int),
    ("position_adjustment", Kind::Int), ("fill_quantity", Kind::Int), ("position_after", Kind::Int),
    ("close", Kind::Float), ("market_value", Kind::Float),
];
const TARGETS: &[(&str, Kind)] = &[
    ("formation_date", Kind::Text), ("ts_code", Kind::Text), ("target_weight", Kind::Float),
];
const ACTIONS: &[(&str, Kind)] = &[
    ("trade_date", Kind::Text), ("ts_code", Kind::Text), ("kind", Kind::Text),
    ("quantity_before", Kind::Int), ("quantity_after", Kind::Int), ("position_adjustment", Kind::Int),
    ("share_ratio", Kind::Float), ("rounding", Kind::Text), ("cash_paid", Kind::Float),
    ("receivable_delta", Kind::Float),
];

fn bad() -> Error { Error::bad("invalid_trend_native_table_projection") }

enum Owned<'a> {
    Text(Vec<Option<&'a str>>),
    Int(Vec<Option<i64>>),
    Float(Vec<Option<f64>>),
    Boolean(Vec<Option<bool>>),
    Timestamp(Vec<Option<i64>>),
    Null(usize),
}

impl Owned<'_> {
    fn view(&self) -> Values<'_> {
        match self {
            Self::Text(v) => Values::Utf8(v),
            Self::Int(v) => Values::Int64(v),
            Self::Float(v) => Values::Double(v),
            Self::Boolean(v) => Values::Bool(v),
            Self::Timestamp(v) => Values::TimestampNs(v),
            Self::Null(n) => Values::Null(*n),
        }
    }
}

fn timestamp(value: &str) -> Result<i64> {
    let day = NaiveDate::parse_from_str(value, "%Y-%m-%d").map_err(|_| bad())?;
    if day.format("%Y-%m-%d").to_string() != value { return Err(bad()); }
    day.and_hms_opt(0, 0, 0).ok_or_else(bad)?.and_utc().timestamp_nanos_opt().ok_or_else(bad)
}

fn table(rows: &[Value], fields: &[(&'static str, Kind)], cash_only: bool) -> Result<Vec<u8>> {
    let names: BTreeSet<_> = fields.iter().map(|(name, _)| *name).collect();
    for row in rows {
        let object = row.as_object().ok_or_else(bad)?;
        if object.len() != names.len() || object.keys().any(|key| !names.contains(key.as_str())) {
            return Err(bad());
        }
    }
    let mut owned = Vec::with_capacity(fields.len());
    for &(name, kind) in fields {
        if rows.is_empty() {
            // Pandas constructs untyped empty trend ledgers with object
            // columns; Arrow persists each of those columns as null.
            owned.push(Owned::Null(0));
            continue;
        }
        let values = match kind {
            Kind::Text => Owned::Text(rows.iter().map(|row|
                row[name].as_str().filter(|s| !s.is_empty()).map(Some).ok_or_else(bad))
                .collect::<Result<_>>()?),
            Kind::Int => Owned::Int(rows.iter().map(|row|
                row[name].as_i64().map(Some).ok_or_else(bad)).collect::<Result<_>>()?),
            Kind::Float if name == "market_value" && cash_only => {
                let mut zeroes = Vec::with_capacity(rows.len());
                for row in rows {
                    if row[name].as_f64() != Some(0.0) { return Err(bad()); }
                    zeroes.push(Some(0));
                }
                Owned::Int(zeroes)
            }
            Kind::Float => Owned::Float(rows.iter().map(|row|
                row[name].as_f64().filter(|v| v.is_finite()).map(Some).ok_or_else(bad))
                .collect::<Result<_>>()?),
            Kind::Boolean => Owned::Boolean(rows.iter().map(|row|
                row[name].as_bool().map(Some).ok_or_else(bad)).collect::<Result<_>>()?),
            Kind::Timestamp => Owned::Timestamp(rows.iter().map(|row|
                row[name].as_str().ok_or_else(bad).and_then(timestamp).map(Some))
                .collect::<Result<_>>()?),
        };
        owned.push(values);
    }
    let columns: Vec<_> = fields.iter().zip(&owned).map(|((name, _), values)|
        Column { name, values:values.view() }).collect();
    parquet_output::encode(&columns).map_err(|_| Error::bad("trend_native_parquet_encoding_failed"))
}

/// Encode exactly the eight original-account tables. The diagnostic JSON
/// key `native_targets` becomes the formal Parquet member `targets.parquet`.
/// Values and empty-table Arrow types are derived from this account only.
pub fn encode_native_book(book: &Value) -> Result<BTreeMap<String, Vec<u8>>> {
    let rows = |name| book.get(name).and_then(Value::as_array).map(Vec::as_slice).ok_or_else(bad);
    let daily = rows("daily_account")?;
    let equity = rows("daily_equity")?;
    let decisions = rows("decisions")?;
    let contract = rows("execution_contract")?;
    if daily.len() < 2 || equity.len() != daily.len() || decisions.len()+1 != daily.len() || contract.len() != 1 {
        return Err(bad());
    }
    let contract_fields = if contract[0].get("opening_guard").is_some() { OBSERVED_CONTRACT } else { CONTRACT };
    let cash_only = daily.iter().all(|row| row.get("position_count").and_then(Value::as_i64) == Some(0));
    let mut result = BTreeMap::new();
    for (filename, values, fields, empty_cash) in [
        ("daily_account.parquet", daily, DAILY, cash_only),
        ("daily_equity.parquet", equity, EQUITY, false),
        ("decisions.parquet", decisions, DECISIONS, false),
        ("execution_contract.parquet", contract, contract_fields, false),
        ("fills.parquet", rows("fills")?, FILLS, false),
        ("positions.parquet", rows("positions")?, POSITIONS, false),
        ("targets.parquet", rows("native_targets")?, TARGETS, false),
        ("corporate_actions.parquet", rows("corporate_actions")?, ACTIONS, false),
    ] {
        result.insert(filename.to_owned(), table(values, fields, empty_cash)?);
    }
    Ok(result)
}
