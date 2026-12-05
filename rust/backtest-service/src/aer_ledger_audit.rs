//! Independent ledger audit of persisted ETF Parquet output.
//!
//! It reconstructs cash, marks, fees, shares and issuer-event effects from
//! the verified market input. Signal independence, capacity, qualification,
//! advisory stress and a service attestation are outside this component.

use crate::{etf_account::{Input, Rounding, SessionMark, ShareRatio}, wire};
use bytes::Bytes;
use chrono::{DateTime, Utc};
use parquet::{file::reader::{FileReader, SerializedFileReader}, record::Field};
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

fn identity(row: &Value, input: &Input) -> Result<()> {
    let window = match input.cost_bps {
        5 => "full_cost5", 8 => "full_cost8", 13 => "full_cost13", 20 => "full_cost20",
        _ => return Err("aer_audit_execution"),
    };
    if text(row,"item_id")? != input.item_id || integer(row,"cost_bps")? != i64::from(input.cost_bps)
        || text(row,"window_id")? != window { return Err("aer_audit_execution"); }
    Ok(())
}

pub(crate) fn table(root: &Path, references: &Value, name: &str) -> Result<Vec<Value>> {
    let reference = &references[name];
    let digest = reference["sha256"].as_str().filter(|s| wire::digest(s)).ok_or("aer_audit_reference")?;
    let size = reference["bytes"].as_u64().ok_or("aer_audit_reference")?;
    let bytes = fs::read(root.join(format!("{name}.parquet"))).map_err(|_| "aer_audit_read")?;
    if bytes.len() as u64 != size || wire::sha256(&bytes) != digest { return Err("aer_audit_reference"); }
    let reader = SerializedFileReader::new(Bytes::from(bytes)).map_err(|_| "aer_audit_parquet")?;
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
            let (whole, fractional) = value.split_once('.').ok_or("aer_audit_ratio")?;
            if whole.is_empty() || fractional.is_empty() || !whole.bytes().chain(fractional.bytes()).all(|c| c.is_ascii_digit()) {
                return Err("aer_audit_ratio");
            }
            let digits = format!("{whole}{fractional}").parse::<i128>().map_err(|_| "aer_audit_ratio")?;
            let denominator = 10_i128.checked_pow(fractional.len() as u32).ok_or("aer_audit_ratio")?;
            if digits <= 0 || digits == denominator || rounding.is_none() { return Err("aer_audit_ratio"); }
            (digits,denominator)
        }
        _ => return Err("aer_audit_ratio"),
    };
    let product = i128::from(shares).checked_mul(numerator).ok_or("aer_audit_ratio")?;
    let result = match rounding {
        Some(Rounding::CeilingInteger | Rounding::CeilingIntegerAfterDecimalMultiplication) =>
            product.checked_add(denominator - 1).ok_or("aer_audit_ratio")? / denominator,
        _ => product / denominator,
    };
    i64::try_from(result).map_err(|_| "aer_audit_ratio")
}

/// Audit five SHA-bound Parquet tables against the input market and events.
pub fn audit(input: &Input, root: &Path, references: &Value) -> Result<Value> {
    let daily = table(root,references,"daily_equity")?;
    let orders = table(root,references,"order_ledger")?;
    let holdings = table(root,references,"holding_ledger")?;
    let actions = table(root,references,"corporate_action_ledger")?;
    let entitlements = table(root,references,"dividend_entitlements")?;
    audit_rows(input, &daily, &orders, &holdings, &actions, &entitlements)
}

pub(super) fn audit_rows(input: &Input, daily: &[Value], orders: &[Value], holdings: &[Value],
    actions: &[Value], entitlements: &[Value]) -> Result<Value> {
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
        identity(row,input)?;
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
    let mut requests = BTreeMap::new();
    let mut orders_by_day = vec![Vec::new();daily.len()];
    for row in orders {
        identity(row,input)?;
        let i = *dates.get(text(row,"trade_date")?).ok_or("aer_audit_calendar")?;
        orders_by_day[i].push(row);
        let j = *codes.get(text(row,"ts_code")?).ok_or("aer_audit_schema")?;
        let signal = *dates.get(text(row,"signal_date")?).ok_or("aer_audit_calendar")?;
        if i.checked_sub(input.execution_lag) != Some(signal) || !event_dates.contains(input.sessions[signal].as_str()) {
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
        if requested == 0 || side != if requested > 0 { "buy" } else { "sell" }
            || requests.insert((i,j), requested).is_some() { return Err("aer_audit_execution"); }
        fees[i] += fee;
        if quantity == 0 {
            checks.close(fee, 0.0, 0.0)?;
            continue;
        }
        filled_count += 1;
        let mark = mark(i,j)?;
        if !mark.eligible { return Err("aer_audit_execution"); }
        let price = number(row,"execution_price")?;
        checks.close(price,mark.valuation_open.ok_or("aer_audit_session")?,1e-6)?;
        let raw = input.quotes.get(i).and_then(|row|row.get(j)).ok_or("aer_audit_session")?;
        if !raw.volume.is_some_and(|v|v.is_finite() && v > 0.0) || price <= 0.0 {
            return Err("aer_audit_execution");
        }
        let notional = quantity.unsigned_abs() as f64 * price;
        let expected_fee = (notional * 0.0003).max(5.0) + notional * (f64::from(input.cost_bps)-3.0)/10_000.0;
        checks.close(fee,expected_fee,1e-6)?;
        if (side=="buy" && (quantity <= 0 || quantity % 100 != 0 || requested < quantity))
            || (side=="sell" && (quantity >= 0 || quantity != requested))
            || !matches!(side,"buy"|"sell") { return Err("aer_audit_execution"); }
        if let Some(previous) = raw.pre_close.filter(|v|v.is_finite() && *v > 0.0) {
            let ratio = price / previous;
            if (side == "buy" && ratio >= 1.099) || (side == "sell" && ratio <= 0.901) {
                return Err("aer_audit_execution");
            }
        }
        *fills.entry((i,j)).or_default() += quantity;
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
        identity(row,input)?;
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
    for (i,row) in daily.iter().enumerate() {
        identity(row,input)?;
        if text(row,"trade_date")? != input.sessions[i] { return Err("aer_audit_calendar"); }
        let nav = number(row,"nav_cny")?;
        let cash = number(row,"cash_cny")?;
        let receivable = number(row,"receivable_cny")?;
        let mut step_cash = previous_cash;
        let mut step_receivable = expected_receivable;
        let mut close_started = false;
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
                if !close_started {
                    for order in &orders_by_day[i] {
                        let quantity = integer(order,"filled_shares")?;
                        if quantity != 0 { step_cash -= quantity as f64 * number(order,"execution_price")? + number(order,"commission_cny")?; }
                        checks.close(step_cash,number(order,"cash_after")?,1e-6)?;
                    }
                    close_started = true;
                }
                let event = cash_by_id.get(text(action,"event_id")?).ok_or("aer_audit_source")?;
                let current = (&event.record_date,&event.event_id);
                if last_close.is_some_and(|previous| previous > current) { return Err("aer_audit_source"); }
                last_close = Some(current);
            }
            action_balances(action,&mut step_cash,&mut step_receivable,&mut checks)?;
        }
        if !close_started {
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
            open_nav += shares as f64 * mark(i,j)?.valuation_open.ok_or("aer_audit_session")?;
        }
        if open_nav <= 0.0 { return Err("aer_audit_financial_mismatch"); }
        checks.close(open_nav,number(row,"open_nav_cny")?,1e-6)?;
        checks.close(previous_cash + settled_before_open[i],number(row,"cash_available_at_open_cny")?,1e-6)?;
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
        let current = held.range((i,0)..=(i,usize::MAX)).map(|((_,j),q)|(*j,*q)).collect::<BTreeMap<_,_>>();
        checks.close(current.len() as f64,integer(row,"position_count")? as f64,0.0)?;
        let formation = i.checked_sub(input.execution_lag).filter(|&day| event_dates.contains(input.sessions[day].as_str()));
        for j in 0..input.codes.len() {
            let before = *previous.get(&j).unwrap_or(&0);
            let after = *current.get(&j).unwrap_or(&0);
            let fill = *fills.get(&(i,j)).unwrap_or(&0);
            let split = *split_deltas.get(&(i,j)).unwrap_or(&0);
            let opening = before.checked_add(split).ok_or("aer_audit_positions")?;
            if opening.checked_add(fill) != Some(after) { return Err("aer_audit_positions"); }
            if let Some(day) = formation {
                let weight = *input.targets.get(day).and_then(|row| row.get(j)).ok_or("aer_audit_source")?;
                let desired = if weight <= 1e-12 { 0 } else if let Some(price) = mark(i,j)?.valuation_open.filter(|v| v.is_finite() && *v > 0.0) {
                    // Order sizing uses the published opening NAV. Its independent
                    // reconciliation above has already bounded its rounding error.
                    let lots = (number(row,"open_nav_cny")? * weight / price / 100.0).floor();
                    if !lots.is_finite() || lots < 0.0 || lots >= (i64::MAX / 100) as f64 { return Err("aer_audit_execution"); }
                    lots as i64 * 100
                } else { opening };
                if desired.checked_sub(opening) != Some(*requests.get(&(i,j)).unwrap_or(&0)) { return Err("aer_audit_requested_shares"); }
            }
        }
        previous = current;
        previous_nav = nav;
        previous_cash = expected_cash;
    }
    Ok(json!({"schema":"qr-aer-ledger-audit-v1","status":"passed", "sessions":daily.len(),
        "filled_orders":filled_count,"account_checks":checks.count,"max_account_residual":checks.max,
        "source_checks":source.count,"max_source_residual":source.max,
        "scope":"persisted ETF opening and closing balances, order clock and requested shares, fill fees, holdings, splits and dividend accruals and settlements",
        "limitations":["does not independently re-form signals","does not audit capacity or stress",
            "does not certify deferral reasons or priority and cash allocation between competing orders",
            "not qualification or an attestation"]}))
}
