//! Independent reconciliation of a native TREND62 engineering account.
//!
//! This verifier reloads the frozen market, calendar and events by their actual
//! pinned bytes. It does not run the decision provider or account executor and
//! cannot by itself establish a service signature or production admission.
use crate::{error::{Error, Result}, trend_signal_source::{self, SourceProjection, SourceQuote}};
use serde_json::{json, Value};
use std::{collections::{BTreeMap, BTreeSet}, path::Path};

fn bad() -> Error { Error::bad("trend_native_independent_audit_failed") }
fn rows<'a>(value: &'a Value, name: &str) -> Result<&'a Vec<Value>> {
    value.get(name).and_then(Value::as_array).ok_or_else(bad)
}
fn text<'a>(value: &'a Value, name: &str) -> Result<&'a str> {
    value.get(name).and_then(Value::as_str).filter(|s| !s.is_empty()).ok_or_else(bad)
}
fn number(value: &Value, name: &str) -> Result<f64> {
    value.get(name).and_then(Value::as_f64).filter(|v| v.is_finite()).ok_or_else(bad)
}
fn integer(value: &Value, name: &str) -> Result<i64> {
    value.get(name).and_then(Value::as_i64).ok_or_else(bad)
}
fn boolean(value: &Value, name: &str) -> Result<bool> {
    value.get(name).and_then(Value::as_bool).ok_or_else(bad)
}
fn close(actual: f64, expected: f64, tolerance: f64) -> Result<f64> {
    let diff = (actual-expected).abs();
    if !diff.is_finite() || diff > tolerance { Err(bad()) } else { Ok(diff) }
}
fn checked(left: i64, right: i64) -> Result<i64> { left.checked_add(right).ok_or_else(bad) }
fn by_date<'a>(data: &'a [Value]) -> Result<BTreeMap<&'a str, Vec<&'a Value>>> {
    let mut groups = BTreeMap::<&str, Vec<&Value>>::new();
    for row in data { groups.entry(text(row, "trade_date")?).or_default().push(row); }
    Ok(groups)
}

// Reconstruct a source-defined split with exact integer rational arithmetic,
// independently of the replay engine's Decimal-compatible implementation.
fn rational_units(quantity: i64, raw: &str, rounding: &str) -> Result<i64> {
    if quantity < 0 { return Err(bad()); }
    let (whole, fractional) = raw.split_once('.').unwrap_or((raw, ""));
    if whole.is_empty() || !whole.bytes().all(|x| x.is_ascii_digit())
        || !fractional.bytes().all(|x| x.is_ascii_digit()) || fractional.len() > 18 {
        return Err(Error::bad("unsupported_trend_audit_split_ratio"));
    }
    let numerator: i128 = format!("{whole}{fractional}").parse().map_err(|_| bad())?;
    let divisor = 10_i128.checked_pow(fractional.len() as u32).ok_or_else(bad)?;
    if numerator <= 0 { return Err(bad()); }
    let product = i128::from(quantity).checked_mul(numerator).ok_or_else(bad)?;
    let (whole, remainder) = (product / divisor, product % divisor);
    let rounded = match rounding {
        "floor" | "floor_integer" => whole,
        "ceil" | "ceiling_integer" | "ceiling_integer_after_decimal_multiplication" =>
            whole + i128::from(remainder != 0),
        "exact_integer" if remainder == 0 => whole,
        _ => return Err(Error::bad("unsupported_trend_audit_split_rounding")),
    };
    rounded.try_into().map_err(|_| bad())
}
fn split_units(quantity: i64, event: &Value) -> Result<i64> {
    let raw=match event.get("share_ratio").ok_or_else(bad)? {
        Value::String(s)=>s.clone(), Value::Number(n)=>n.to_string(), _=>return Err(bad()),
    };
    rational_units(quantity,&raw,text(event,"rounding")?)
}
fn split_ratio(event: &Value) -> Result<f64> {
    match event.get("share_ratio").ok_or_else(bad)? {
        Value::Number(n)=>n.as_f64().ok_or_else(bad),
        Value::String(s)=>s.parse::<f64>().map_err(|_| bad()),
        _=>Err(bad()),
    }.and_then(|ratio| if ratio.is_finite() && ratio>0.0 {Ok(ratio)} else {Err(bad())})
}

#[cfg(test)]
mod rational_tests {
    use super::{rational_units,split_units,split_ratio};
    use serde_json::json;
    #[test]
    fn dividend_share_basis_uses_exact_rounding() {
        assert_eq!(rational_units(3,"2.5","ceiling_integer").unwrap(),8);
        assert_eq!(rational_units(3,"2.5","floor_integer").unwrap(),7);
        assert!(rational_units(3,"2.5","exact_integer").is_err());
        let split=json!({"share_ratio":"3","rounding":"exact_integer"});
        assert_eq!(split_units(100,&split).unwrap(),300);
        assert_eq!(split_ratio(&split).unwrap(),3.0);
    }
}

fn quantity(holdings: &BTreeMap<String, i64>, symbol: &str) -> i64 {
    holdings.get(symbol).copied().unwrap_or(0)
}
fn set_quantity(holdings: &mut BTreeMap<String, i64>, symbol: &str, value: i64) -> Result<()> {
    if value < 0 { return Err(bad()); }
    if value == 0 { holdings.remove(symbol); } else { holdings.insert(symbol.to_owned(), value); }
    Ok(())
}

// Read only fields available at the opening observation. The daily bar's
// high, low, close and volume are deliberately absent from this check.
fn observed_rejection(q: &super::Quote, buy: bool, price: f64) -> Option<&'static str> {
    let tolerance = 1e-9;
    if q.opening_halt == Some(true) || q.full_session_halt == Some(true) {
        return Some("known_opening_halt");
    }
    match q.observed_open {
        Some(observed) if observed.is_finite() && observed > 0.0 && (observed-q.open).abs() <= tolerance => (),
        _ => return Some("observed_open_missing_or_mismatch"),
    }
    let (lower, upper) = match (q.down_limit, q.up_limit) {
        (Some(lo), Some(hi)) if lo.is_finite() && lo > 0.0 && hi.is_finite() && hi > lo => (lo, hi),
        _ => return Some("opening_price_band_missing_or_invalid"),
    };
    if q.open < lower-tolerance || q.open > upper+tolerance {
        return Some("observed_open_outside_price_band");
    }
    if !q.pre_close.is_finite() || q.pre_close <= 0.0 {
        return Some("opening_reference_price_missing_or_invalid");
    }
    if (q.open/q.pre_close-1.0).abs() >= 0.095 {
        return Some("opening_gap_risk_guard");
    }
    if (buy && q.open >= upper-tolerance) || (!buy && q.open <= lower+tolerance) {
        return Some("opening_price_at_directional_limit");
    }
    if price < lower-tolerance || price > upper+tolerance {
        return Some("opening_model_price_outside_band");
    }
    None
}

fn quote(source: &SourceProjection, observed: Option<&super::Input>, day: &str, symbol: &str) -> Result<SourceQuote> {
    if let Some(input) = observed {
        let q = input.quotes.get(day).and_then(|rows| rows.get(symbol)).ok_or_else(bad)?;
        return Ok(SourceQuote { open:q.open, close:q.close, high:q.high, low:q.low, pre_close:q.pre_close,
            volume:q.volume, valuation_only:q.valuation_only, up_limit:q.up_limit, down_limit:q.down_limit });
    }
    source.quotes.get(day).and_then(|rows| rows.get(symbol)).cloned().ok_or_else(bad)
}

/// This is deliberately not an admission or attestation interface. The
/// returned audit is about the supplied native engineering account only.
pub fn audit_frozen(book: &Value, quotes_path: &Path, events_path: &Path, runtime_path: &Path,
                    cohort: &str, scenario: &str) -> Result<Value> {
    let source = trend_signal_source::load(quotes_path, events_path, runtime_path, cohort)?;
    check(book, &source, cohort, scenario)
}

/// Used by the matrix auditor after it has loaded and SHA-verified its one
/// common source projection. The public boundary remains `audit_frozen`.
pub(crate) fn audit_verified_source(book: &Value, source: &SourceProjection,
                                    cohort: &str, scenario: &str) -> Result<Value> {
    check(book, source, cohort, scenario)
}

#[cfg(test)]
pub(crate) fn audit_synthetic(book: &Value, source: &SourceProjection, scenario: &str) -> Result<Value> {
    check(book, source, "synthetic", scenario)
}

fn check(book: &Value, source: &SourceProjection, cohort: &str, scenario: &str) -> Result<Value> {
    check_contract(book, source, cohort, scenario, None)
}

pub(super) fn audit_observed(book: &Value, source: &SourceProjection, input: &super::Input,
    cohort: &str, scenario: &str) -> Result<Value> {
    check_contract(book, source, cohort, scenario, Some(input))
}

fn check_contract(book: &Value, source: &SourceProjection, cohort: &str, scenario: &str,
    observed: Option<&super::Input>) -> Result<Value> {
    let (delay, cost) = match scenario {
        "normal" => (1usize, 1.0), "cost" => (1, 2.0), "delay" => (2, 1.0),
        _ => return Err(Error::bad("unsupported_trend_audit_scenario")),
    };
    let sessions = &source.sessions;
    if sessions.len() < 2 || !sessions.windows(2).all(|w| w[0] < w[1]) { return Err(bad()); }
    let indices: BTreeMap<_, _> = sessions.iter().enumerate().map(|(i, d)| (d.as_str(), i)).collect();
    let [contract] = rows(book, "execution_contract")?.as_slice() else { return Err(bad()); };
    let bps = if let Some(input) = observed { input.slippage_bps } else { cost * 5.0 };
    if contract.as_object().is_none_or(|v| v.len() != if observed.is_some() { 6 } else { 4 })
        || observed.is_some() && (contract["opening_guard"] != "service_supplied"
            || contract["slippage_bps"].as_u64() != Some(bps as u64))
        || integer(contract, "delay")? != delay as i64 || number(contract, "cost")? != cost
        || number(contract, "initial_cash")? != 100_000.0
        || text(contract, "engine_version")? != if observed.is_some_and(|v|v.opening_buy_allocation.is_some()) {
            "trend_cash_share_v2_proportional_lots_after_sales"
        } else { "trend_cash_share_v2_decimal" } { return Err(bad()); }
    let daily = rows(book, "daily_account")?;
    let equity = rows(book, "daily_equity")?;
    let decisions = rows(book, "decisions")?;
    if daily.len() != sessions.len() || equity.len() != sessions.len()
        || decisions.len() != sessions.len()-1 { return Err(bad()); }
    let mut fills = by_date(rows(book, "fills")?)?;
    let mut positions = by_date(rows(book, "positions")?)?;
    let mut actions = by_date(rows(book, "corporate_actions")?)?;
    // Decision JSON is parsed per row, so its symbol keys must not be retained
    // as references after the decoded value is dropped.
    let mut targets = BTreeMap::<(String, String), f64>::new();
    for target in rows(book, "native_targets")? {
        let day = text(target, "formation_date")?;
        let name = text(target, "ts_code")?;
        let weight = number(target, "target_weight")?;
        if weight < 0.0 || targets.insert((day.to_owned(), name.to_owned()), weight).is_some() { return Err(bad()); }
    }
    let mut requested = BTreeMap::<(&str, String, String), i64>::new();
    let mut total_commission = 0.0;
    let mut total_slippage = 0.0;
    let mut portfolios = BTreeMap::<&str, Value>::new();
    for (i, row) in decisions.iter().enumerate() {
        let day = text(row, "formation_date")?;
        if day != sessions[i] || boolean(row, "execution_in_window")? != (i+delay < sessions.len()) {
            return Err(bad());
        }
        let portfolio: Value = serde_json::from_str(text(row, "portfolio_json")?).map_err(|_| bad())?;
        let result: Value = serde_json::from_str(text(row, "result_json")?).map_err(|_| bad())?;
        let target = result.get("target_portfolio").and_then(|v| v.get("target_positions"))
            .and_then(Value::as_object).ok_or_else(bad)?;
        let mut gross = 0.0;
        for (symbol, item) in target {
            let weight = item.get("target_weight").or_else(|| item.get("weight"))
                .and_then(Value::as_f64).filter(|x| x.is_finite() && *x >= 0.0).ok_or_else(bad)?;
            if targets.remove(&(day.to_owned(), symbol.clone())).map(f64::to_bits) != Some(weight.to_bits()) {
                return Err(bad());
            }
            gross += weight;
        }
        if gross > 1.0+1e-8 { return Err(bad()); }
        let mut unique = BTreeSet::new();
        for order in result.get("orders").and_then(Value::as_array).ok_or_else(bad)? {
            let symbol = text(order, "symbol")?;
            let action = text(order, "action")?;
            let shares = integer(order, "shares")?;
            if !matches!(action, "buy" | "sell") || shares <= 0 || !unique.insert((symbol, action)) {
                return Err(bad());
            }
            if i+delay < sessions.len() &&
                requested.insert((day, symbol.to_owned(), action.to_owned()), shares).is_some() {
                return Err(bad());
            }
        }
        portfolios.insert(day, portfolio);
    }
    if !targets.is_empty() { return Err(bad()); }

    let events = source.events.as_array().ok_or_else(bad)?;
    let mut holdings = BTreeMap::<String, i64>::new();
    let mut costs = BTreeMap::<String, f64>::new();
    let mut entries = BTreeMap::<String, String>::new();
    let mut history = BTreeMap::<String, BTreeMap<String, i64>>::new();
    let mut due = vec![0.0; events.len()];
    let mut dividend_terms = BTreeSet::new();
    let missing_session = |date: &str| sessions[0].as_str() <= date
        && date <= sessions.last().unwrap().as_str() && !indices.contains_key(date);
    let mut splits = BTreeSet::new();
    for event in events {
        let symbol = text(event,"symbol")?;
        let ex = text(event,"ex_date")?;
        if missing_session(ex) { return Err(bad()); }
        match text(event,"kind")? {
            "cash_dividend" => {
                let record = text(event,"record_date")?;
                if missing_session(record) || !dividend_terms.insert((symbol, record, ex, text(event,"pay_date")?,
                    number(event,"cash_per_share")?.to_bits())) { return Err(bad()); }
            }
            "split" if splits.insert((symbol,ex)) => {}
            _ => return Err(bad()),
        }
    }
    let (mut cash, mut worst, mut previous_nav) = (100_000.0, 0.0_f64, None::<f64>);
    let (mut fill_count, mut action_count) = (0usize, 0usize);
    for (i, day) in sessions.iter().enumerate() {
        let before = holdings.clone();
        let start_cash = cash;
        let mut adjustments = BTreeMap::<String, i64>::new();
        let mut expected_actions = Vec::new();
        let mut settlement = 0.0;
        for (event_id, event) in events.iter().enumerate() {
            let kind = text(event, "kind")?;
            let symbol = text(event, "symbol")?;
            let ex = text(event, "ex_date")?;
            if kind == "split" && ex == day && i != 0 {
                let old = quantity(&holdings, symbol);
                let new = split_units(old, event)?;
                let delta = new-old;
                if adjustments.insert(symbol.to_owned(), delta).is_some() { return Err(bad()); }
                set_quantity(&mut holdings, symbol, new)?;
                if old != 0 {
                    let ratio = split_ratio(event)?;
                    *costs.get_mut(symbol).ok_or_else(bad)? /= ratio;
                    if new == 0 { costs.remove(symbol); entries.remove(symbol); }
                }
                expected_actions.push(json!({"trade_date":day,"ts_code":symbol,"kind":"split",
                    "quantity_before":old,"quantity_after":new,"position_adjustment":delta,
                    "share_ratio":split_ratio(event)?,"rounding":text(event,"rounding")?,
                    "cash_paid":0.0,"receivable_delta":0.0}));
            } else if kind == "cash_dividend" {
                let record = text(event, "record_date")?;
                let pay = text(event, "pay_date")?;
                if !(record < ex && ex <= pay) { return Err(bad()); }
                if ex == day {
                    let mut recorded = history.get(record).map_or(0, |h| quantity(h, symbol));
                    if let Some(basis)=event.get("entitlement_basis").filter(|v| !v.is_null()) {
                        if basis["status"]!="confirmed" || basis["effective_date"]!=ex { return Err(bad()); }
                        let ratio=basis.get("ratio").ok_or_else(bad)?;
                        let raw=match ratio {Value::String(s)=>s.clone(),Value::Number(n)=>n.to_string(),_=>return Err(bad())};
                        recorded=rational_units(recorded,&raw,text(basis,"rounding")?)?;
                    }
                    let amount = recorded as f64 * number(event, "cash_per_share")?;
                    due[event_id] = amount;
                    expected_actions.push(json!({"trade_date":day,"ts_code":symbol,"kind":"dividend_ex",
                        "quantity_before":0,"quantity_after":0,"position_adjustment":0,"share_ratio":1.0,
                        "rounding":"none","cash_paid":0.0,"receivable_delta":amount}));
                }
                if pay == day || (i > 0 && sessions[i-1].as_str() < pay && pay < day.as_str()) {
                    let amount = due[event_id];
                    cash += amount;
                    settlement += amount;
                    expected_actions.push(json!({"trade_date":day,"ts_code":symbol,"kind":"dividend_pay",
                        "quantity_before":0,"quantity_after":0,"position_adjustment":0,"share_ratio":1.0,
                        "rounding":"none","cash_paid":amount,"receivable_delta":-amount}));
                }
            } else if kind != "split" { return Err(Error::bad("unsupported_trend_audit_event")); }
        }
        let day_actions = actions.remove(day.as_str()).unwrap_or_default();
        if day_actions.len() != expected_actions.len() { return Err(Error::bad("trend_audit_actions_count_mismatch")); }
        for (actual, expected) in day_actions.iter().zip(&expected_actions) {
            if *actual != expected { return Err(Error::bad("trend_audit_actions_mismatch")); }
        }
        action_count += day_actions.len();
        let mut filled = BTreeMap::<String, i64>::new();
        let (mut signed_notional, mut fees) = (0.0, 0.0);
        let day_fills = fills.remove(day.as_str()).unwrap_or_default();
        let mut prior_order: Option<(bool, &str)> = None;
        let mut proportional: Option<BTreeMap<String,i64>> = None;
        for (j, fill) in day_fills.iter().enumerate() {
            let formation = text(fill, "formation_date")?;
            let symbol = text(fill, "ts_code")?;
            let side = text(fill, "side")?;
            let buy = match side { "buy" => true, "sell" => false, _ => return Err(bad()) };
            if indices.get(formation).map(|x| x+delay) != Some(i)
                || text(fill, "order_id")? != format!("{day}-{j}")
                || prior_order.is_some_and(|p| p > (buy, symbol)) { return Err(bad()); }
            prior_order = Some((buy, symbol));
            if let Some(input) = observed.filter(|v|v.opening_buy_allocation.is_some() && buy && proportional.is_none()) {
                let mut basket=Vec::new();
                // Rebuild the auction basket from the frozen decisions before removing its first buy.
                for ((fd, name, side), shares) in requested.range((formation,String::new(),String::new())..) {
                    if *fd!=formation { break; }
                    if side!="buy" { continue; }
                    let q=input.quotes[day].get(name).ok_or_else(bad)?;
                    let price=q.open*(1.+bps/10_000.);
                    let split=events.iter().any(|e| e["kind"]=="split" && e["symbol"]==name.as_str() &&
                        e["ex_date"].as_str().is_some_and(|d|formation<d && d<=day.as_str()));
                    if !split && observed_rejection(q,true,price).is_none() {
                        basket.push((name.as_str(),*shares,price));
                    }
                }
                proportional=Some(super::proportional_buys(&basket,cash).into_iter()
                    .map(|(code,n)|(code.to_owned(),n)).collect());
            }
            let request = requested.remove(&(formation, symbol.to_owned(), side.to_owned())).ok_or_else(bad)?;
            let sign = if buy { 1 } else { -1 };
            if integer(fill, "requested_quantity")? != sign*request { return Err(bad()); }
            let market = quote(source, observed, day, symbol)?;
            let opening = market.open;
            if !opening.is_finite() || opening <= 0.0
                || observed.is_none() && (!market.pre_close.is_finite() || market.pre_close <= 0.0) {
                return Err(bad());
            }
            let price = opening * (1.0 + sign as f64 * bps / 10_000.0);
            let split_since = events.iter().any(|event|
                event.get("kind").and_then(Value::as_str) == Some("split")
                    && event.get("symbol").and_then(Value::as_str) == Some(symbol)
                    && event.get("ex_date").and_then(Value::as_str)
                        .is_some_and(|d| formation < d && d <= day.as_str()));
            let old = quantity(&holdings, symbol);
            let rejection = if let Some(input) = observed {
                observed_rejection(input.quotes[day].get(symbol).ok_or_else(bad)?, buy, price)
            } else if market.valuation_only || market.volume <= 0.0 || market.high == market.low
                || (opening / market.pre_close - 1.0).abs() >= 0.095 {
                Some("conservative_daily_bar_guard")
            } else if (buy && market.up_limit.is_some_and(|limit| opening >= limit-1e-9))
                || (!buy && market.down_limit.is_some_and(|limit| opening <= limit+1e-9)) {
                Some("opening_price_at_limit")
            } else { None };
            let (units, reason) = if split_since {
                (0, "cancel_pre_split_quantity")
            } else if let Some(reason) = rejection {
                (0, reason)
            } else {
                let capacity = if let Some(n) = proportional.as_ref().and_then(|m|m.get(symbol)) {
                    *n
                } else if buy {
                    let numerator = (cash-5.0)/(price*1.0003);
                    if numerator <= 0.0 { 0 } else {
                        let quotient = (numerator-numerator % 100.0)/100.0;
                        (quotient.round() as i64).checked_mul(100).ok_or_else(bad)?
                    }
                } else { old };
                let mut qty = request.min(capacity);
                if buy || qty != old { qty = qty/100*100; }
                (qty, if qty == request {"filled"} else {"cash_position_or_lot_limited"})
            };
            let signed = sign*units;
            if integer(fill, "fill_quantity")? != signed
                || integer(fill, "cancelled_quantity")? != sign*(request-units)
                || text(fill, "reason")? != reason
                || text(fill, "status")? != if units == request {"filled"} else {"partial_or_cancelled"} {
                return Err(bad());
            }
            let notional = signed as f64*price;
            let fee = if units == 0 {0.0} else {5.0_f64.max(notional.abs()*0.0003)};
            close(number(fill, "open")?, opening, 1e-10)?;
            close(number(fill, "execution_price")?, price, 1e-10)?;
            close(number(fill, "fill_notional")?, notional, 1e-8)?;
            close(number(fill, "cost")?, fee, 1e-9)?;
            let slippage = units as f64 * (price - opening).abs();
            close(number(fill, "slippage_cost")?, slippage, 1e-8)?;
            total_commission += fee;
            total_slippage += slippage;
            let new = checked(old, signed)?;
            if signed > 0 {
                let old_cost = costs.get(symbol).copied().unwrap_or(0.0);
                let next = (old_cost*old as f64+signed as f64*price)/new as f64;
                costs.insert(symbol.to_owned(), next);
                entries.entry(symbol.to_owned()).or_insert_with(|| day.clone());
            }
            if new == 0 { costs.remove(symbol); entries.remove(symbol); }
            set_quantity(&mut holdings, symbol, new)?;
            let total = filled.entry(symbol.to_owned()).or_insert(0);
            *total = checked(*total, signed)?;
            cash -= notional+fee;
            if cash < -1e-8 || !cash.is_finite() { return Err(bad()); }
            signed_notional += notional;
            fees += fee;
        }
        fill_count += day_fills.len();
        let mut receivable = 0.0;
        for (event_id, event) in events.iter().enumerate() {
            if event.get("kind").and_then(Value::as_str) == Some("cash_dividend") {
                let ex = text(event, "ex_date")?;
                let pay = text(event, "pay_date")?;
                if ex <= day.as_str() && day.as_str() < pay {
                    receivable += due[event_id];
                }
            }
        }
        let required: BTreeSet<_> = before.keys().chain(holdings.keys()).chain(adjustments.keys())
            .chain(filled.keys()).map(String::as_str).collect();
        let day_positions = positions.remove(day.as_str()).unwrap_or_default();
        let mut marked = BTreeSet::new();
        let mut market_value = 0.0;
        for row in day_positions {
            let symbol = text(row, "ts_code")?;
            let current = quantity(&holdings, symbol);
            let price = quote(source, observed, day, symbol)?.close;
            if !marked.insert(symbol) || integer(row, "position_before")? != quantity(&before, symbol)
                || integer(row, "position_adjustment")? != adjustments.get(symbol).copied().unwrap_or(0)
                || integer(row, "fill_quantity")? != filled.get(symbol).copied().unwrap_or(0)
                || integer(row, "position_after")? != current { return Err(bad()); }
            close(number(row, "close")?, price, 1e-10)?;
            close(number(row, "market_value")?, current as f64*price, 0.01)?;
            market_value += current as f64*price;
        }
        if marked != required { return Err(Error::bad("trend_audit_position_symbols_mismatch")); }
        let nav = cash+market_value+receivable;
        let d = &daily[i];
        if text(d, "trade_date")? != day || integer(d, "position_count")? != holdings.len() as i64 {
            return Err(bad());
        }
        for (key, expected) in [("cash_before",start_cash),("signed_fill_notional",signed_notional),
            ("cost",fees),("settlement_cashflow",settlement),("cash_after",cash),
            ("receivables",receivable),("market_value",market_value),("reported_nav",nav)] {
            worst = worst.max(close(number(d, key)?, expected, 0.01)?);
        }
        close(number(d, "nav")?, nav/100_000.0, 0.01/100_000.0)?;
        let row = &equity[i];
        if text(row, "trade_date")? != day { return Err(bad()); }
        close(number(row, "equity")?, number(d, "reported_nav")?, 1e-8)?;
        let result = previous_nav.map_or(0.0, |prior| number(d, "reported_nav").unwrap()/prior-1.0);
        close(number(row, "daily_return")?, result, 1e-12)?;
        previous_nav = Some(number(d, "reported_nav")?);
        if let Some(portfolio) = portfolios.get(day.as_str()) {
            if text(portfolio, "as_of_date")? != day { return Err(bad()); }
            close(number(portfolio, "cash")?, cash, 0.01)?;
            close(number(portfolio, "total_value")?, nav, 0.01)?;
            let actual = portfolio.get("holdings").and_then(Value::as_object).ok_or_else(bad)?;
            if actual.len() != holdings.len() { return Err(bad()); }
            for (symbol, shares) in &holdings {
                let holding = actual.get(symbol).ok_or_else(bad)?;
                if integer(holding, "shares")? != *shares
                    || text(holding, "entry_date")? != entries.get(symbol).ok_or_else(bad)? { return Err(bad()); }
                close(number(holding, "value")?, *shares as f64*quote(source, observed, day, symbol)?.close, 0.01)?;
                close(number(holding, "cost_basis")?, *costs.get(symbol).ok_or_else(bad)?, 1e-10)?;
            }
        }
        history.insert(day.clone(), holdings.clone());
    }
    if !requested.is_empty() || !fills.is_empty() || !positions.is_empty() || !actions.is_empty() {
        return Err(bad());
    }
    let mut audit = json!({"schema":"qr-trend-native-independent-audit-v1","status":"passed",
        "cohort":cohort,"scenario":scenario,"sessions":sessions.len(),"fills":fill_count,
        "actions":action_count,"max_cash_nav_residual":worst,
        "scope":"source-bound account, target and requested-order links, positions, cash, actions, equity",
        "limitations":["does not independently rederive strategy signals or every decision diagnostic",
                       "JSON records do not certify parquet dtype or empty-table schema",
                        "not a signed or admitted service result"]});
    if observed.is_some() {
        audit["execution_cost"] = json!({"slippage_bps":bps as u64,
            "commission_cny":total_commission,"slippage_cny":total_slippage});
    }
    Ok(audit)
}
