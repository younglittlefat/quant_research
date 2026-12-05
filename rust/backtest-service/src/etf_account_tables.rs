//! Flat Parquet members for the historical ETFResearch cash-entitlement book.
use crate::stock_cash_tables::{encode_table, invalid, rows, Field, Kind, Members};
use parquet::errors::Result;
use serde_json::Value;

use Kind::{Boolean as Bool, Date, Float, Integer as Int, Text, TextDtype};

pub fn encode_book(book: &crate::etf_account::Book<'_>) -> Result<Members> {
    let rows = serde_json::to_value(book).map_err(|error| invalid(error.to_string()))?;
    encode_book_rows(&rows)
}

pub fn encode_order_book(book: &crate::etf_account::Book<'_>) -> Result<Members> {
    let rows = serde_json::to_value(book).map_err(|error| invalid(error.to_string()))?;
    encode_rows(&rows, true)
}

pub(crate) fn encode_book_rows(value: &Value) -> Result<Members> {
    encode_rows(value, false)
}

fn encode_rows(value: &Value, declared_orders: bool) -> Result<Members> {
    let object = value
        .as_object()
        .ok_or_else(|| invalid("ETF ledger is not a table map"))?;
    const METADATA: &[&str] = &[
        "branch_counts",
        "account_version",
        "execution_policy",
        "execution_lag",
        "cost_contract",
        "target_event_dates",
        "unexecuted_terminal_event",
    ];
    if object.len() != METADATA.len() + 5 || METADATA.iter().any(|key| !object.contains_key(*key)) {
        return Err(invalid("Unsupported ETF cash ledger table inventory"));
    }
    let mut out = Members::new();
    for (name, fields) in [
        (
            "daily_equity",
            &[
                ("trade_date", Date),
                ("item_id", Text),
                ("cost_bps", Int),
                ("nav_cny", Float),
                ("nav", Float),
                ("daily_return", Float),
                ("turnover", Float),
                ("commission_cny", Float),
                ("cash_cny", Float),
                ("cash_weight", Float),
                ("position_count", Int),
                ("window_id", Text),
                ("receivable_cny", Float),
                ("open_nav_cny", Float),
                ("cash_available_at_open_cny", Float),
            ][..],
        ),
        (
            "order_ledger",
            &[
                ("trade_date", Date),
                ("signal_date", Date),
                ("item_id", Text),
                ("cost_bps", Int),
                ("ts_code", Text),
                ("side", Text),
                ("requested_shares", Int),
                ("filled_shares", Int),
                ("execution_price", Float),
                ("reason", Text),
                ("commission_cny", Float),
                ("cash_after", Float),
                ("window_id", Text),
            ][..],
        ),
        (
            "holding_ledger",
            &[
                ("trade_date", Date),
                ("item_id", Text),
                ("cost_bps", Int),
                ("ts_code", Text),
                ("shares", Int),
                ("market_value_cny", Float),
                ("weight", Float),
                ("window_id", Text),
            ][..],
        ),
        (
            "dividend_entitlements",
            &[
                ("event_id", Text),
                ("ts_code", Text),
                ("record_date", Date),
                ("ex_date", Date),
                ("pay_date", Date),
                ("cash_per_share", Float),
                ("status", Text),
                ("action_type", Text),
                ("entitled_shares", Int),
                ("entitlement_cny", Float),
                ("recognized", Bool),
                ("paid", Bool),
            ][..],
        ),
    ] {
        let rows = rows(object, name)?;
        out.insert(
            name,
            encode_table(name, rows, if rows.is_empty() && !declared_orders { &[] } else { fields })?,
        );
    }
    let name = "corporate_action_ledger";
    let original = rows(object, name)?;
    let has_split = original.iter().any(|row| row["phase"] == "split_pre_open");
    let mut fields = Vec::new();
    if original.is_empty() && declared_orders {
        fields.extend([
            ("trade_date", Date), ("posting_session", Date), ("item_id", Text), ("cost_bps", Int),
            ("event_id", Text), ("ts_code", Text), ("phase", Text), ("entitled_shares", Int),
            ("cash_per_share", Float), ("entitlement_cny", Float), ("cash_after", Float),
            ("receivable_after", Float), ("window_id", Text), ("shares_before", Int),
            ("shares_after", Int), ("shares_delta", Int), ("split_ratio", TextDtype),
        ]);
    } else if !original.is_empty() {
        fields.extend([
            ("trade_date", Date),
            ("posting_session", Date),
            ("item_id", Text),
            ("cost_bps", Int),
            ("event_id", Text),
            ("ts_code", Text),
            ("phase", Text),
            ("entitled_shares", Int),
        ]);
        let cash = [
            ("cash_per_share", Float),
            ("entitlement_cny", Float),
            ("cash_after", Float),
            ("receivable_after", Float),
            ("window_id", Text),
        ];
        let split_first = original[0]["phase"] == "split_pre_open";
        if !split_first {
            fields.extend(cash);
        }
        if has_split {
            let share_dtype = if original.iter().all(|row| row["phase"] == "split_pre_open") {
                Int
            } else {
                Float
            };
            fields.extend([
                ("shares_before", share_dtype),
                ("shares_after", share_dtype),
                ("shares_delta", share_dtype),
                ("split_ratio", TextDtype),
            ]);
        }
        if split_first {
            fields.extend(cash);
        }
    }
    let mut converted;
    let prepared = if has_split {
        converted = original.to_vec();
        // pandas promotes an integer-only ratio column to float when cash
        // rows leave it missing. If any declared ratio is text, the mixed
        // object column instead preserves integer stringification.
        let promoted = original.iter().any(|row| row["phase"] != "split_pre_open")
            && original.iter().filter(|row| row["phase"] == "split_pre_open")
                .all(|row| row["split_ratio"].is_i64());
        for row in &mut converted {
            if let Some(value) = row["split_ratio"].as_i64() {
                row["split_ratio"] = Value::String(if promoted {format!("{value}.0")} else {value.to_string()});
            }
        }
        converted.as_slice()
    } else {
        original
    };
    out.insert(name, encode_table(name, prepared, &fields)?);
    Ok(out)
}

/// Encode declared ETF target columns in the same order as the input quote universe.
pub fn encode_frozen_targets(codes: &[String], rows: &[Value]) -> Result<Vec<u8>> {
    let mut fields = Vec::with_capacity(codes.len() + 1);
    fields.push(("formation_date", Date));
    fields.extend(codes.iter().map(|code| (code.as_str(), Float)));
    encode_table("frozen_targets", rows, &fields)
}

pub fn encode_aer232_formation(rows: &[Value]) -> Result<Vec<u8>> {
    if rows.first().is_some_and(|row| row.get("selected").is_none()) {
        return encode_aer232_fallback_receipt(rows);
    }
    const FIELDS: &[Field] = &[
        ("formation_date", Date),
        ("risk_ready", Bool),
        ("base_fallback", Bool),
        ("base_gross", Float),
        ("growth_vol20", Float),
        ("dividend_vol20", Float),
        ("selected", Text),
        ("parent", Text),
        ("base_variance", Float),
        ("information_scale", Float),
        ("information_variance", Float),
        ("information_gross", Float),
        ("information_raw", Text),
        ("matched_scale", Float),
        ("matched_variance", Float),
        ("matched_gross", Float),
        ("matched_raw", Text),
        ("role", Text),
        ("kind", Text),
        ("information_clock", Text),
        ("source_qualified", Int),
    ];
    encode_table("formation_receipt", rows, FIELDS)
}

pub fn encode_aer232_fixed_receipt(rows: &[Value]) -> Result<Vec<u8>> {
    if rows.first().is_some_and(|row| row.get("selected").is_none()) {
        return encode_aer232_fallback_receipt(rows);
    }
    const FIELDS: &[Field] = &[
        ("formation_date", Date),
        ("risk_ready", Bool),
        ("base_fallback", Bool),
        ("base_gross", Float),
        ("selected", Text),
        ("base_variance", Float),
        ("fixed_dividend_scale", Float),
        ("fixed_dividend_variance", Float),
        ("fixed_dividend_gross", Float),
        ("fixed_dividend_raw", Text),
        ("role", Text),
        ("kind", Text),
        ("information_clock", Text),
        ("source_qualified", Int),
    ];
    encode_table("formation_receipt", rows, FIELDS)
}

fn encode_aer232_fallback_receipt(rows: &[Value]) -> Result<Vec<u8>> {
    const FIELDS: &[Field] = &[("formation_date", Date), ("risk_ready", Bool), ("base_fallback", Bool),
        ("base_gross", Float), ("role", Text), ("kind", Text), ("information_clock", Text), ("source_qualified", Int)];
    encode_table("formation_receipt", rows, FIELDS)
}
