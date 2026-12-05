//! Historical TREND62 role/scenario evaluation, using the shared metric kernel.
//!
//! This module evaluates already-read books; it neither verifies signed account
//! references nor replaces the independent persisted-book and signal audits.
use crate::{error::{Error, Result}, metrics, trend_replay::matrix::MatrixPlan};
use serde_json::{json, Map, Value};
use std::collections::{BTreeMap, BTreeSet};

fn bad() -> Error { Error::bad("trend_historical_evaluation_invalid") }

pub(crate) fn metric(value: metrics::Metrics) -> Value {
    json!({"annual_return":value.annual_return,"annual_volatility":value.annual_volatility,
        "max_drawdown":value.max_drawdown,"sharpe":value.sharpe,"total_return":value.total_return,
        "sessions":value.sessions})
}

pub(crate) fn pair(value: metrics::PairedMetrics) -> Value {
    json!({"candidate":metric(value.candidate),"control":metric(value.control),
        "annual_return_gap":value.annual_return_gap,"volatility_increment":value.volatility_increment,
        "drawdown_increment":value.drawdown_increment})
}

pub(crate) fn risk(value: metrics::StressRisk) -> Value {
    json!({"annual_return":value.annual_return,"annual_volatility":value.annual_volatility,
        "max_drawdown":value.max_drawdown,"total_return":value.total_return,"sessions":value.sessions})
}

pub(crate) fn gap(value: metrics::StressGaps) -> Value {
    json!({"annual_return":value.annual_return,"annual_volatility":value.annual_volatility,
        "max_drawdown":value.max_drawdown})
}

pub(crate) fn window(value: metrics::AdverseWindow<String>) -> Value {
    match value {
        metrics::AdverseWindow::Available { sessions,start,end,total_return } =>
            json!({"status":"available","sessions":sessions,"start":start,"end":end,"total_return":total_return}),
        metrics::AdverseWindow::Unavailable { reason } => json!({"status":"unavailable","reason":reason}),
    }
}

fn text<'a>(row: &'a Value, key: &str) -> Result<&'a str> {
    row.get(key).and_then(Value::as_str).filter(|v| !v.is_empty()).ok_or_else(bad)
}

fn num(row: &Value, key: &str) -> Result<f64> {
    row.get(key).and_then(Value::as_f64).filter(|v| v.is_finite()).ok_or_else(bad)
}

/// Compare all fields and preserve every diagnostic difference.  The old
/// review has been verified by the original plan before this comparison.
fn differences(path: &str, expected: &Value, actual: &Value, out: &mut Vec<Value>) {
    match (expected, actual) {
        (Value::Object(a), Value::Object(b)) => {
            let keys: BTreeSet<_> = a.keys().chain(b.keys()).collect();
            for key in keys {
                let next = format!("{path}/{key}");
                match (a.get(key),b.get(key)) {
                    (Some(x), Some(y)) => differences(&next,x,y,out),
                    (x,y) => out.push(json!({"path":next,"expected":x,"actual":y})),
                }
            }
        },
        (Value::Array(a), Value::Array(b)) if a.len() == b.len() => {
            for (index,(x,y)) in a.iter().zip(b).enumerate() {
                differences(&format!("{path}/{index}"),x,y,out);
            }
        },
        (Value::Number(a), Value::Number(b)) => {
            if !a.as_f64().zip(b.as_f64()).is_some_and(|(a,b)| a.to_bits() == b.to_bits()) {
                out.push(json!({"path":path,"expected":expected,"actual":actual}));
            }
        },
        _ if expected != actual => out.push(json!({"path":path,"expected":expected,"actual":actual})),
        _ => {},
    }
}

/// Exact structural and floating-point comparison with every mismatch.
/// Caller must authenticate the supplied reference independently.
pub fn compare_reference(expected: &Value, actual: &Value) -> Vec<Value> {
    let mut result = Vec::new();
    differences("",expected,actual,&mut result);
    result
}

struct Daily { dates: Vec<String>, returns: Vec<f64> }

pub(crate) fn stress_concentration(book: &Value, dates: &[String], returns: &[f64]) -> Result<Value> {
    concentration(book, &Daily{dates:dates.to_vec(),returns:returns.to_vec()})
}

#[derive(Clone, Copy, Default)]
pub(crate) struct GroupSum { pub(crate) sum: f64, compensation: f64 }

impl GroupSum {
    pub(crate) fn add(&mut self, value: f64) {
        let y = value - self.compensation;
        let next = self.sum + y;
        self.compensation = next - self.sum - y;
        self.sum = next;
    }
}

/// Independently reconstruct traded-instrument PnL from marks, signed fill
/// notionals, explicit costs and ex-date dividend claims. Both reconciliation
/// tolerances are the original Python requirements, not pass/fail relaxations.
pub(crate) fn instrument_pnl(book: &Value, dates: &[String], returns: &[f64],
    mut symbols: BTreeSet<String>, mut observe: impl FnMut(&str, &str, f64, bool) -> Result<()>) -> Result<Vec<String>> {
    let rows = |name: &str| book.get(name).and_then(Value::as_array).ok_or_else(bad);
    let positions = rows("positions")?;
    let fills = rows("fills")?;
    let actions = rows("corporate_actions")?;
    let account = rows("daily_account")?;
    if account.len() != dates.len() || dates.len() != returns.len() { return Err(bad()); }
    let day_index: BTreeMap<_,_> = dates.iter().enumerate().map(|(i,d)| (d.as_str(),i)).collect();
    if day_index.len() != dates.len() { return Err(bad()); }
    for row in positions.iter().chain(fills) { symbols.insert(text(row,"ts_code")?.to_owned()); }
    let symbols: Vec<_> = symbols.into_iter().collect();
    let symbol_index: BTreeMap<_,_> = symbols.iter().enumerate().map(|(i,s)| (s.as_str(),i)).collect();
    let slots = dates.len().checked_mul(symbols.len()).ok_or_else(bad)?;
    if slots > 5_000_000 { return Err(bad()); }
    let mut marks = vec![GroupSum::default();slots];
    let mut notional = vec![GroupSum::default();slots];
    let mut fees = vec![GroupSum::default();slots];
    let mut dividends = vec![GroupSum::default();slots];
    let offset = |row: &Value| -> Result<Option<usize>> {
        let day = *day_index.get(text(row,"trade_date")?).ok_or_else(bad)?;
        let Some(&symbol) = symbol_index.get(text(row,"ts_code")?) else { return Ok(None); };
        Ok(Some(day * symbols.len() + symbol))
    };
    for row in positions {
        marks[offset(row)?.ok_or_else(bad)?].add(num(row,"market_value")?);
    }
    for row in fills {
        let i = offset(row)?.ok_or_else(bad)?;
        notional[i].add(num(row,"fill_notional")?);
        fees[i].add(num(row,"cost")?);
    }
    for row in actions {
        if text(row,"kind")? == "dividend_ex" {
            if let Some(i) = offset(row)? { dividends[i].add(num(row,"receivable_delta")?); }
        }
    }
    let mut previous_nav = 100_000.0;
    let mut previous_marks = vec![0.0;symbols.len()];
    for (day, row) in account.iter().enumerate() {
        if text(row,"trade_date")? != dates[day] { return Err(bad()); }
        let nav = num(row,"reported_nav")?;
        let mut pnl = Vec::with_capacity(symbols.len());
        let mut group_total = GroupSum::default();
        for symbol in 0..symbols.len() {
            let i = day * symbols.len() + symbol;
            let mark = marks[i].sum;
            let value = ((mark-previous_marks[symbol])-notional[i].sum)-fees[i].sum+dividends[i].sum;
            if !value.is_finite() { return Err(bad()); }
            previous_marks[symbol] = mark;
            pnl.push(value);
            group_total.add(value);
            observe(&dates[day], &symbols[symbol], value, mark > 0.0)?;
        }
        let expected = nav-previous_nav;
        if (metrics::numpy_sum(&pnl,|x| x)-expected).abs() > 1e-6 { return Err(bad()); }
        let expected_from_return = nav / (1.0+returns[day]) * returns[day];
        if !expected_from_return.is_finite() || (group_total.sum-expected_from_return).abs() > 1e-5 {
            return Err(bad());
        }
        previous_nav = nav;
    }
    Ok(symbols)
}

fn concentration(book: &Value, daily: &Daily) -> Result<Value> {
    let mut annual: BTreeMap<String, BTreeMap<String, GroupSum>> = BTreeMap::new();
    for day in &daily.dates {
        let year = day.get(..4).filter(|y| y.bytes().all(|b| b.is_ascii_digit())).ok_or_else(bad)?;
        annual.entry(year.to_owned()).or_default();
    }
    let symbols = instrument_pnl(book, &daily.dates, &daily.returns, BTreeSet::new(), |day, symbol, value, _| {
        annual.get_mut(&day[..4]).ok_or_else(bad)?.entry(symbol.to_owned()).or_default().add(value);
        Ok(())
    })?;
    let mut years = Map::new();
    for (year, amounts) in annual {
        let net: Vec<_> = amounts.values().map(|v| v.sum).collect();
        let absolute: Vec<_> = net.iter().map(|v| v.abs()).collect();
        let mut positive: Vec<_> = net.iter().enumerate().filter(|(_,v)| **v > 0.0).collect();
        positive.sort_by(|a,b| b.1.total_cmp(a.1).then_with(|| a.0.cmp(&b.0)));
        let profitable: Vec<_> = positive.iter().map(|(_,v)| **v).collect();
        let positive_sum = metrics::numpy_sum(&profitable,|x| x);
        let absolute_sum = metrics::numpy_sum(&absolute,|x| x);
        let largest_absolute = absolute.iter().copied().reduce(f64::max).unwrap_or(0.0);
        years.insert(year,json!({"top_profitable_instrument":positive.first().map(|(i,_)| &symbols[*i]),
            "share_of_positive_pnl":positive.first().map(|(_,v)| **v / positive_sum),
            "positive_pnl":positive_sum,"net_pnl":metrics::numpy_sum(&net,|x| x),
            "largest_absolute_share":(absolute_sum != 0.0).then_some(largest_absolute / absolute_sum)}));
    }
    Ok(json!({"status":"available","years":years}))
}

fn account_daily(book: &Value, sessions: &[String], delay: usize, cost: u32) -> Result<Daily> {
    let [contract] = book.get("execution_contract").and_then(Value::as_array).ok_or_else(bad)?.as_slice()
        else { return Err(bad()); };
    if contract["delay"].as_u64() != Some(delay as u64)
        || num(contract,"cost")? != if cost == 10 { 2.0 } else { 1.0 }
        || num(contract,"initial_cash")? != 100_000.0
        || text(contract,"engine_version")? != "trend_cash_share_v2_decimal" { return Err(bad()); }
    let rows = book.get("daily_equity").and_then(Value::as_array).ok_or_else(bad)?;
    let dates: Vec<_> = rows.iter().map(|r| text(r,"trade_date").map(str::to_owned)).collect::<Result<_>>()?;
    let returns: Vec<_> = rows.iter().map(|r| num(r,"daily_return")).collect::<Result<_>>()?;
    metrics::session_returns(&dates,sessions,&returns).map_err(|_| bad())?;
    if returns.first().copied() != Some(0.0) { return Err(bad()); }
    Ok(Daily { dates, returns })
}

/// Compute and compare the declared role/scenario economic comparisons.  Each
/// book is the physical account at the same index as `physical_accounts()`.
/// Exact source sessions and original review bytes are verified internally.
///
/// A `matched` metric result does not assert independent signal validation,
/// account auditing, historical qualification, attestation or service adoption.
pub fn evaluate(scope: &MatrixPlan, books: &[Value], original_review_raw: &[u8]) -> Result<Value> {
    let source = scope.verified_source()?;
    let review = scope.original_review(original_review_raw)?;
    let jobs = scope.physical_accounts();
    if books.len() != jobs.len() || jobs.is_empty() {
        return Err(bad());
    }
    let mut daily = Vec::with_capacity(books.len());
    let mut physical = BTreeMap::new();
    for (index,(job,book)) in jobs.iter().zip(books).enumerate() {
        if physical.insert((job.role.as_str(),job.scenario.as_str()),index).is_some() { return Err(bad()); }
        daily.push(account_daily(book,&source.sessions,job.delay,job.slippage_bps)?);
    }
    let first = source.sessions.first().ok_or_else(bad)?;
    let last = source.sessions.last().ok_or_else(bad)?;
    let mut comparisons = Map::new();
    let mut cohorts = Map::new();
    let mut diffs = Vec::new();
    for logical in scope.logical_accounts().iter().filter(|row| row.role != "candidate") {
        let name = format!("{}:{}",logical.role,logical.scenario);
        let candidate = *physical.get(&("candidate",logical.scenario.as_str())).ok_or_else(bad)?;
        let peer = daily.get(logical.physical).ok_or_else(bad)?;
        let target = daily.get(candidate).ok_or_else(bad)?;
        let calculated = pair(metrics::paired_metrics(&target.dates,&target.returns,&peer.dates,&peer.returns)
            .map_err(|_| bad())?);
        let cohort = json!({"start":first,"end":last,"sessions":source.sessions.len(),"initial_cash":100_000.0});
        let old = review["comparisons"].get(&name).ok_or_else(bad)?;
        let old_cohort = review["cohorts"].get(&name).ok_or_else(bad)?;
        differences(&format!("/comparisons/{name}"),old,&calculated,&mut diffs);
        differences(&format!("/cohorts/{name}"),old_cohort,&cohort,&mut diffs);
        if comparisons.insert(name.clone(),calculated).is_some() || cohorts.insert(name,cohort).is_some() {
            return Err(bad());
        }
    }
    if comparisons.is_empty()
        || review["comparisons"].as_object().is_none_or(|x| x.len() != comparisons.len())
        || review["cohorts"].as_object().is_none_or(|x| x.len() != comparisons.len()) { return Err(bad()); }
    let mut roles = Map::new();
    let mut logical_roles: BTreeMap<&str, BTreeMap<&str, usize>> = BTreeMap::new();
    for row in scope.logical_accounts() {
        logical_roles.entry(&row.role).or_default().insert(&row.scenario, row.physical);
    }
    for (role, slots) in logical_roles {
        let Some(&normal_index) = slots.get("normal") else {
            roles.insert(role.to_owned(), json!({"status":"unavailable","reason":"no normal execution account in the approved cohort"}));
            continue;
        };
        let normal = &daily[normal_index];
        let normal_risk = metrics::stress_risk(&normal.dates,&normal.returns).map_err(|_| bad())?;
        let mut scenarios = Map::new();
        for (scenario,index) in slots.into_iter().filter(|(scenario,_)| *scenario != "normal") {
            let stressed = &daily[index];
            if stressed.dates != normal.dates { return Err(bad()); }
            let result = metrics::stress_risk(&stressed.dates,&stressed.returns).map_err(|_| bad())?;
            scenarios.insert(scenario.to_owned(),json!({"metrics":risk(result),
                "delta":gap(metrics::stress_gaps(&result,&normal_risk))}));
        }
        roles.insert(role.to_owned(),json!({"cohort":scope.cohort(),"normal":risk(normal_risk),
            "verified_scenarios":scenarios,
            "worst_realized_20_sessions":window(metrics::adverse_window(&normal.dates,&normal.returns).map_err(|_| bad())?),
            "sector_concentration":{"status":"unavailable","reason":"no frozen industry mapping for this account"},
            "concentration":concentration(&books[normal_index],normal)?,
            "execution_cohort":scope.cohort(),
            "execution":{"status":"unavailable","reason":"runner does not expose native execution injection"}}));
    }
    Ok(json!({"schema":"qr-trend62-historical-metrics-check-v1",
        "status":if diffs.is_empty() {"matched"} else {"different"},
        "original_review_sha256":scope.original_review_sha256(),"comparisons":comparisons,"cohorts":cohorts,
        "differences":diffs,
        "stress_reference":{"schema":"qr-advisory-stress-v1","purpose":"research_reference_only",
            "approved_accounts":scope.logical_accounts().len(),"roles":roles,"attribution_unit":"traded_instrument_no_fund_lookthrough",
            "risk_basis":"all recorded sessions; 252 sessions/year; signed drawdown; native funding-adjusted returns",
            "sample_basis":"latest independent year if present; first/middle/last fill days; one buy per day; most frequent buy instrument",
            "concentration_basis":"account currency; yearly top positive net instrument PnL / sum of positive net instrument PnLs"},
        "qualification":{"status":"not_assessed","reason":"requires authenticated original accounts and independent full-account audit"},
        "limitations":["no independent strategy signal rederivation", "no authenticated-account or persisted-book audit in this function",
                       "not a service signature or production adoption"]}))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn attribution_reconstructs_marks_fees_and_rejects_unreconciled_nav() {
        let daily = Daily { dates:vec!["2020-01-02".into(),"2020-01-03".into()],
            returns:vec![-0.00005, 10.0/99995.0] };
        let mut book = json!({"daily_account":[
            {"trade_date":"2020-01-02","reported_nav":99995.0},
            {"trade_date":"2020-01-03","reported_nav":100005.0}],
            "positions":[{"trade_date":"2020-01-02","ts_code":"A","market_value":1000.0},
                         {"trade_date":"2020-01-03","ts_code":"A","market_value":1010.0}],
            "fills":[{"trade_date":"2020-01-02","ts_code":"A","fill_notional":1000.0,"cost":5.0}],
            "corporate_actions":[]});
        let result = concentration(&book,&daily).unwrap();
        assert_eq!(result["years"]["2020"]["top_profitable_instrument"],"A");
        assert_eq!(result["years"]["2020"]["net_pnl"],5.0);
        assert_eq!(result["years"]["2020"]["share_of_positive_pnl"],1.0);
        book["daily_account"][1]["reported_nav"] = json!(100006.0);
        assert!(concentration(&book,&daily).is_err());
    }

    #[test]
    fn cash_only_has_zero_concentration_without_inventing_an_instrument() {
        let daily = Daily { dates:vec!["2020-01-02".into(),"2020-01-03".into()],returns:vec![0.0,0.0] };
        let book = json!({"daily_account":[
            {"trade_date":"2020-01-02","reported_nav":100000.0},
            {"trade_date":"2020-01-03","reported_nav":100000.0}],
            "positions":[],"fills":[],"corporate_actions":[]});
        let result = concentration(&book,&daily).unwrap();
        assert_eq!(result["years"]["2020"]["positive_pnl"],0.0);
        assert_eq!(result["years"]["2020"]["net_pnl"],0.0);
        assert!(result["years"]["2020"]["top_profitable_instrument"].is_null());
        assert!(result["years"]["2020"]["largest_absolute_share"].is_null());
    }
}
