//! Reconciles signed v2 trend ledgers without calling the Python account engine.
use crate::error::{Error, Result};
use bytes::Bytes;
use chrono::NaiveDate;
use parquet::{
    file::reader::{FileReader, SerializedFileReader},
    record::{Field, Row},
};
use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet};

const CASH_TOLERANCE: f64 = 0.01;

pub fn reconcile(
    manifest: &Value,
    repriced: bool,
    load: impl Fn(&Value) -> Result<Vec<u8>>,
) -> Result<Value> {
    let mut books = BTreeMap::new();
    let accounts = manifest["accounts"].as_array().unwrap();
    for account in accounts {
        let id = crate::wire::text(account, "computation_id");
        let members = &account["evidence"];
        let scope = (crate::wire::text(account, "scenario"), members);
        if books.insert(id, scope).is_some_and(|prior| prior != scope) {
            return Err(Error::bad("trend_ledger_computation_members_differ"));
        }
    }

    let mut sessions = 0;
    let mut orders = 0;
    let mut actions = 0;
    let mut max_residual = 0_f64;
    for (scenario, members) in books.values() {
        let load_table = |name: &str| {
            let basename = format!("{name}.parquet");
            let mut matches = members.as_array().unwrap().iter().filter(|r| {
                crate::wire::text(r, "path").rsplit('/').next() == Some(basename.as_str())
            });
            let member = matches.next().ok_or_else(schema_error)?;
            if matches.next().is_some() {
                return Err(schema_error());
            }
            load(member)
        };
        let stats = reconcile_book(load_table, scenario, repriced)?;
        sessions += stats.sessions;
        orders += stats.orders;
        actions += stats.actions;
        max_residual = max_residual.max(stats.max_residual);
    }
    Ok(json!({
        "schema":"qr-trend-ledger-reconciliation-v1", "status":"passed",
        "scope":"signed_v2_ledger_cash_positions_receivables_and_nav",
        "logical_accounts":accounts.len(), "computed_accounts":books.len(),
        "account_sessions":sessions, "orders":orders, "actions":actions,
        "max_abs_cash_nav_residual":max_residual
    }))
}

fn schema_error() -> Error {
    Error::bad("unsupported_trend_ledger_schema")
}

fn mismatch() -> Error {
    Error::bad("trend_ledger_reconciliation_failed")
}

fn rows(data: Vec<u8>) -> Result<Vec<Row>> {
    let reader = SerializedFileReader::new(Bytes::from(data)).map_err(|_| schema_error())?;
    if reader.metadata().file_metadata().num_rows() == 0 {
        return Ok(Vec::new());
    }
    reader
        .get_row_iter(None)
        .map_err(|_| schema_error())?
        .map(|row| row.map_err(|_| schema_error()))
        .collect()
}

trait Fields {
    fn field(&self, name: &str) -> Result<&Field>;
    fn text(&self, name: &str) -> Result<&str>;
    fn int(&self, name: &str) -> Result<i64>;
    fn number(&self, name: &str) -> Result<f64>;
    fn date(&self, name: &str) -> Result<NaiveDate>;
}

impl Fields for Row {
    fn field(&self, name: &str) -> Result<&Field> {
        self.get_column_iter()
            .find_map(|(key, value)| (key == name).then_some(value))
            .ok_or_else(schema_error)
    }

    fn text(&self, name: &str) -> Result<&str> {
        match self.field(name)? {
            Field::Str(value) if !value.is_empty() => Ok(value),
            _ => Err(schema_error()),
        }
    }

    fn int(&self, name: &str) -> Result<i64> {
        match self.field(name)? {
            Field::Long(value) => Ok(*value),
            _ => Err(schema_error()),
        }
    }

    fn number(&self, name: &str) -> Result<f64> {
        match self.field(name)? {
            Field::Double(value) if value.is_finite() => Ok(*value),
            // Pandas writes all-zero market value in cash-only accounts as int64.
            Field::Long(value) if value.unsigned_abs() <= (1_u64 << 53) => Ok(*value as f64),
            _ => Err(schema_error()),
        }
    }

    fn date(&self, name: &str) -> Result<NaiveDate> {
        let raw = self.text(name)?;
        let value = NaiveDate::parse_from_str(raw, "%Y-%m-%d").map_err(|_| schema_error())?;
        if value.format("%Y-%m-%d").to_string() != raw {
            return Err(schema_error());
        }
        Ok(value)
    }
}

fn by_date(data: Vec<Row>) -> Result<BTreeMap<NaiveDate, Vec<Row>>> {
    let mut grouped = BTreeMap::<_, Vec<_>>::new();
    for row in data {
        grouped
            .entry(row.date("trade_date")?)
            .or_default()
            .push(row);
    }
    Ok(grouped)
}

fn close(actual: f64, expected: f64, tolerance: f64) -> Result<f64> {
    let difference = (actual - expected).abs();
    if !(difference <= tolerance) {
        return Err(mismatch());
    }
    Ok(difference)
}

fn add(left: i64, right: i64) -> Result<i64> {
    left.checked_add(right).ok_or_else(mismatch)
}

#[derive(Default)]
struct BookStats {
    sessions: usize,
    orders: usize,
    actions: usize,
    max_residual: f64,
}

type Units = BTreeMap<String, i64>;

fn units(book: &Units, symbol: &str) -> i64 {
    book.get(symbol).copied().unwrap_or(0)
}

fn set_units(book: &mut Units, symbol: &str, qty: i64) -> Result<()> {
    if qty < 0 {
        return Err(mismatch());
    }
    if qty == 0 {
        book.remove(symbol);
    } else {
        book.insert(symbol.to_owned(), qty);
    }
    Ok(())
}

fn applied_fill(fill: &Row, bps: f64) -> Result<(i64, f64, f64)> {
    let sign = match fill.text("side")? {
        "buy" => 1,
        "sell" => -1,
        _ => return Err(mismatch()),
    };
    let request = fill.int("requested_quantity")?;
    let qty = fill.int("fill_quantity")?;
    let cancelled = fill.int("cancelled_quantity")?;
    if request.signum() != sign
        || add(qty, cancelled)? != request
        || (qty != 0 && qty.signum() != sign)
        || (cancelled != 0 && cancelled.signum() != sign)
        || (sign == 1 && qty % 100 != 0)
    {
        return Err(mismatch());
    }
    let opening = fill.number("open")?;
    if opening <= 0.0 {
        return Err(mismatch());
    }
    let price = opening * (1.0 + sign as f64 * bps / 10_000.0);
    let notional = qty as f64 * price;
    let fee = if qty == 0 {
        0.0
    } else {
        5.0_f64.max(notional.abs() * 0.0003)
    };
    close(fill.number("execution_price")?, price, 1e-10)?;
    close(fill.number("fill_notional")?, notional, 1e-8)?;
    close(fill.number("cost")?, fee, 1e-9)?;
    close(
        fill.number("slippage_cost")?,
        (qty as f64 * (price - opening)).abs(),
        1e-8,
    )?;
    Ok((qty, notional, fee))
}

fn reconcile_book(
    load: impl Fn(&str) -> Result<Vec<u8>>,
    scenario: &str,
    repriced: bool,
) -> Result<BookStats> {
    let contracts = rows(load("execution_contract")?)?;
    let [contract] = contracts.as_slice() else {
        return Err(schema_error());
    };
    if contract.len() != 4 + usize::from(repriced)
        || contract.text("engine_version")? != "trend_cash_share_v2_decimal"
    {
        return Err(schema_error());
    }
    let initial_cash = contract.number("initial_cash")?;
    let (cost, expected_delay) = match scenario {
        "normal" => (1.0, 1),
        "cost" => (2.0, 1),
        "delay" => (1.0, 2),
        _ => return Err(schema_error()),
    };
    let bps = if repriced {
        let value = contract.number("slippage_bps")?;
        if value != cost * 25.0 {
            return Err(mismatch());
        }
        value
    } else {
        cost * 5.0
    };
    let delay = contract.int("delay")?;
    if initial_cash <= 0.0 || delay != expected_delay || contract.number("cost")? != cost {
        return Err(mismatch());
    }

    let days = rows(load("daily_account")?)?;
    let mut fills = by_date(rows(load("fills")?)?)?;
    let mut positions = by_date(rows(load("positions")?)?)?;
    let mut actions = by_date(rows(load("corporate_actions")?)?)?;
    let mut stats = BookStats {
        sessions: days.len(),
        ..BookStats::default()
    };
    let (mut cash, mut receivables) = (initial_cash, 0.0_f64);
    let mut holdings = Units::new();
    let mut session_index = BTreeMap::new();
    for (i, day) in days.iter().enumerate() {
        let date = day.date("trade_date")?;
        if session_index
            .last_key_value()
            .is_some_and(|(prior, _)| date <= *prior)
        {
            return Err(mismatch());
        }
        session_index.insert(date, i);
        let before = holdings.clone();
        let mut splits = Units::new();
        let mut filled = Units::new();
        let mut flow = 0.0;
        let mut fees = 0.0;
        let mut signed_notional = 0.0;
        close(day.number("cash_before")?, cash, CASH_TOLERANCE)?;

        for event in actions.remove(&date).unwrap_or_default() {
            let symbol = event.text("ts_code")?;
            let paid = event.number("cash_paid")?;
            let delta = event.number("receivable_delta")?;
            let change = event.int("position_adjustment")?;
            let kind = event.text("kind")?;
            match kind {
                "split" if i > 0 && paid == 0.0 && delta == 0.0 => {
                    let old = units(&holdings, symbol);
                    let updated = add(old, change)?;
                    if event.int("quantity_before")? != old
                        || event.int("quantity_after")? != updated
                        || splits.insert(symbol.into(), change).is_some()
                    {
                        return Err(mismatch());
                    }
                    set_units(&mut holdings, symbol, updated)?;
                }
                "dividend_ex" | "dividend_pay" if change == 0 => {
                    if (kind == "dividend_ex" && (paid != 0.0 || delta < 0.0))
                        || (kind == "dividend_pay" && (paid < 0.0 || paid != -delta))
                    {
                        return Err(mismatch());
                    }
                }
                _ => return Err(mismatch()),
            }
            flow += paid;
            cash += paid;
            receivables += delta;
            stats.actions += 1;
        }

        for (j, fill) in fills
            .remove(&date)
            .unwrap_or_default()
            .into_iter()
            .enumerate()
        {
            let formation = fill.date("formation_date")?;
            if session_index.get(&formation).map(|f| f + delay as usize) != Some(i)
                || fill.text("order_id")? != format!("{date}-{j}")
            {
                return Err(mismatch());
            }
            let symbol = fill.text("ts_code")?;
            let (qty, notional, fee) = applied_fill(&fill, bps)?;
            let updated = add(units(&holdings, symbol), qty)?;
            set_units(&mut holdings, symbol, updated)?;
            filled.insert(symbol.into(), add(units(&filled, symbol), qty)?);
            cash -= notional + fee;
            if cash < -1e-8 {
                return Err(mismatch());
            }
            signed_notional += notional;
            fees += fee;
            stats.orders += 1;
        }

        let required: BTreeSet<_> = before
            .keys()
            .chain(splits.keys())
            .chain(filled.keys())
            .chain(holdings.keys())
            .map(String::as_str)
            .collect();
        let mut marked = BTreeSet::new();
        let marks = positions.remove(&date).unwrap_or_default();
        let mut market_value = 0.0;
        for position in &marks {
            let symbol = position.text("ts_code")?;
            let price = position.number("close")?;
            let qty = units(&holdings, symbol);
            if !marked.insert(symbol)
                || price <= 0.0
                || position.int("position_before")? != units(&before, symbol)
                || position.int("position_adjustment")? != units(&splits, symbol)
                || position.int("fill_quantity")? != units(&filled, symbol)
                || position.int("position_after")? != qty
            {
                return Err(mismatch());
            }
            let value = qty as f64 * price;
            close(position.number("market_value")?, value, CASH_TOLERANCE)?;
            market_value += value;
        }
        if marked != required || day.int("position_count")? != holdings.len() as i64 {
            return Err(mismatch());
        }
        let nav = cash + market_value + receivables;
        close(
            day.number("nav")?,
            nav / initial_cash,
            CASH_TOLERANCE / initial_cash,
        )?;
        for (field, expected) in [
            ("settlement_cashflow", flow),
            ("cost", fees),
            ("signed_fill_notional", signed_notional),
            ("cash_after", cash),
            ("market_value", market_value),
            ("receivables", receivables),
            ("reported_nav", nav),
        ] {
            stats.max_residual =
                stats
                    .max_residual
                    .max(close(day.number(field)?, expected, CASH_TOLERANCE)?);
        }
    }
    if days.len() < 2 || !fills.is_empty() || !positions.is_empty() || !actions.is_empty() {
        return Err(mismatch());
    }
    Ok(stats)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn buy(fee: f64, cancelled: i64) -> Row {
        Row::new(vec![
            ("side".into(), Field::Str("buy".into())),
            ("requested_quantity".into(), Field::Long(100)),
            ("fill_quantity".into(), Field::Long(100)),
            ("cancelled_quantity".into(), Field::Long(cancelled)),
            ("open".into(), Field::Double(10.0)),
            ("execution_price".into(), Field::Double(10.005)),
            ("fill_notional".into(), Field::Double(1000.5)),
            ("cost".into(), Field::Double(fee)),
            ("slippage_cost".into(), Field::Double(0.5)),
        ])
    }

    #[test]
    fn checks_original_commission_floor_and_share_conservation() {
        assert_eq!(applied_fill(&buy(5.0, 0), 5.0).unwrap().0, 100);
        assert_eq!(applied_fill(&buy(0.3, 0), 5.0), Err(mismatch()));
        assert_eq!(applied_fill(&buy(5.0, -1), 5.0), Err(mismatch()));
        assert!(close(f64::NAN, 0.0, CASH_TOLERANCE).is_err());
    }

    #[test]
    fn reads_cash_only_valuation_from_the_historical_integer_column() {
        let row = Row::new(vec![("market_value".into(), Field::Long(0))]);
        assert_eq!(row.number("market_value"), Ok(0.0));
    }
}
