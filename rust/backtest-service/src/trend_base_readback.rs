//! Independent, strict readback of the eight persisted TREND62 account tables.
//!
//! The caller supplies actual Parquet bytes.  SHA verification of those bytes
//! and authentication of any original signed references remain the caller's
//! responsibility; a digest supplied by the account writer is not a signature.
use crate::{error::{Error, Result}, wire};
use bytes::Bytes;
use chrono::{Duration, NaiveDate};
use parquet::{
    basic::{LogicalType, TimeUnit, Type as Physical},
    file::reader::{FileReader, SerializedFileReader},
    record::Field,
};
use serde_json::{Map, Number, Value};
use std::collections::BTreeMap;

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

const TABLES: &[(&str, &str, &[(&str, Kind)])] = &[
    ("daily_account", "daily_account", DAILY), ("daily_equity", "daily_equity", EQUITY),
    ("decisions", "decisions", DECISIONS), ("execution_contract", "execution_contract", CONTRACT),
    ("fills", "fills", FILLS), ("positions", "positions", POSITIONS),
    ("targets", "native_targets", TARGETS), ("corporate_actions", "corporate_actions", ACTIONS),
];

fn bad() -> Error { Error::bad("invalid_trend_persisted_account") }

fn timestamp(nanos: i64) -> Result<String> {
    const DAY: i64 = 86_400_000_000_000;
    if nanos % DAY != 0 { return Err(bad()); }
    let date = NaiveDate::from_ymd_opt(1970, 1, 1).ok_or_else(bad)?
        .checked_add_signed(Duration::days(nanos / DAY)).ok_or_else(bad)?;
    Ok(date.format("%Y-%m-%d").to_string())
}

fn scalar(field: &Field, kind: Kind, int_market: bool) -> Result<Value> {
    match (field, kind) {
        (Field::Str(s), Kind::Text) if !s.is_empty() => Ok(Value::String(s.clone())),
        (Field::Long(i), Kind::Int) => Ok(Value::Number(Number::from(*i))),
        (Field::Long(0), Kind::Float) if int_market => Ok(Value::Number(Number::from_f64(0.0).ok_or_else(bad)?)),
        (Field::Double(v), Kind::Float) if v.is_finite() => Ok(Value::Number(Number::from_f64(*v).ok_or_else(bad)?)),
        (Field::Bool(v), Kind::Boolean) => Ok(Value::Bool(*v)),
        (Field::Long(v), Kind::Timestamp) => Ok(Value::String(timestamp(*v)?)),
        _ => Err(bad()),
    }
}

fn decode_table(raw: Vec<u8>, expected: &[(&str, Kind)], daily: bool) -> Result<Vec<Value>> {
    let reader = SerializedFileReader::new(Bytes::from(raw)).map_err(|_| bad())?;
    let meta = reader.metadata().file_metadata();
    let n = usize::try_from(meta.num_rows()).map_err(|_| bad())?;
    if n > 2_000_000 { return Err(bad()); }
    let columns = meta.schema_descr().columns();
    if columns.len() != expected.len() { return Err(bad()); }
    let mut int_market = false;
    for (column, (name, kind)) in columns.iter().zip(expected) {
        if column.name() != *name || column.max_def_level() != 1 || column.max_rep_level() != 0 {
            return Err(bad());
        }
        let physical = column.physical_type();
        let logical = column.logical_type();
        let valid = if n == 0 {
            physical == Physical::INT32 && matches!(logical, Some(LogicalType::Unknown))
        } else {
            match kind {
                Kind::Text => physical == Physical::BYTE_ARRAY && matches!(logical, Some(LogicalType::String)),
                Kind::Int => physical == Physical::INT64 && logical.is_none(),
                Kind::Float if daily && *name == "market_value" && physical == Physical::INT64 && logical.is_none() => {
                    int_market = true; true
                },
                Kind::Float => physical == Physical::DOUBLE && logical.is_none(),
                Kind::Boolean => physical == Physical::BOOLEAN && logical.is_none(),
                Kind::Timestamp => physical == Physical::INT64 && matches!(logical,
                    Some(LogicalType::Timestamp { is_adjusted_to_u_t_c: false, unit: TimeUnit::NANOS(_) })),
            }
        };
        if !valid { return Err(bad()); }
    }
    // Arrow's pandas metadata controls whether a stored column is restored as
    // an index and how its dtype is interpreted. Both original and native
    // historical tables use index=False and the concrete types below.
    let mut pandas = meta.key_value_metadata().ok_or_else(bad)?.iter().filter(|v| v.key == "pandas");
    let raw = pandas.next().and_then(|v| v.value.as_deref()).ok_or_else(bad)?;
    if pandas.next().is_some() { return Err(bad()); }
    let metadata = wire::parse(raw.as_bytes())?;
    if metadata["index_columns"].as_array().is_none_or(|v| !v.is_empty())
        || metadata["column_indexes"].as_array().is_none_or(|v| !v.is_empty()) { return Err(bad()); }
    let metadata_columns = metadata["columns"].as_array().filter(|v| v.len() == expected.len()).ok_or_else(bad)?;
    for (item,(name,kind)) in metadata_columns.iter().zip(expected) {
        let (pandas_type,numpy_type) = if n == 0 { ("empty","object") } else {
            match kind {
                Kind::Text => ("unicode","object"),
                Kind::Int => ("int64","int64"),
                Kind::Float if daily && *name == "market_value" && int_market => ("int64","int64"),
                Kind::Float => ("float64","float64"),
                Kind::Boolean => ("bool","bool"),
                Kind::Timestamp => ("datetime","datetime64[ns]"),
            }
        };
        if item["name"] != *name || item["field_name"] != *name || item["pandas_type"] != pandas_type
            || item["numpy_type"] != numpy_type || !item["metadata"].is_null() { return Err(bad()); }
    }
    let mut values = Vec::with_capacity(n);
    if n > 0 {
        for row in reader.get_row_iter(None).map_err(|_| bad())? {
            let row = row.map_err(|_| bad())?;
            let mut object = Map::new();
            let fields: Vec<_> = row.get_column_iter().collect();
            if fields.len() != expected.len() { return Err(bad()); }
            for ((actual, value), (name, kind)) in fields.into_iter().zip(expected) {
                if actual != *name { return Err(bad()); }
                object.insert((*name).to_owned(), scalar(value, *kind,
                    daily && *name == "market_value" && int_market)?);
            }
            values.push(Value::Object(object));
        }
    }
    if values.len() != n { return Err(bad()); }
    if daily {
        let cash_only = values.iter().all(|r| r["position_count"].as_i64() == Some(0));
        if !values.is_empty() && cash_only != int_market { return Err(bad()); }
    }
    Ok(values)
}

/// Read all eight tables independently from the writer and reject missing,
/// extra, reordered or wrongly typed fields, including empty-table null types.
/// The returned diagnostic JSON uses `native_targets` for `targets.parquet`.
pub(crate) fn daily_returns(raw: Vec<u8>) -> Result<(Vec<String>, Vec<f64>)> {
    let rows = decode_table(raw, EQUITY, false)?;
    let mut dates = Vec::with_capacity(rows.len());
    let mut returns = Vec::with_capacity(rows.len());
    for row in rows {
        dates.push(row["trade_date"].as_str().ok_or_else(bad)?.to_owned());
        returns.push(row["daily_return"].as_f64().ok_or_else(bad)?);
    }
    Ok((dates, returns))
}

pub fn decode_book(load: impl FnMut(&str) -> Result<Vec<u8>>) -> Result<Value> {
    decode_book_with_contract(load, false)
}

pub(crate) fn decode_book_with_contract(mut load: impl FnMut(&str) -> Result<Vec<u8>>, observed: bool) -> Result<Value> {
    let mut book = Map::new();
    for &(file, member, schema) in TABLES {
        let schema = if observed && file == "execution_contract" { OBSERVED_CONTRACT } else { schema };
        let rows = decode_table(load(&format!("{file}.parquet"))?, schema, file == "daily_account")?;
        book.insert(member.to_owned(), Value::Array(rows));
    }
    let len = |name: &str| book.get(name).and_then(Value::as_array).map(Vec::len).ok_or_else(bad);
    let days = len("daily_account")?;
    if days < 2 || len("daily_equity")? != days || len("decisions")? + 1 != days
        || len("execution_contract")? != 1 { return Err(bad()); }
    Ok(Value::Object(book))
}

fn equal(a: &Value, b: &Value) -> bool {
    match (a, b) {
        (Value::Number(x), Value::Number(y)) => match (x.as_i64(), y.as_i64()) {
            (Some(x), Some(y)) => x == y,
            _ => x.as_f64().zip(y.as_f64()).is_some_and(|(x, y)| x.to_bits() == y.to_bits()),
        },
        (Value::Array(x), Value::Array(y)) => x.len() == y.len() && x.iter().zip(y).all(|(x,y)| equal(x,y)),
        (Value::Object(x), Value::Object(y)) => x.len() == y.len()
            && x.iter().all(|(k,v)| y.get(k).is_some_and(|w| equal(v,w))),
        _ => a == b,
    }
}

/// Compare every decoded cell, preserving floating-point bits.  This is only a
/// historical-reference comparison after the caller verifies the original
/// manifest signature and the SHA/size of every supplied original member.
pub fn compare_original(book: &Value, original: &Value) -> Result<BTreeMap<String, usize>> {
    let (counts, differences) = compare_original_differences(book, original)?;
    if !differences.is_empty() { return Err(Error::bad("trend_original_account_table_differs")); }
    Ok(counts)
}

/// As above, but return the full cell-by-cell difference inventory for an
/// engineering report. No mismatches are truncated.
pub fn compare_original_differences(book: &Value, original: &Value)
    -> Result<(BTreeMap<String, usize>, Vec<Value>)> {
    let mut counts = BTreeMap::new();
    let mut differences = Vec::new();
    for &(file, member, fields) in TABLES {
        let a = book.get(member).and_then(Value::as_array).ok_or_else(bad)?;
        let b = original.get(member).and_then(Value::as_array).ok_or_else(bad)?;
        for index in 0..a.len().max(b.len()) {
            match (a.get(index),b.get(index)) {
                (Some(actual),Some(expected)) => {
                    for &(field,_) in fields {
                        let av = actual.get(field).ok_or_else(bad)?;
                        let ev = expected.get(field).ok_or_else(bad)?;
                        if !equal(av,ev) {
                            differences.push(serde_json::json!({"table":file,"row":index,"field":field,
                                                                 "expected":ev,"actual":av}));
                        }
                    }
                },
                (actual,expected) => differences.push(serde_json::json!({"table":file,"row":index,
                    "field":null,"expected":expected,"actual":actual})),
            }
        }
        counts.insert(file.to_owned(), a.len() * fields.len());
    }
    Ok((counts,differences))
}
