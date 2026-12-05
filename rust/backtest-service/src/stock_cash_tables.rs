//! Python-compatible flat Parquet members for board-aware FIRE and dividend books.
use crate::parquet_output::{self, Column, Values};
use chrono::{NaiveDate, NaiveDateTime};
use parquet::errors::{ParquetError, Result};
use serde_json::{Map, Value};
use std::collections::{BTreeMap, BTreeSet};

pub(crate) type Members = BTreeMap<&'static str, Vec<u8>>;

#[derive(Clone, Copy)]
pub(crate) enum Kind {
    Text,
    TextDtype,
    Integer,
    Float,
    Boolean,
    Date,
    Null,
}

pub(crate) type Field<'a> = (&'a str, Kind);

enum Data<'a> {
    Text(Vec<Option<&'a str>>),
    TextDtype(Vec<Option<&'a str>>),
    Integer(Vec<Option<i64>>),
    Float(Vec<Option<f64>>),
    Boolean(Vec<Option<bool>>),
    Date(Vec<Option<i64>>),
    Null(usize),
}

impl<'a> Data<'a> {
    fn as_values(&'a self) -> Values<'a> {
        match self {
            Self::Text(values) => Values::Utf8(values),
            Self::TextDtype(values) => Values::PandasString(values),
            Self::Integer(values) => Values::Int64(values),
            Self::Float(values) => Values::Double(values),
            Self::Boolean(values) => Values::Bool(values),
            Self::Date(values) => Values::TimestampNs(values),
            Self::Null(rows) => Values::Null(*rows),
        }
    }
}

pub(crate) fn invalid(detail: impl Into<String>) -> ParquetError {
    ParquetError::General(detail.into())
}

fn timestamp(value: &Value) -> Option<i64> {
    let raw = value.as_str()?;
    let date = NaiveDate::parse_from_str(raw, "%Y-%m-%d")
        .ok()
        .filter(|value| value.format("%Y-%m-%d").to_string() == raw)
        .and_then(|value| value.and_hms_opt(0, 0, 0));
    date.or_else(|| NaiveDateTime::parse_from_str(raw, "%Y-%m-%d %H:%M:%S%.f").ok())
        .or_else(|| NaiveDateTime::parse_from_str(raw, "%Y-%m-%dT%H:%M:%S%.f").ok())
        .and_then(|value| value.and_utc().timestamp_nanos_opt())
}

fn integer(value: &Value) -> Option<i64> {
    value.as_i64().or_else(|| {
        let number = value.as_f64()?;
        (number.is_finite() && number.fract() == 0.0 && number.abs() <= (1_u64 << 53) as f64)
            .then_some(number as i64)
    })
}

pub(crate) fn encode_table(table: &str, rows: &[Value], fields: &[Field<'_>]) -> Result<Vec<u8>> {
    let names: BTreeSet<_> = fields.iter().map(|(key, _)| *key).collect();
    for (position, row) in rows.iter().enumerate() {
        let map = row
            .as_object()
            .ok_or_else(|| invalid(format!("{table}[{position}] is not a row")))?;
        if map.len() != names.len() || map.keys().any(|key| !names.contains(key.as_str())) {
            return Err(invalid(format!(
                "{table}[{position}] differs from its Parquet columns"
            )));
        }
    }
    let error = |name, row| {
        invalid(format!(
            "{table}[{row}].{name} does not match its Parquet dtype"
        ))
    };
    let mut data = Vec::with_capacity(fields.len());
    for &(name, kind) in fields {
        // Nullable columns only consume the JSON null marker. Invalid values
        // fail before any Parquet writer is opened.
        macro_rules! values {
            ($convert:expr) => {
                rows.iter()
                    .enumerate()
                    .map(|(position, row)| {
                        let value = &row[name];
                        if value.is_null() {
                            Ok(None)
                        } else {
                            ($convert)(value)
                                .map(Some)
                                .ok_or_else(|| error(name, position))
                        }
                    })
                    .collect::<Result<Vec<_>>>()?
            };
        }
        data.push(match kind {
            Kind::Text => Data::Text(values!(Value::as_str)),
            Kind::TextDtype => Data::TextDtype(values!(Value::as_str)),
            Kind::Integer => Data::Integer(values!(integer)),
            Kind::Float => Data::Float(values!(|value: &Value| value
                .as_f64()
                .filter(|value| value.is_finite()))),
            Kind::Boolean => Data::Boolean(values!(Value::as_bool)),
            Kind::Date => Data::Date(values!(timestamp)),
            Kind::Null => {
                if let Some(position) = rows.iter().position(|row| !row[name].is_null()) {
                    return Err(error(name, position));
                }
                Data::Null(rows.len())
            }
        });
    }
    let columns: Vec<_> = data
        .iter()
        .zip(fields)
        .map(|(values, (name, _))| Column {
            name,
            values: values.as_values(),
        })
        .collect();
    parquet_output::encode(&columns)
}

use Kind::{Boolean as Bool, Date, Float, Integer as Int, Null, Text};

fn nullable(rows: &[Value], field: &str, nonnull: Kind) -> Kind {
    if rows.iter().all(|row| row[field].is_null()) {
        Null
    } else {
        nonnull
    }
}

fn nullable_request(rows: &[Value]) -> Kind {
    let field = "requested_quantity";
    if rows.iter().all(|row| row[field].is_null()) {
        Null
    } else if rows.iter().any(|row| row[field].is_null()) {
        Float
    } else {
        Int
    }
}

pub(crate) fn rows<'a>(book: &'a Map<String, Value>, table: &str) -> Result<&'a [Value]> {
    book.get(table)
        .and_then(Value::as_array)
        .map(Vec::as_slice)
        .ok_or_else(|| invalid(format!("Missing native ledger table: {table}")))
}

/// The explicit slippage flag determines the original zero-row orders schema.
pub fn encode_book(
    book: &crate::stock_cash_account::Book<'_>,
    explicit_slippage: bool,
) -> Result<Members> {
    let rows = serde_json::to_value(book).map_err(|error| invalid(error.to_string()))?;
    encode_book_rows_for(&rows, explicit_slippage, book.explicit_orders)
}

pub(crate) fn encode_book_rows(value: &Value, explicit_slippage: bool) -> Result<Members> {
    encode_book_rows_for(value, explicit_slippage, false)
}

fn encode_book_rows_for(
    value: &Value,
    explicit_slippage: bool,
    explicit_orders: bool,
) -> Result<Members> {
    let object = value
        .as_object()
        .ok_or_else(|| invalid("Stock cash ledger is not a table map"))?;
    let mixed = object.contains_key("corporate_action_issues");
    let exchange = object.contains_key("share_exchange_ledger");
    if object.len() != 7 + usize::from(mixed) + usize::from(exchange) || mixed && exchange {
        return Err(invalid("Unsupported stock cash ledger table inventory"));
    }
    let mut files = Members::new();
    let mut put = |name, fields: &[Field]| -> Result<()> {
        files.insert(name, encode_table(name, rows(object, name)?, fields)?);
        Ok(())
    };

    let orders = rows(object, "orders")?;
    let declared_orders =
        explicit_orders || orders.first().is_some_and(|row| row.get("price_rule").is_some());
    // Python sum starts at integer zero. A cash-only account never adds
    // a floating fill notional, so pandas keeps the entire column as int64.
    let traded_dtype = if orders
        .iter()
        .any(|row| integer(&row["fill_quantity"]).is_some_and(|shares| shares != 0))
    {
        Float
    } else {
        Int
    };
    let mut equity = vec![
        ("trade_date", Date),
        ("daily_return", Float),
        ("nav_cny", Float),
        ("cash_cny", Float),
        ("receivable_cny", Float),
        ("market_value_cny", Float),
        ("exposure", Float),
        ("cost_cny", Float),
        ("traded_cny", traded_dtype),
        ("withdrawal_cny", Float),
        ("unmet_withdrawal_cny", Float),
        ("forced_sale_count", Float),
        ("reserve_breach", Bool),
        ("positions", Int),
        ("total_wealth_cny", Float),
    ];
    let mut accounting = vec![
        ("trade_date", Date),
        ("cash_before", Float),
        ("signed_fill_notional", Float),
        ("cost", Float),
        ("cash_after", Float),
        ("market_value", Float),
        ("reported_nav", Float),
        ("external_cashflow", Float),
        ("settlement_cashflow", Float),
        ("receivables", Float),
    ];
    if mixed {
        equity.extend([
            ("potential_dividend_tax_cny", Float),
            ("net_liquidation_nav_cny", Float),
            ("dividend_tax_payable_cny", Float),
            ("dividend_tax_paid_cny", Float),
        ]);
        accounting.extend([
            ("dividend_tax_payable_cny", Float),
            ("dividend_tax_payable_change_cny", Float),
        ]);
    }
    if exchange {
        equity.extend([
            ("security_market_value_cny", Float),
            ("rights_market_value_cny", Float),
            ("security_exposure", Float),
        ]);
        let has_transfer = rows(object, "share_exchange_ledger")?
            .iter()
            .any(|row| matches!(row["phase"].as_str(), Some("lock" | "release")));
        accounting.extend([
            ("security_market_value", Float),
            ("rights_market_value", Float),
            (
                "noncash_transfer_net_cny",
                if has_transfer { Float } else { Int },
            ),
        ]);
    }
    put("daily_equity", &equity)?;
    put("accounting", &accounting)?;

    let mut order_schema = if orders.is_empty() && !declared_orders {
        vec![
            ("trade_date", Null),
            ("target_id", Null),
            ("ts_code", Null),
            ("fill_quantity", Float),
            ("execution_price", Float),
            ("cash_after", Float),
            ("adv20_cny", Float),
            ("requested_quantity", Float),
            ("status", Null),
            ("formation", Null),
        ]
    } else {
        vec![
            ("target_id", Text),
            ("trade_date", Date),
            ("formation", Date),
            ("ts_code", Text),
            ("old_quantity", Int),
            ("requested_quantity", if declared_orders { Int } else { nullable_request(orders) }),
            ("fill_quantity", Int),
            ("execution_price", Float),
            ("fee_cny", Float),
            ("dividend_tax_cny", Float),
            ("cash_after", Float),
            ("status", Text),
            ("reason", Text),
            ("adv20_cny", Float),
        ]
    };
    if declared_orders || explicit_slippage || mixed && !orders.is_empty() {
        order_schema.extend([("raw_open_price", Float), ("slippage_cny", Float)]);
    }
    if declared_orders {
        order_schema.extend([("price_rule", Text), ("limit_price", Float)]);
    }
    put("orders", &order_schema)?;

    let targets = rows(object, "targets")?;
    let target_schema = if targets.is_empty() && !declared_orders {
        vec![("trade_date", Null), ("target_id", Null)]
    } else {
        vec![
            ("target_id", Text),
            ("formation", Date),
            ("trade_date", Date),
            ("ts_code", Text),
            ("target_weight", Float),
            ("requested_quantity", if declared_orders { Int } else { nullable_request(targets) }),
            ("reason", Text),
        ]
    };
    put("targets", &target_schema)?;

    let positions = rows(object, "positions")?;
    let mut position_schema = vec![
        ("trade_date", Date),
        ("ts_code", Text),
        ("position_before", Int),
        ("fill_quantity", Int),
        ("position_adjustment", Int),
        ("position_after", Int),
        ("valuation_price", Float),
        ("market_value", Float),
        ("pnl_contribution_cny", Float),
        ("weight", Float),
        ("stale_valuation", Bool),
    ];
    if positions.is_empty() && !declared_orders {
        for (index, (_, kind)) in position_schema.iter_mut().enumerate() {
            *kind = if index < 2 { Null } else { Float };
        }
    } else if exchange {
        position_schema.extend([
            ("instrument_type", Text),
            (
                "exchange_event_id",
                if declared_orders { Text } else { nullable(positions, "exchange_event_id", Text) },
            ),
            ("noncash_transfer_cny", Float),
        ]);
    }
    if declared_orders {
        position_schema.extend([("signed_fill_notional", Float), ("traded_cny", Float)]);
    }
    put("positions", &position_schema)?;

    let tax = rows(object, "tax_ledger")?;
    let mut tax_schema = vec![
        ("trade_date", Date),
        ("ts_code", Text),
        ("acquired", Date),
        ("quantity", Int),
        ("taxable_per_share", Float),
        ("rate", Float),
        ("tax_cny", Float),
    ];
    if mixed {
        tax_schema.extend([
            ("event_id", Text),
            (
                "deduction_due_date",
                if declared_orders { Date } else { nullable(tax, "deduction_due_date", Date) },
            ),
            ("collection_date", if declared_orders { Date } else { nullable(tax, "collection_date", Date) }),
        ]);
        if tax.is_empty() && !declared_orders {
            for (_, kind) in &mut tax_schema {
                *kind = Null;
            }
        }
    } else if tax.is_empty() && !declared_orders {
        tax_schema.clear();
    }
    if declared_orders {
        tax_schema.push(("target_id", Text));
    }
    put("tax_ledger", &tax_schema)?;

    let actions = rows(object, "corporate_actions")?;
    put("corporate_actions", &action_schema(actions, mixed, declared_orders))?;
    if mixed {
        let issues = rows(object, "corporate_action_issues")?;
        let mut issue_schema = [
            ("event_id", Text),
            ("ts_code", Text),
            ("record_date", Date),
            ("ex_date", Date),
            ("pay_date", Date),
            ("error", Text),
            ("source_ref", Text),
            ("affects_positions", Bool),
        ];
        for (name, kind) in &mut issue_schema {
            if !declared_orders || !matches!(*name, "ts_code" | "error" | "affects_positions") {
                *kind = nullable(issues, name, *kind);
            }
        }
        put("corporate_action_issues", &issue_schema)?;
    }
    if exchange {
        let rights = rows(object, "share_exchange_ledger")?;
        let has_transfer = rights
            .iter()
            .any(|row| matches!(row["phase"].as_str(), Some("lock" | "release")));
        let mut rights_schema = vec![
            ("trade_date", Date),
            ("event_id", Text),
            ("phase", Text),
            ("old_code", Text),
            ("new_code", Text),
            ("rights_code", Text),
            ("endpoint", Text),
            ("record_old_quantity", Int),
            ("selected_integer_units", Int),
            ("numerator", Int),
            ("denominator", Int),
            ("remainder", Int),
            ("acquired", Date),
            ("original_available", Date),
            ("released_available", Date),
            ("taxable_per_share", Float),
            ("rights_before", Int),
            ("rights_adjustment", Int),
            ("rights_after", Int),
            ("raw_new_close", Float),
            ("rights_market_value", Float),
            ("old_share_adjustment", Int),
            ("new_share_adjustment", Int),
            ("noncash_transfers", Text),
            (
                "noncash_transfer_net_cny",
                if has_transfer || declared_orders { Float } else { Int },
            ),
            ("cash_delta", Float),
            ("fee_cny", Float),
            ("dividend_cny", Float),
            ("protocol_sha", Text),
            ("source_sha", Text),
        ];
        if rights.is_empty() && !declared_orders {
            for (_, kind) in &mut rights_schema {
                *kind = Null;
            }
        }
        put("share_exchange_ledger", &rights_schema)?;
    }
    Ok(files)
}

fn action_schema(rows: &[Value], mixed: bool, explicit_orders: bool) -> Vec<Field<'static>> {
    if rows.is_empty() && !explicit_orders {
        return Vec::new();
    }
    let mut fields = vec![
        ("trade_date", Date),
        ("event_id", Text),
        ("ts_code", Text),
        ("phase", Text),
        ("cash", Float),
        ("shares", Int),
    ];
    if mixed {
        fields.extend([
            ("record_date", Date),
            ("ex_date", Date),
            ("pay_date", Date),
            ("pay_session", Date),
            ("source_ref", if explicit_orders { Text } else { nullable(rows, "source_ref", Text) }),
            (
                "distribution_type",
                if explicit_orders { Text } else { nullable(rows, "distribution_type", Text) },
            ),
            ("entitled_quantity", Int),
            ("security_type", Text),
        ]);
    }
    let (mut converted, mut fraction) = (false, false);
    for row in rows {
        match row["phase"].as_str() {
            Some("etf_reverse_split") if !converted => {
                converted = true;
                let shares = if rows.iter().all(|item| item["phase"] == "etf_reverse_split") {
                    Int
                } else {
                    Float
                };
                fields.extend([
                    ("shares_before", shares),
                    ("shares_after", shares),
                    ("conversion_ratio", Text),
                    ("conversion_rounding", Text),
                    ("source_sha256", Text),
                    ("conversion_confirmation_sha256", Text),
                ]);
            }
            Some("ex_entitlement") if !fraction => {
                fields.push(("fractional_share_lower_bound_loss", Float));
                fraction = true;
            }
            _ => {}
        }
    }
    fields
}

pub enum FormationTable {
    FireTargets,
    FireReceipt,
    DividendSearchFormation,
}

pub fn encode_formation(table: FormationTable, rows: &[Value]) -> Result<Vec<u8>> {
    let (name, columns): (_, &[Field]) = match table {
        FormationTable::FireTargets => (
            "frozen_targets",
            &[
                ("formation_date", Date),
                ("ts_code", Text),
                ("target_weight", Float),
                ("available_at", Date),
                ("industry", Text),
                ("feature", Float),
                ("beta120", Float),
                ("circ_mv", Float),
                ("adv20", Float),
            ],
        ),
        FormationTable::FireReceipt => (
            "formation_receipt",
            &[
                ("formation_date", Date),
                ("source_qualified", Int),
                ("selected", Int),
                ("residual_std", Float),
                ("source_ann_max", Date),
                ("formation_gross", Float),
            ],
        ),
        FormationTable::DividendSearchFormation => (
            "formation",
            &[
                ("formation_date", Date),
                ("role", Text),
                ("ts_code", Text),
                ("target_weight", Float),
                ("priority", Int),
            ],
        ),
    };
    encode_table(name, rows, columns)
}
