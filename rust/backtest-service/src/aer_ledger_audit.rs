//! Independent ledger audit of persisted ETF Parquet output.
//!
//! It reconstructs cash, marks, fees, shares and issuer-event effects from
//! the verified market input. Signal independence, capacity, qualification,
//! advisory stress and a service attestation are outside this component.

use crate::{etf_account::{Input, OrderRequest, Rounding, SessionMark, ShareRatio}, wire};
use bytes::Bytes;
use chrono::{DateTime, Utc};
use parquet::{basic::{LogicalType, TimeUnit, Type as PhysicalType},
    file::reader::{FileReader, SerializedFileReader}, format::NanoSeconds, record::Field,
    schema::types::SchemaDescriptor};
use serde_json::{json, Map, Value};
use std::{collections::{BTreeMap, BTreeSet}, fs, path::Path};

type Result<T> = std::result::Result<T, &'static str>;
const DAY_NS: i64 = 86_400_000_000_000;

fn text<'a>(row: &'a Value, key: &str) -> Result<&'a str> {
    row[key].as_str().filter(|v| !v.is_empty()).ok_or("aer_audit_schema")
}
fn number(row: &Value, key: &str) -> Result<f64> {
    row[key].as_f64().filter(|v| v.is_finite()).ok_or("aer_audit_schema")
}
fn integer(row: &Value, key: &str) -> Result<i64> {
    row[key].as_i64().or_else(|| row[key].as_f64().filter(|v|
        v.is_finite() && v.fract() == 0.0 && v.abs() <= (1_u64 << 53) as f64).map(|v| v as i64))
        .ok_or("aer_audit_schema")
}

fn identity(row: &Value, input: &Input, explicit: bool) -> Result<()> {
    let window = match input.cost_bps {
        5 => "full_cost5", 8 => "full_cost8", 13 => "full_cost13", 20 => "full_cost20",
        10 if !input.opening_clock.legacy() => "full_cost10",
        10 if input.execution_policy.as_ref().is_some_and(|p| p.commission_rate == 0.0006 && p.min_fee == 5.0) => "declared_cost",
        0..=9_999 if explicit => "declared_cost",
        _ => return Err("aer_audit_execution"),
    };
    if text(row,"item_id")? != input.item_id || integer(row,"cost_bps")? != i64::from(input.cost_bps)
        || text(row,"window_id")? != window { return Err("aer_audit_execution"); }
    Ok(())
}

pub(crate) fn table(root: &Path, references: &Value, name: &str) -> Result<Vec<Value>> {
    read_table(root, references, name, false)
}

fn empty_order_table_schema(name: &str, schema: &SchemaDescriptor) -> Result<()> {
    let expected: &[&str] = match name {
        "order_ledger" => &["trade_date","signal_date","item_id","cost_bps","ts_code","side",
            "requested_shares","filled_shares","execution_price","reason","commission_cny","cash_after","window_id"],
        "holding_ledger" => &["trade_date","item_id","cost_bps","ts_code","shares","market_value_cny","weight","window_id"],
        "corporate_action_ledger" => &["trade_date","posting_session","item_id","cost_bps","event_id","ts_code",
            "phase","entitled_shares","cash_per_share","entitlement_cny","cash_after","receivable_after",
            "window_id","shares_before","shares_after","shares_delta","split_ratio"],
        "dividend_entitlements" => &["event_id","ts_code","record_date","ex_date","pay_date","cash_per_share",
            "status","action_type","entitled_shares","entitlement_cny","recognized","paid"],
        _ => return Err("aer_audit_schema"),
    };
    if schema.columns().len() != expected.len() { return Err("aer_audit_schema"); }
    for (column, &field) in schema.columns().iter().zip(expected) {
        let (physical, logical) = match field {
            "trade_date" | "signal_date" | "posting_session" | "record_date" | "ex_date" | "pay_date" =>
                (PhysicalType::INT64, Some(LogicalType::Timestamp { is_adjusted_to_u_t_c:false, unit:TimeUnit::NANOS(NanoSeconds {}) })),
            "item_id" | "ts_code" | "side" | "reason" | "window_id" | "event_id" | "phase" | "split_ratio"
                | "status" | "action_type" => (PhysicalType::BYTE_ARRAY, Some(LogicalType::String)),
            "cost_bps" | "requested_shares" | "filled_shares" | "shares" | "entitled_shares" | "shares_before"
                | "shares_after" | "shares_delta" => (PhysicalType::INT64, None),
            "recognized" | "paid" => (PhysicalType::BOOLEAN, None),
            _ => (PhysicalType::DOUBLE, None),
        };
        if column.name() != field || column.physical_type() != physical || column.logical_type() != logical
            || column.max_def_level() != 1 || column.max_rep_level() != 0 {
            return Err("aer_audit_schema");
        }
    }
    Ok(())
}

fn read_table(root: &Path, references: &Value, name: &str, explicit: bool) -> Result<Vec<Value>> {
    let reference = &references[name];
    let digest = reference["sha256"].as_str().filter(|s| wire::digest(s)).ok_or("aer_audit_reference")?;
    let size = reference["bytes"].as_u64().ok_or("aer_audit_reference")?;
    let bytes = fs::read(root.join(format!("{name}.parquet"))).map_err(|_| "aer_audit_read")?;
    if bytes.len() as u64 != size || wire::sha256(&bytes) != digest { return Err("aer_audit_reference"); }
    let reader = SerializedFileReader::new(Bytes::from(bytes)).map_err(|_| "aer_audit_parquet")?;
    let metadata = reader.metadata().file_metadata();
    if explicit && metadata.num_rows() == 0 {
        empty_order_table_schema(name, metadata.schema_descr())?;
    }
    let mut output = Vec::new();
    for row in reader.get_row_iter(None).map_err(|_| "aer_audit_parquet")? {
        let row = row.map_err(|_| "aer_audit_parquet")?;
        let mut values = Map::new();
        for (name, field) in row.get_column_iter() {
            let date = matches!(name.as_str(), "trade_date" | "signal_date" | "posting_session" |
                "record_date" | "ex_date" | "pay_date");
            let value = match field {
                Field::Null => Value::Null,
                Field::Bool(v) => json!(v),
                Field::Long(v) if date && v.rem_euclid(DAY_NS) == 0 => {
                    let value = DateTime::<Utc>::from_timestamp(v / 1_000_000_000,0).ok_or("aer_audit_schema")?;
                    json!(value.date_naive().format("%Y-%m-%d").to_string())
                }
                Field::Long(v) if !date => json!(v),
                Field::Double(v) if v.is_finite() => json!(v),
                Field::Str(v) => json!(v),
                _ => return Err("aer_audit_schema"),
            };
            if values.insert(name.to_owned(),value).is_some() { return Err("aer_audit_schema"); }
        }
        output.push(Value::Object(values));
    }
    Ok(output)
}

struct Checks { count: usize, max: f64 }
impl Checks {
    fn close(&mut self, actual: f64, expected: f64, tolerance: f64) -> Result<()> {
        let residual = (actual - expected).abs();
        if !residual.is_finite() || residual > tolerance { return Err("aer_audit_financial_mismatch"); }
        self.count += 1;
        self.max = self.max.max(residual);
        Ok(())
    }
}

fn action_balances(row: &Value, cash: &mut f64, receivable: &mut f64, checks: &mut Checks) -> Result<()> {
    match text(row,"phase")? {
        "split_pre_open" | "record_close" => {},
        "ex_receivable" => *receivable += number(row,"entitlement_cny")?,
        "pay_close_non_session" | "pay_close" => {
            let amount = number(row,"entitlement_cny")?;
            *cash += amount;
            *receivable -= amount;
        }
        _ => return Err("aer_audit_source"),
    }
    checks.close(*cash,number(row,"cash_after")?,1e-6)?;
    checks.close(*receivable,number(row,"receivable_after")?,1e-6)
}

// Independent rational calculation of the source-declared share conversion.
fn converted(shares: i64, ratio: &ShareRatio, rounding: Option<Rounding>) -> Result<i64> {
    if shares < 0 { return Err("aer_audit_schema"); }
    let (numerator, denominator) = match ratio {
        ShareRatio::Integer(value) if *value >= 2 => (i128::from(*value),1_i128),
        ShareRatio::Decimal(value) => {
            let error = "aer_audit_ratio";
            let mut parts = value.trim().split(['e', 'E']);
            let significand = parts.next().ok_or(error)?;
            let exponent = parts.next().unwrap_or("0").parse::<i32>().map_err(|_| error)?;
            if parts.next().is_some() { return Err(error); }
            let significand = significand.strip_prefix('+').unwrap_or(significand);
            let (whole, fractional) = significand.split_once('.').unwrap_or((significand, ""));
            let mut coefficient = 0_i128;
            for digit in whole.bytes().chain(fractional.bytes()) {
                if !digit.is_ascii_digit() { return Err(error); }
                coefficient = coefficient.checked_mul(10).and_then(|n| n.checked_add(i128::from(digit - b'0')))
                    .ok_or(error)?;
            }
            let scale = i32::try_from(fractional.len()).ok().and_then(|n| n.checked_sub(exponent)).ok_or(error)?;
            let power = 10_i128.checked_pow(scale.unsigned_abs()).ok_or(error)?;
            let (n, d) = if scale < 0 { (coefficient.checked_mul(power).ok_or(error)?, 1) } else { (coefficient, power) };
            if n == 0 || n == d || rounding.is_none() { return Err(error); }
            (n,d)
        }
        _ => return Err("aer_audit_ratio"),
    };
    let mut product = i128::from(shares).checked_mul(numerator).ok_or("aer_audit_ratio")?;
    if denominator != 1 {
        // Independently implement Decimal's 28 significant digits using the
        // discarded decimal characters, before the declared whole-share rounding.
        let digits = product.to_string();
        if digits.len() > 28 {
            let (kept, dropped) = digits.split_at(28);
            let kept = kept.parse::<i128>().map_err(|_| "aer_audit_ratio")?;
            let first = dropped.as_bytes()[0];
            let round_up = first > b'5' || first == b'5' && (kept % 2 != 0 || dropped.as_bytes()[1..].iter().any(|&d| d != b'0'));
            let factor = 10_i128.pow(dropped.len() as u32);
            product = (kept + i128::from(round_up)).checked_mul(factor).ok_or("aer_audit_ratio")?;
        }
    }
    let result = match rounding {
        Some(Rounding::CeilingInteger | Rounding::CeilingIntegerAfterDecimalMultiplication) =>
            product / denominator + i128::from(product % denominator != 0),
        _ => product / denominator,
    };
    i64::try_from(result).map_err(|_| "aer_audit_ratio")
}

#[derive(Clone, Copy)]
struct AuditFees {
    brokerage: f64,
    minimum: f64,
    slippage_bps: f64,
}

impl AuditFees {
    fn new(input: &Input, explicit: bool) -> Result<Self> {
        let (brokerage, minimum) = input.execution_policy.as_ref().filter(|_| explicit)
            .map_or((0.0003, 5.0), |policy| (policy.commission_rate, policy.min_fee));
        let total_bps = f64::from(input.cost_bps);
        let available = total_bps / 10_000.0 - brokerage;
        if brokerage < 0.0 || !available.is_finite() || available < 0.0 || !minimum.is_finite() || minimum < 0.0 {
            return Err("aer_audit_fee_contract");
        }
        let slippage_bps = if !input.opening_clock.legacy() && total_bps == 10.0 && brokerage == 0.0006 { 4.0 } else if brokerage == 0.0003 { total_bps - 3.0 } else { available * 10_000.0 };
        Ok(Self { brokerage, minimum, slippage_bps })
    }

    fn charge(self, shares: i64, price: f64) -> f64 {
        if shares == 0 { return 0.0; }
        let principal = shares.unsigned_abs() as f64 * price;
        let brokerage = principal * self.brokerage;
        let slippage = principal * self.slippage_bps / 10_000.0;
        if brokerage < self.minimum { self.minimum + slippage } else { brokerage + slippage }
    }
}

// Find the largest affordable lot by testing total cash independently of replay's
// estimated starting quantity and downward walk.
fn affordable_shares(request: i64, cash: f64, price: f64, fees: AuditFees, formed: bool) -> i64 {
    let commission_bound = ((cash - fees.minimum).max(0.0) / price / 100.0).floor() as i64;
    if formed && request % 100 != 0 && request / 100 < commission_bound {
        let remainder = request % 100;
        let (mut lo, mut hi) = (0, request / 100);
        if remainder as f64 * price + fees.charge(remainder, price) > cash + 1e-9 { return 0; }
        while lo < hi {
            let lots = lo + (hi - lo + 1) / 2;
            let shares = lots * 100 + remainder;
            if shares as f64 * price + fees.charge(shares, price) <= cash + 1e-9 {
                lo = lots;
            } else {
                hi = lots - 1;
            }
        }
        return lo * 100 + remainder;
    }
    let (mut lo, mut hi) = (0, (request / 100).min(commission_bound));
    while lo < hi {
        let lots = lo + (hi - lo + 1) / 2;
        let shares = lots * 100;
        if shares as f64 * price + fees.charge(shares, price) <= cash + 1e-9 {
            lo = lots;
        } else {
            hi = lots - 1;
        }
    }
    lo * 100
}

struct DeclaredOrdersAudit {
    policy: crate::etf_account::ExecutionPolicy,
    fees: AuditFees,
    successful_days: BTreeMap<usize, BTreeSet<(usize, bool)>>,
    formed: bool,
}

impl DeclaredOrdersAudit {
    fn new(input: &Input, fees: AuditFees, formed: bool) -> Self {
        let mut policy = input.execution_policy.clone().unwrap_or_default();
        policy.enabled = Some(policy.enabled.unwrap_or(formed));
        policy.forced_exit_reason_tokens = policy.forced_exit_reason_tokens.iter()
            .map(|token| token.trim().to_lowercase()).filter(|token| !token.is_empty()).collect();
        Self { policy, fees, successful_days: BTreeMap::new(), formed }
    }

    fn day(&mut self, input: &Input, day: usize, requests: &[(usize, &OrderRequest<'_>)], rows: &[&Value],
        mut positions: BTreeMap<usize, i64>, mut cash: f64, checks: &mut Checks) -> Result<BTreeMap<usize, i64>> {
        if requests.len() != rows.len() { return Err("aer_audit_order_sequence"); }
        let mut available = positions.clone();
        for (&(code, request), row) in requests.iter().zip(rows) {
            if text(row,"ts_code")? != request.ts_code || integer(row,"requested_shares")? != request.quantity {
                return Err("aer_audit_order_sequence");
            }
            let before = positions.get(&code).copied().unwrap_or(0);
            let raw = *input.quotes.get(day).and_then(|row| row.get(code)).ok_or("aer_audit_session")?;
            let mark = input.session.as_ref().map(|session| session.marks.get(day)
                .and_then(|row| row.get(code)).copied().ok_or("aer_audit_session")).transpose()?;
            let open = (if input.opening_clock.legacy() { mark.map_or(raw.open, |mark| mark.valuation_open) } else { raw.open }).filter(|price| price.is_finite());
            let eligible = mark.is_none_or(|mark| mark.eligible);
            let quantity = request.quantity;
            let buy = quantity > 0;
            let settled = available.get(&code).copied().unwrap_or(0);
            let (filled, reason) = if !eligible {
                (0, "execution_clock_block")
            } else if !input.opening_clock.legacy() && !open.is_some_and(|p| p > 0.0) {
                (0, "missing_open")
            } else if !input.opening_clock.legacy() && !raw.pre_close.is_some_and(|p| p.is_finite() && p > 0.0) {
                (0, "missing_pre_close")
            } else if let Some(price) = open.filter(|price| *price > 0.0)
                .filter(|_| !input.opening_clock.legacy() || raw.volume.is_some_and(|volume| volume.is_finite() && volume > 0.0)) {
                let ratio = raw.pre_close.filter(|value| value.is_finite() && *value > 0.0)
                    .map(|value| price / value);
                let notional = quantity.unsigned_abs() as f64 * if input.opening_clock.legacy() { price } else { raw.pre_close.unwrap() };
                let sale_reason = if quantity == -before { "target_out" } else { "rebalance" };
                let forced_exit = !buy && self.policy.forced_exit_reason_tokens.iter()
                    .any(|token| sale_reason.contains(token));
                let enforce_policy = self.policy.enabled == Some(true) && !forced_exit;
                if buy && ratio.is_some_and(|value| value >= 1.099) {
                    (0, "limit_up_proxy_block")
                } else if !buy && ratio.is_some_and(|value| value <= 0.901) {
                    (0, "limit_down_proxy_block")
                } else if request.limit_price.is_some_and(|limit| {
                    if buy { price > limit.next_up().next_up() } else { price < limit.next_down().next_down() }
                }) {
                    (0, "limit_price_not_met")
                } else if quantity < -before {
                    (0, "insufficient_position")
                } else if !buy && settled == 0 {
                    (0, "t_plus_one_block")
                } else if enforce_policy && notional < self.policy.min_notional {
                    (0, "policy_below_min_notional")
                } else if enforce_policy && notional < self.policy.reversal_notional
                    && self.successful_days.range(..day).rev()
                        .take(usize::try_from(self.policy.reversal_lookback_days.max(0)).unwrap_or(usize::MAX))
                        .any(|(_, fills)| fills.contains(&(code, !buy))) {
                    (0, "policy_adjacent_reversal_cooldown")
                } else {
                    let filled = if buy { affordable_shares(quantity, cash, price, self.fees, self.formed) }
                        else if -quantity >= settled { -settled } else { quantity / 100 * 100 };
                    let reason = if filled == quantity { "filled" } else if filled == 0 { "cash_or_lot_constraint" }
                        else { "partial_cash_or_lot_constraint" };
                    (filled, reason)
                }
            } else {
                (0, "missing_open_or_zero_volume")
            };
            if integer(row,"filled_shares")? != filled || text(row,"reason")? != reason {
                return Err("aer_audit_order_execution");
            }
            if let Some(price) = open {
                checks.close(number(row,"execution_price")?, price, 0.0)?;
            } else if row.get("execution_price") != Some(&Value::Null) {
                return Err("aer_audit_order_execution");
            }
            let mut fee = 0.0;
            if filled != 0 {
                let price = open.ok_or("aer_audit_order_execution")?;
                fee = self.fees.charge(filled, price);
                cash -= filled as f64 * price + fee;
                let after = before.checked_add(filled).ok_or("aer_audit_positions")?;
                if after == 0 { positions.remove(&code); } else { positions.insert(code, after); }
                if !buy { available.insert(code, settled + filled); }
                self.successful_days.entry(day).or_default().insert((code, buy));
            }
            checks.close(number(row,"commission_cny")?,fee,1e-6)?;
            checks.close(number(row,"cash_after")?,cash,1e-6)?;
        }
        Ok(positions)
    }
}

/// Audit five SHA-bound Parquet tables against the input market and events.
pub fn audit(input: &Input, root: &Path, references: &Value) -> Result<Value> {
    audit_tables(input, None, false, root, references)
}

pub fn audit_orders(input: &Input, declared: &[OrderRequest<'_>], root: &Path, references: &Value) -> Result<Value> {
    audit_tables(input, Some(declared), false, root, references)
}

pub(crate) fn audit_formed_orders(input: &Input, declared: &[OrderRequest<'_>], root: &Path, references: &Value) -> Result<Value> {
    audit_tables(input, Some(declared), true, root, references)
}

fn audit_tables(input: &Input, declared: Option<&[OrderRequest<'_>]>, formed: bool, root: &Path, references: &Value) -> Result<Value> {
    let read = |name| read_table(root, references, name, declared.is_some());
    let daily = read("daily_equity")?;
    let orders = read("order_ledger")?;
    let holdings = read("holding_ledger")?;
    let actions = read("corporate_action_ledger")?;
    let entitlements = read("dividend_entitlements")?;
    audit_book(input, declared, formed, &daily, &orders, &holdings, &actions, &entitlements)
}

pub(super) fn audit_rows(input: &Input, daily: &[Value], orders: &[Value], holdings: &[Value],
    actions: &[Value], entitlements: &[Value]) -> Result<Value> {
    audit_book(input, None, false, daily, orders, holdings, actions, entitlements)
}

pub(super) fn audit_order_rows(input: &Input, declared: &[OrderRequest<'_>], daily: &[Value], orders: &[Value],
    holdings: &[Value], actions: &[Value], entitlements: &[Value]) -> Result<Value> {
    audit_book(input, Some(declared), false, daily, orders, holdings, actions, entitlements)
}

fn audit_book(input: &Input, declared: Option<&[OrderRequest<'_>]>, formed: bool, daily: &[Value], orders: &[Value],
    holdings: &[Value], actions: &[Value], entitlements: &[Value]) -> Result<Value> {
    let explicit = declared.is_some();
    let strict = input.cost_bps == 10 && input.execution_policy.as_ref()
        .is_some_and(|p| p.commission_rate == 0.0006 && p.min_fee == 5.0);
    if input.cost_bps == 10 && (!input.opening_clock.legacy() || formed || !explicit) && !strict {
        return Err("aer_audit_execution");
    }
    let execution_costs = AuditFees::new(input, strict || !input.opening_clock.legacy() || explicit && !formed)?;
    let dates = input.sessions.iter().enumerate().map(|(i,d)| (d.as_str(),i)).collect::<BTreeMap<_,_>>();
    let codes = input.codes.iter().enumerate().map(|(i,c)| (c.as_str(),i)).collect::<BTreeMap<_,_>>();
    if daily.len()!=input.sessions.len() || dates.len()!=input.sessions.len() || codes.len()!=input.codes.len() {
        return Err("aer_audit_calendar");
    }
    let mark = |i: usize, j: usize| -> Result<SessionMark> {
        let quote = input.quotes.get(i).and_then(|row|row.get(j)).ok_or("aer_audit_session")?;
        match &input.session {
            Some(session) => session.marks.get(i).and_then(|row|row.get(j)).copied().ok_or("aer_audit_session"),
            None => Ok(SessionMark { eligible:true, valuation_open:quote.open, valuation_close:quote.close }),
        }
    };
    let mut checks = Checks { count:0,max:0.0 };
    let mut source = Checks { count:0,max:0.0 };
    let mut held = BTreeMap::<(usize,usize),i64>::new();
    let mut market = vec![0.0_f64;daily.len()];
    for row in holdings {
        identity(row,input,explicit)?;
        let i = *dates.get(text(row,"trade_date")?).ok_or("aer_audit_calendar")?;
        let j = *codes.get(text(row,"ts_code")?).ok_or("aer_audit_schema")?;
        let shares = integer(row,"shares")?;
        if shares <= 0 || held.insert((i,j),shares).is_some() { return Err("aer_audit_positions"); }
        let mark = mark(i,j)?.valuation_close.ok_or("aer_audit_session")?;
        let value = number(row,"market_value_cny")?;
        checks.close(shares as f64 * mark,value,1e-6)?;
        let nav = number(&daily[i],"nav_cny")?;
        if nav <= 0.0 { return Err("aer_audit_financial_mismatch"); }
        checks.close(value/nav,number(row,"weight")?,1e-12)?;
        market[i] += value;
    }
    let mut fills = BTreeMap::<(usize,usize),i64>::new();
    let mut notionals = vec![0.0_f64;daily.len()];
    let mut traded = vec![0.0_f64;daily.len()];
    let mut fees = vec![0.0_f64;daily.len()];
    let mut filled_count = 0usize;
    let event_dates: BTreeSet<_> = input.target_event_dates.iter().map(String::as_str).collect();
    let mut declared_by_day = vec![Vec::new(); daily.len()];
    for request in declared.into_iter().flatten() {
        let i = *dates.get(request.trade_date).ok_or("aer_audit_calendar")?;
        let j = *codes.get(request.ts_code).ok_or("aer_audit_execution")?;
        if matches!(request.quantity, 0 | i64::MIN)
            || request.limit_price.is_some_and(|price| formed || !price.is_finite() || price <= 0.0)
            || !input.targets.is_empty() && !i.checked_sub(input.execution_lag)
                .is_some_and(|day| event_dates.contains(input.sessions[day].as_str())) {
            return Err("aer_audit_requested_shares");
        }
        declared_by_day[i].push((j, request));
    }
    let mut requests = BTreeMap::new();
    let mut orders_by_day = vec![Vec::new();daily.len()];
    let mut previous_day = 0;
    for row in orders {
        identity(row,input,explicit)?;
        let i = *dates.get(text(row,"trade_date")?).ok_or("aer_audit_calendar")?;
        if explicit && i < previous_day { return Err("aer_audit_order_sequence"); }
        previous_day = i;
        orders_by_day[i].push(row);
        let j = *codes.get(text(row,"ts_code")?).ok_or("aer_audit_schema")?;
        let signal = i.checked_sub(input.execution_lag).map(|day| input.sessions[day].as_str())
            .filter(|day| event_dates.contains(day));
        if row.get("signal_date") != Some(&json!(signal)) || !explicit && signal.is_none() {
            return Err("aer_audit_execution");
        }
        let quantity = integer(row,"filled_shares")?;
        let requested = integer(row,"requested_shares")?;
        let fee = number(row,"commission_cny")?;
        let side = text(row,"side")?;
        let reason = text(row,"reason")?;
        if (quantity == 0 && matches!(reason,"filled"|"partial_cash_or_lot_constraint"))
            || (quantity == requested && reason != "filled")
            || (quantity != 0 && quantity != requested && reason != "partial_cash_or_lot_constraint") {
            return Err("aer_audit_execution");
        }
        if requested == 0 || side != (if requested > 0 { "buy" } else { "sell" })
            || (!explicit || formed) && requests.insert((i,j), requested).is_some() { return Err("aer_audit_execution"); }
        fees[i] += fee;
        if quantity == 0 {
            checks.close(fee, 0.0, 0.0)?;
            continue;
        }
        filled_count += 1;
        let mark = mark(i,j)?;
        if !mark.eligible { return Err("aer_audit_execution"); }
        let price = number(row,"execution_price")?;
        let actual_open = if input.opening_clock.legacy() { mark.valuation_open } else { input.quotes[i][j].open };
        checks.close(price,actual_open.ok_or("aer_audit_session")?,1e-6)?;
        let raw = input.quotes.get(i).and_then(|row|row.get(j)).ok_or("aer_audit_session")?;
        if input.opening_clock.legacy() && !raw.volume.is_some_and(|v|v.is_finite() && v > 0.0) || price <= 0.0 {
            return Err("aer_audit_execution");
        }
        let notional = quantity.unsigned_abs() as f64 * price;
        let expected_fee = execution_costs.charge(quantity, price);
        checks.close(fee,expected_fee,1e-6)?;
        let valid_buy_size = quantity % 100 == 0 || (!explicit || formed) && quantity % 100 == requested % 100;
        if (side=="buy" && (quantity <= 0 || !valid_buy_size || requested < quantity))
            || (side=="sell" && (quantity >= 0 || quantity < requested))
            || !matches!(side,"buy"|"sell") { return Err("aer_audit_execution"); }
        if let Some(previous) = raw.pre_close.filter(|v|v.is_finite() && *v > 0.0) {
            let ratio = price / previous;
            if (side == "buy" && ratio >= 1.099) || (side == "sell" && ratio <= 0.901) {
                return Err("aer_audit_execution");
            }
        }
        let filled = fills.entry((i,j)).or_default();
        *filled = filled.checked_add(quantity).ok_or("aer_audit_positions")?;
        notionals[i] += quantity as f64 * price;
        traded[i] += notional;
    }
    let split_by_id = input.split_events.iter().map(|event|(event.event_id.as_str(),event)).collect::<BTreeMap<_,_>>();
    let cash_by_id = input.dividends.iter().map(|event|(event.event_id.as_str(),event)).collect::<BTreeMap<_,_>>();
    if split_by_id.len()!=input.split_events.len() || cash_by_id.len()!=input.dividends.len() { return Err("aer_audit_source"); }
    let mut split_deltas = BTreeMap::<(usize,usize),i64>::new();
    let mut settled = vec![0.0_f64;daily.len()];
    let mut settled_before_open = vec![0.0_f64;daily.len()];
    let mut recognized = vec![0.0_f64;daily.len()];
    let mut paid = BTreeSet::new();
    let mut phases = BTreeSet::new();
    let mut actions_by_day = vec![Vec::new();daily.len()];
    for row in actions {
        identity(row,input,explicit)?;
        let phase = text(row,"phase")?;
        let id = text(row,"event_id")?;
        let i = *dates.get(text(row,"posting_session")?).ok_or("aer_audit_calendar")?;
        actions_by_day[i].push(row);
        let j = *codes.get(text(row,"ts_code")?).ok_or("aer_audit_schema")?;
        if phase == "split_pre_open" {
            let event = split_by_id.get(id).ok_or("aer_audit_source")?;
            if event.ts_code != input.codes[j] || event.effective_date != input.sessions[i]
                || !phases.insert((id,"split")) { return Err("aer_audit_source"); }
            let record = *dates.get(event.record_date.as_str()).ok_or("aer_audit_calendar")?;
            let quantity = *held.get(&(record,j)).unwrap_or(&0);
            let after = converted(quantity,&event.ratio,event.rounding)?;
            if integer(row,"shares_before")? != quantity || integer(row,"shares_after")? != after
                || integer(row,"shares_delta")? != after - quantity
                || integer(row,"entitled_shares")? != quantity || text(row,"trade_date")? != event.effective_date {
                return Err("aer_audit_source");
            }
            if explicit {
                let ratio = &row["split_ratio"];
                let valid = match &event.ratio {
                    ShareRatio::Integer(units) => ratio.as_i64() == Some(*units)
                        || ratio.as_str().is_some_and(|s| s == units.to_string() || s == format!("{units}.0")),
                    ShareRatio::Decimal(units) => ratio.as_str() == Some(units.as_str()),
                };
                if !valid { return Err("aer_audit_source"); }
                source.close(number(row,"cash_per_share")?,0.0,0.0)?;
                source.close(number(row,"entitlement_cny")?,0.0,0.0)?;
            }
            if split_deltas.insert((i,j),after-quantity).is_some() { return Err("aer_audit_source"); }
        } else {
            let event = cash_by_id.get(id).ok_or("aer_audit_source")?;
            if event.ts_code != input.codes[j] { return Err("aer_audit_source"); }
            let normalized_phase = match phase {
                "record_close" if event.record_date == input.sessions[i] => "record",
                "ex_receivable" if event.ex_date == input.sessions[i] => "ex",
                "pay_close" if event.pay_date == input.sessions[i] => "pay",
                "pay_close_non_session" if event.pay_date.as_str() < input.sessions[i].as_str()
                    && i > 0 && input.sessions[i-1].as_str() < event.pay_date.as_str() => "pay",
                _ => return Err("aer_audit_source"),
            };
            if !phases.insert((id,normalized_phase)) { return Err("aer_audit_source"); }
            let mut quantity = dates.get(event.record_date.as_str()).and_then(|&record| held.get(&(record,j))).copied().unwrap_or(0);
            if let Some(basis) = input.dividend_share_actions.get(id) {
                if basis.ts_code != event.ts_code || basis.record_date != event.record_date { return Err("aer_audit_source"); }
                quantity = converted(quantity,&basis.ratio,basis.rounding)?;
            }
            let amount = quantity as f64 * event.cash_per_share;
            if integer(row,"entitled_shares")? != quantity
                || text(row,"trade_date")? != if normalized_phase == "pay" { &event.pay_date } else { &input.sessions[i] } {
                return Err("aer_audit_source");
            }
            source.close(number(row,"cash_per_share")?,event.cash_per_share,0.0)?;
            source.close(number(row,"entitlement_cny")?,amount,1e-6)?;
            if matches!(phase,"pay_close"|"pay_close_non_session") {
                if !paid.insert(id) { return Err("aer_audit_source"); }
                settled[i] += amount;
                if phase == "pay_close_non_session" { settled_before_open[i] += amount; }
            } else if phase == "ex_receivable" {
                recognized[i] += amount;
            }
        }
    }
    for event in &input.split_events {
        if !phases.contains(&(event.event_id.as_str(),"split")) { return Err("aer_audit_source"); }
    }
    for event in &input.dividends {
        let recorded = phases.contains(&(event.event_id.as_str(),"record"));
        let recognized = dates.contains_key(event.ex_date.as_str());
        let payable = recognized && event.pay_date.as_str() <= input.sessions.last().ok_or("aer_audit_calendar")?.as_str();
        if recorded != dates.contains_key(event.record_date.as_str()) || phases.contains(&(event.event_id.as_str(),"ex")) != recognized
            || phases.contains(&(event.event_id.as_str(),"pay")) != payable { return Err("aer_audit_source"); }
    }
    if entitlements.len()!=input.dividends.len() { return Err("aer_audit_source"); }
    let mut entitlement_ids = BTreeSet::new();
    for row in entitlements {
        let id = text(row,"event_id")?;
        let event = cash_by_id.get(id).ok_or("aer_audit_source")?;
        if !entitlement_ids.insert(id) || text(row,"ts_code")? != event.ts_code
            || text(row,"record_date")? != event.record_date || text(row,"ex_date")? != event.ex_date
            || text(row,"pay_date")? != event.pay_date || text(row,"status")? != event.status
            || text(row,"action_type")? != event.action_type || row["paid"].as_bool() != Some(paid.contains(id))
            || row["recognized"].as_bool() != Some(dates.contains_key(event.ex_date.as_str())) {
            return Err("aer_audit_source");
        }
        source.close(number(row,"cash_per_share")?,event.cash_per_share,0.0)?;
        let j = *codes.get(event.ts_code.as_str()).ok_or("aer_audit_schema")?;
        let mut quantity = dates.get(event.record_date.as_str()).and_then(|&i| held.get(&(i,j))).copied().unwrap_or(0);
        if let Some(basis) = input.dividend_share_actions.get(id) { quantity = converted(quantity,&basis.ratio,basis.rounding)?; }
        if integer(row,"entitled_shares")? != quantity { return Err("aer_audit_source"); }
        source.close(number(row,"entitlement_cny")?,quantity as f64 * event.cash_per_share,1e-6)?;
    }
    let mut previous_nav = input.initial_cash;
    let mut previous_cash = input.initial_cash;
    let mut expected_receivable = 0.0;
    let mut previous = BTreeMap::<usize,i64>::new();
    let mut declared_audit = explicit.then(|| DeclaredOrdersAudit::new(input, execution_costs, formed));
    for (i,row) in daily.iter().enumerate() {
        identity(row,input,explicit)?;
        if text(row,"trade_date")? != input.sessions[i] { return Err("aer_audit_calendar"); }
        let nav = number(row,"nav_cny")?;
        let cash = number(row,"cash_cny")?;
        let receivable = number(row,"receivable_cny")?;
        let mut step_cash = previous_cash;
        let mut step_receivable = expected_receivable;
        let mut step_open_cash = None;
        let mut last_phase = 0;
        let mut last_close = None;
        for action in &actions_by_day[i] {
            let phase = text(action,"phase")?;
            let rank = match phase {
                "split_pre_open" => 0, "pay_close_non_session" => 1, "ex_receivable" => 2,
                "record_close" | "pay_close" => 3, _ => return Err("aer_audit_source"),
            };
            if rank < last_phase { return Err("aer_audit_source"); }
            last_phase = rank;
            if rank == 3 {
                if step_open_cash.is_none() {
                    step_open_cash = Some(step_cash);
                    for order in &orders_by_day[i] {
                        let quantity = integer(order,"filled_shares")?;
                        if quantity != 0 { step_cash -= quantity as f64 * number(order,"execution_price")? + number(order,"commission_cny")?; }
                        checks.close(step_cash,number(order,"cash_after")?,1e-6)?;
                    }
                }
                let event = cash_by_id.get(text(action,"event_id")?).ok_or("aer_audit_source")?;
                let current = (&event.record_date,&event.event_id);
                if last_close.is_some_and(|previous| previous > current) { return Err("aer_audit_source"); }
                last_close = Some(current);
            }
            action_balances(action,&mut step_cash,&mut step_receivable,&mut checks)?;
        }
        if step_open_cash.is_none() {
            step_open_cash = Some(step_cash);
            for order in &orders_by_day[i] {
                let quantity = integer(order,"filled_shares")?;
                if quantity != 0 { step_cash -= quantity as f64 * number(order,"execution_price")? + number(order,"commission_cny")?; }
                checks.close(step_cash,number(order,"cash_after")?,1e-6)?;
            }
        }
        checks.close(step_cash,cash,1e-6)?;
        checks.close(step_receivable,receivable,1e-6)?;
        let mut open_nav = previous_cash + expected_receivable + recognized[i];
        for (&j, &shares) in &previous {
            let shares = shares.checked_add(*split_deltas.get(&(i,j)).unwrap_or(&0)).ok_or("aer_audit_positions")?;
            if shares > 0 {
                let price = if input.opening_clock.legacy() { mark(i,j)?.valuation_open } else { input.quotes[i][j].pre_close };
                open_nav += shares as f64 * price.ok_or("aer_audit_session")?;
            }
        }
        if open_nav <= 0.0 { return Err("aer_audit_financial_mismatch"); }
        checks.close(open_nav,number(row,"open_nav_cny")?,1e-6)?;
        checks.close(previous_cash + settled_before_open[i],number(row,"cash_available_at_open_cny")?,1e-6)?;
        let current = held.range((i,0)..=(i,usize::MAX)).map(|((_,j),q)|(*j,*q)).collect::<BTreeMap<_,_>>();
        if let Some(audit) = &mut declared_audit {
            let mut opening = previous.clone();
            for (&(_, j), &change) in split_deltas.range((i, 0)..=(i, usize::MAX)) {
                if let Some(shares) = opening.get_mut(&j) {
                    *shares = shares.checked_add(change).ok_or("aer_audit_positions")?;
                    if *shares == 0 { opening.remove(&j); }
                } else if change != 0 {
                    return Err("aer_audit_positions");
                }
            }
            let independently_held = audit.day(input, i, &declared_by_day[i], &orders_by_day[i], opening,
                step_open_cash.ok_or("aer_audit_source")?, &mut checks)?;
            if independently_held != current { return Err("aer_audit_positions"); }
        }
        expected_receivable += recognized[i] - settled[i];
        checks.close(receivable,expected_receivable,1e-6)?;
        if nav <= 0.0 || cash < -1e-6 || previous_nav <= 0.0 { return Err("aer_audit_financial_mismatch"); }
        checks.close(market[i]+cash+receivable,nav,1e-6)?;
        checks.close(nav/previous_nav-1.0,number(row,"daily_return")?,1e-12)?;
        let expected_cash = previous_cash-notionals[i]-fees[i]+settled[i];
        checks.close(expected_cash,cash,1e-6)?;
        checks.close(nav/input.initial_cash,number(row,"nav")?,1e-12)?;
        checks.close(cash/nav,number(row,"cash_weight")?,1e-12)?;
        checks.close(fees[i],number(row,"commission_cny")?,1e-6)?;
        checks.close(traded[i]/open_nav,number(row,"turnover")?,1e-12)?;
        checks.close(current.len() as f64,integer(row,"position_count")? as f64,0.0)?;
        let formation = i.checked_sub(input.execution_lag).filter(|&day| event_dates.contains(input.sessions[day].as_str()));
        for j in 0..input.codes.len() {
            let before = *previous.get(&j).unwrap_or(&0);
            let after = *current.get(&j).unwrap_or(&0);
            let fill = *fills.get(&(i,j)).unwrap_or(&0);
            let split = *split_deltas.get(&(i,j)).unwrap_or(&0);
            let opening = before.checked_add(split).ok_or("aer_audit_positions")?;
            if opening.checked_add(fill) != Some(after) { return Err("aer_audit_positions"); }
            if let Some(day) = formation.filter(|_| !explicit || formed) {
                let weight = *input.targets.get(day).and_then(|row| row.get(j)).ok_or("aer_audit_source")?;
                let execution = mark(i,j)?;
                let price = if input.opening_clock.legacy() { execution.valuation_open } else { input.quotes[i][j].pre_close };
                let desired = if !input.opening_clock.legacy() && !execution.eligible { opening } else if weight <= 1e-12 { 0 } else if let Some(price) = price.filter(|v| v.is_finite() && *v > 0.0) {
                    // Order sizing uses the published opening NAV. Its independent
                    // reconciliation above has already bounded its rounding error.
                    let lots = (number(row,"open_nav_cny")? * weight / price / 100.0).floor();
                    if !lots.is_finite() || lots < 0.0 || lots >= (i64::MAX / 100) as f64 { return Err("aer_audit_execution"); }
                    lots as i64 * 100
                } else { opening };
                let requested = *requests.get(&(i,j)).unwrap_or(&0);
                if desired.checked_sub(opening) != Some(requested) { return Err("aer_audit_requested_shares"); }
                if !explicit && fill < 0 {
                    let expected = if requested == -opening { requested } else { requested / 100 * 100 };
                    if fill != expected { return Err("aer_audit_execution"); }
                }
            }
        }
        previous = current;
        previous_nav = nav;
        previous_cash = if explicit { step_cash } else { expected_cash };
    }
    if explicit {
        return Ok(json!({"schema":"qr-etf-orders-ledger-audit-v1","status":"passed", "sessions":daily.len(),
            "submitted_orders":orders.len(), "filled_orders":filled_count,
            "account_checks":checks.count,"max_account_residual":checks.max,
            "source_checks":source.count,"max_source_residual":source.max,
            "scope":"frozen ETF orders, sequence and opening execution, opening and closing balances, fees, holdings, splits and dividend accruals and settlements"}));
    }
    Ok(json!({"schema":"qr-aer-ledger-audit-v1","status":"passed", "sessions":daily.len(),
        "filled_orders":filled_count,"account_checks":checks.count,"max_account_residual":checks.max,
        "source_checks":source.count,"max_source_residual":source.max,
        "scope":"persisted ETF opening and closing balances, order clock and requested shares, fill fees, holdings, splits and dividend accruals and settlements",
        "limitations":["does not independently re-form signals","does not audit capacity or stress",
            "does not certify deferral reasons or priority and cash allocation between competing orders",
            "not qualification or an attestation"]}))
}
