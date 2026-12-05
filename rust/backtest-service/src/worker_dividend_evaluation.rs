//! Economic evaluation on independently audited DCS tables.
use super::{invalid, ROLES};
use crate::{
    error::Result,
    metrics::{
        self,
        stress_concentration::{self, InstrumentPnl, SessionPnl},
        AdverseWindow, Metrics, StressRisk,
    },
    stock_cash_account,
    stock_cash_ledger_audit::{self, Cells, TableRef},
    stock_cash_tables, wire,
};
use chrono::{Datelike, NaiveDate};
use parquet::record::Row;
use serde_json::{json, Map, Value};
use std::{
    collections::{BTreeMap, BTreeSet},
    path::Path,
};

const ALTERNATE: &str = "515180.SH";

fn metric(value: Metrics) -> Value {
    json!({"annual_return":value.annual_return,"annual_volatility":value.annual_volatility,
        "max_drawdown":value.max_drawdown,"sharpe":value.sharpe,
        "total_return":value.total_return,"sessions":value.sessions})
}

fn risk(value: StressRisk) -> Value {
    json!({"annual_return":value.annual_return,"annual_volatility":value.annual_volatility,
        "max_drawdown":value.max_drawdown,"total_return":value.total_return,"sessions":value.sessions})
}

fn gaps(stressed: &StressRisk, normal: &StressRisk) -> Value {
    let x = metrics::stress_gaps(stressed, normal);
    json!({"annual_return":x.annual_return,"annual_volatility":x.annual_volatility,"max_drawdown":x.max_drawdown})
}

fn unavailable(reason: impl std::fmt::Display) -> Value {
    json!({"status":"unavailable","reason":reason.to_string()})
}

fn sum(values: Vec<f64>) -> f64 {
    metrics::numpy_sum(&values, |x| x)
}

#[derive(Default)]
struct GroupSum {
    value: f64,
    compensation: f64,
}

impl GroupSum {
    fn add(&mut self, amount: f64) {
        let corrected = amount - self.compensation;
        let next = self.value + corrected;
        self.compensation = (next - self.value) - corrected;
        self.value = next;
    }
}

pub(crate) fn summarize(
    account: &Value,
    input: &stock_cash_account::Input,
    mechanism: &str,
    formation: &[Value],
    folder: &Path,
    references: &BTreeMap<String, TableRef>,
    residual: f64,
    stress: &mut Stress,
) -> Result<Value> {
    let read = |table| stock_cash_ledger_audit::verified_table(folder, references, table);
    let daily = read("daily_equity")?;
    let orders = read("orders")?;
    let positions = read("positions")?;
    let actions = read("corporate_actions")?;
    let mut session_pnl = Vec::with_capacity(daily.len());
    let mut months = BTreeMap::<_, GroupSum>::new();
    let mut instruments = BTreeMap::<_, GroupSum>::new();
    let mut years: BTreeMap<i32, Vec<f64>> = BTreeMap::new();
    let (mut cash_fractions, mut traded, mut dividend_taxes) = (Vec::new(), Vec::new(), Vec::new());
    for row in &daily {
        let trade_date = row.day("trade_date")?;
        let daily_return = row.num("daily_return")?;
        let ending_nav = row.num("nav_cny")?;
        session_pnl.push(SessionPnl {
            trade_date,
            daily_return,
            ending_nav,
            paid_withdrawal: row.num("withdrawal_cny")?,
        });
        years
            .entry(trade_date.year())
            .or_default()
            .push(daily_return);
        cash_fractions.push(row.num("cash_cny")? / ending_nav);
        traded.push(row.num("traded_cny")?);
        dividend_taxes.push(row.num("dividend_tax_paid_cny")?);
    }
    for row in &actions {
        if matches!(row.text("phase")?, "pay_close" | "weekend_pay_open") {
            let amount = row.num("cash")?;
            instruments
                .entry(row.text("ts_code")?)
                .or_default()
                .add(amount);
            months
                .entry(row.day("trade_date")?.format("%Y-%m").to_string())
                .or_default()
                .add(amount);
        }
    }
    let paid: BTreeMap<_, _> = instruments
        .into_iter()
        .map(|(code, p)| (code, p.value))
        .collect();
    let cash_by_month: BTreeMap<_, _> = months
        .into_iter()
        .map(|(month, p)| (month, p.value))
        .collect();
    let mut held_alternate = BTreeSet::new();
    for row in &positions {
        if row.text("ts_code")? == ALTERNATE && row.int("position_after")? > 0 {
            held_alternate.insert(row.day("trade_date")?);
        }
    }
    let sessions: Vec<_> = session_pnl.iter().map(|row| row.trade_date).collect();
    let returns: Vec<_> = session_pnl.iter().map(|row| row.daily_return).collect();
    let start = session_pnl
        .first()
        .ok_or_else(invalid)?
        .trade_date
        .to_string();
    let end = session_pnl
        .last()
        .ok_or_else(invalid)?
        .trade_date
        .to_string();
    let first = input
        .sessions
        .binary_search(&start)
        .map_err(|_| invalid())?;
    let last = input
        .sessions
        .binary_search(&end)
        .map_err(|_| invalid())?;
    let first = first.checked_sub(input.delay).ok_or_else(invalid)?;
    let last = last.checked_sub(input.delay).ok_or_else(invalid)?;
    let available = &input.sessions[first..=last];
    let included = formation.iter().filter(|row| {
        available
            .binary_search_by(|day| day.as_str().cmp(wire::text(row, "formation_date")))
            .is_ok()
    });
    let eligible = included
        .clone()
        .filter(|row| row["alternate_eligible"] == true)
        .count();
    let alternate = included
        .clone()
        .filter(|row| row["choices"][mechanism] == ALTERNATE)
        .count();
    let cash = included
        .filter(|row| row["choices"][mechanism] == "cash")
        .count();
    let role = wire::text(account, "role");
    let mut output = metric(metrics::metrics(&returns).map_err(|_| invalid())?);
    let years = years
        .into_iter()
        .map(|(year, returns)| {
            Ok((
                year.to_string(),
                metric(metrics::metrics(&returns).map_err(|_| invalid())?),
            ))
        })
        .collect::<Result<BTreeMap<_, _>>>()?;
    let column_sum = |name| -> Result<f64> {
        Ok(sum(orders
            .iter()
            .map(|row| row.num(name))
            .collect::<std::result::Result<Vec<_>, _>>()?))
    };
    let n_days = daily.len() as f64;
    let average_nav = sum(session_pnl.iter().map(|row| row.ending_nav).collect()) / n_days;
    let final_day = daily.last().ok_or_else(invalid)?;
    let fields = json!({"first_session":start,"last_session":end,"ending_wealth_cny":final_day.num("nav_cny")?,
        "net_cash_dividends_cny":paid.values().sum::<f64>() - sum(dividend_taxes),
        "ending_potential_tax_cny":final_day.num("potential_dividend_tax_cny")?,
        "ending_receivable_cny":final_day.num("receivable_cny")?,"paid_by_instrument":paid,
        "cash_dividends_by_month_cny":cash_by_month,"year_segments":years,
        "fees_and_tax_cny":column_sum("fee_cny")? + column_sum("dividend_tax_cny")?,
        "slippage_cny":column_sum("slippage_cny")?,"turnover_over_average_nav":sum(traded) / average_nav,
        "alternate_eligible_formations":eligible,"alternate_target_formations":alternate,
        "cash_satellite_formations":cash,"alternate_holding_sessions":held_alternate.len(),
        "average_cash_fraction":sum(cash_fractions) / n_days,"audit_residual_cny":residual,"role":role});
    output
        .as_object_mut()
        .ok_or_else(invalid)?
        .extend(fields.as_object().ok_or_else(invalid)?.clone());
    let cohort = wire::text(account, "cohort");
    let scenario = wire::text(account, "scenario");
    stress.observe(role, scenario, input, &orders, &positions, &session_pnl,
        cohort == "continuous", cohort == "cash_start_2026")?;
    Ok(output)
}

impl Stress {
    pub(crate) fn observe(&mut self, role: &str, scenario: &str, input: &stock_cash_account::Input,
        orders: &[Row], positions: &[Row], session_pnl: &[SessionPnl], main: bool, sample: bool) -> Result<()> {
    let sessions: Vec<_> = session_pnl.iter().map(|row| row.trade_date).collect();
    let returns: Vec<_> = session_pnl.iter().map(|row| row.daily_return).collect();
    if main {
        let measured = metrics::stress_risk(&sessions, &returns).map_err(|_| invalid())?;
        self.scenarios.insert(
            (role.to_owned(), scenario.to_owned()),
            (sessions.clone(), measured),
        );
        if scenario == "normal" {
            let pnl = positions
                .iter()
                .map(|row| -> Result<_> {
                    Ok(InstrumentPnl {
                        trade_date: row.day("trade_date")?,
                        instrument: Some(row.text("ts_code")?),
                        amount: row.num("pnl_contribution_cny")?,
                    })
                })
                .collect::<Result<Vec<_>>>()?;
            let contribution = match stress_concentration::concentration(session_pnl, &pnl) {
                Ok(value) => json!(value),
                Err(error) => unavailable(format!("instrument attribution: {error:?}")),
            };
            let worst = match metrics::adverse_window(&sessions, &returns).map_err(|_| invalid())? {
                AdverseWindow::Available {
                    sessions,
                    start,
                    end,
                    total_return,
                } => json!({"status":"available","sessions":sessions,"start":start.to_string(),
                        "end":end.to_string(),"total_return":total_return}),
                AdverseWindow::Unavailable { reason } => unavailable(reason),
            };
            self.normal.insert(role.to_owned(), (contribution, worst));
        }
    }
    if sample && scenario == "normal" {
        let measured = metrics::stress_risk(&sessions, &returns).map_err(|_| invalid())?;
        self.execution.insert(
            role.to_owned(),
            execution_samples(input, orders, &sessions, measured)?,
        );
    }
    Ok(())
    }
}

pub(crate) fn comparisons(rows: &[Value]) -> Result<Vec<Value>> {
    let mut matrix = BTreeMap::new();
    for row in rows {
        let key = (wire::text(row, "cohort"), wire::text(row, "scenario"));
        matrix
            .entry(key)
            .or_insert_with(BTreeMap::new)
            .insert(wire::text(row, "role"), row);
    }
    matrix.into_iter().map(|((cohort, scenario), by_role)| {
        let get = |role| by_role.get(role).copied().ok_or_else(invalid);
        let (candidate, base, control) = (get("candidate")?, get("base")?, get("control")?);
        let amount = |row: &Value, key: &str| row[key].as_f64().filter(|n| n.is_finite()).ok_or_else(invalid);
        let gap = |key| Ok::<_, crate::error::Error>(amount(candidate, key)? - amount(base, key)?);
        let annual = gap("annual_return")?;
        let total = gap("total_return")?;
        let drawdown = amount(candidate,"max_drawdown")?.abs() - amount(base,"max_drawdown")?.abs();
        let cash = gap("net_cash_dividends_cny")?;
        Ok(json!({"cohort":cohort,"scenario":scenario,"annual_return_gap":annual,"total_return_gap":total,
            "drawdown_magnitude_gap":drawdown,"net_cash_dividends_gap_cny":cash,
            "volatility_gap":gap("annual_volatility")?,"dual_improvement":annual > 0.0 && total > 0.0 && drawdown < 0.0,
            "joint_lane_improvement":total >= 0.0 && drawdown <= 0.0 && cash >= 0.0
                && (total > 0.0 || drawdown < 0.0 || cash > 0.0),
            "control_total_return_gap":amount(candidate,"total_return")? - amount(control,"total_return")?,
            "control_drawdown_magnitude_gap":amount(candidate,"max_drawdown")?.abs() - amount(control,"max_drawdown")?.abs(),
            "control_net_cash_dividends_gap_cny":amount(candidate,"net_cash_dividends_cny")? - amount(control,"net_cash_dividends_cny")?}))
    }).collect()
}

#[derive(Default)]
pub(crate) struct Stress {
    scenarios: BTreeMap<(String, String), (Vec<NaiveDate>, StressRisk)>,
    normal: BTreeMap<String, (Value, Value)>,
    execution: BTreeMap<String, Value>,
}

impl Stress {
    pub(crate) fn finish(self, count: usize) -> Result<Value> {
        let cohorts = ROLES.into_iter().map(|role| (role.to_owned(), ("continuous".to_owned(),"cash_start_2026".to_owned()))).collect();
        self.finish_cohorts(count, &cohorts)
    }

    pub(crate) fn finish_cohorts(self, count: usize, cohorts: &BTreeMap<String,(String,String)>) -> Result<Value> {
        let mut roles = Map::new();
        for (role,(main,sample)) in cohorts {
            let (calendar, normal) = self
                .scenarios
                .get(&(role.to_owned(), "normal".to_owned()))
                .ok_or_else(invalid)?;
            let (attribution, window) = self.normal.get(role).ok_or_else(invalid)?;
            let scenarios: BTreeMap<_, _> = self
                .scenarios
                .iter()
                .filter(|((r, s), _)| r == role && s != "normal")
                .map(|((_, s), (observed, metrics))| {
                    (
                        s,
                        if observed == calendar {
                            json!({"metrics":risk(*metrics),"delta":gaps(metrics, normal)})
                        } else {
                            unavailable("normal calendar unavailable or differs")
                        },
                    )
                })
                .collect();
            roles.insert(role.to_owned(),json!({"cohort":main,"normal":risk(*normal),
                "verified_scenarios":scenarios,"worst_realized_20_sessions":window,"concentration":attribution,
                "sector_concentration":unavailable("no frozen industry mapping for this account"),
                "execution_cohort":sample,"execution":self.execution.get(role).ok_or_else(invalid)?}));
        }
        Ok(
            json!({"schema":"qr-advisory-stress-v1","purpose":"research_reference_only","approved_accounts":count,
            "roles":roles,"attribution_unit":"traded_instrument_no_fund_lookthrough",
            "risk_basis":"all recorded sessions; 252 sessions/year; signed drawdown; native funding-adjusted returns",
            "sample_basis":"latest independent year if present; first/middle/last fill days; one buy per day; most frequent buy instrument",
            "concentration_basis":"account currency; yearly top positive net instrument PnL / sum of positive net instrument PnLs"}),
        )
    }
}

fn spread<T: Ord + Clone>(items: &[T]) -> BTreeSet<T> {
    let Some(last) = items.len().checked_sub(1) else {
        return BTreeSet::new();
    };
    [0, last / 2, last]
        .into_iter()
        .map(|index| items[index].clone())
        .collect()
}

enum Omission<'a> {
    Rebalances(BTreeSet<String>),
    Buys(BTreeSet<(String, &'a str)>),
    Instrument(&'a str),
}

impl Omission<'_> {
    fn report(&self) -> (&str, Value) {
        match self {
            Self::Rebalances(days) => ("miss_rebalances", json!(days)),
            Self::Buys(buys) => ("miss_buys", json!(buys)),
            Self::Instrument(code) => ("omit_instrument", json!([code])),
        }
    }

    fn excludes(&self, day: &str, code: &str, buy: bool) -> bool {
        match self {
            Self::Rebalances(days) => days.contains(day),
            Self::Buys(buys) => buy && buys.iter().any(|(d, c)| d == day && *c == code),
            Self::Instrument(removed) => buy && *removed == code,
        }
    }
}

fn execution_samples(
    input: &stock_cash_account::Input,
    orders: &[Row],
    sessions: &[NaiveDate],
    normal: StressRisk,
) -> Result<Value> {
    let mut fills = BTreeSet::new();
    for row in orders {
        let quantity = row.int("fill_quantity")?;
        if quantity != 0 {
            fills.insert((
                row.day("trade_date")?.to_string(),
                row.text("ts_code")?,
                quantity > 0,
            ));
        }
    }
    if fills.is_empty() {
        return Ok(json!({"status":"no_fills","normal":risk(normal),"samples":[]}));
    }
    let days: Vec<_> = fills
        .iter()
        .map(|(day, _, _)| day.clone())
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect();
    let mut buy_days = BTreeMap::new();
    let mut counts = BTreeMap::new();
    for (day, code, _) in fills.iter().filter(|(_, _, buy)| *buy) {
        buy_days.entry(day.clone()).or_insert(*code);
        *counts.entry(*code).or_insert(0_usize) += 1;
    }
    let mut cases = vec![Omission::Rebalances(spread(&days))];
    if let Some((code, _)) = counts
        .into_iter()
        .min_by_key(|&(code, count)| (std::cmp::Reverse(count), code))
    {
        let buys: Vec<_> = buy_days.into_iter().collect();
        cases.extend([Omission::Buys(spread(&buys)), Omission::Instrument(code)]);
    }
    let samples: Vec<_> = cases
        .iter()
        .map(|case| {
            let (name, selection) = case.report();
            let mut row = omission_result(input, case, &fills, sessions, &normal)
                .unwrap_or_else(|e| unavailable(e.code));
            row["case"] = json!(name);
            row["selection"] = selection;
            row
        })
        .collect();
    let status = if samples.iter().all(|r| r["status"] == "available") {
        "available"
    } else {
        "partial"
    };
    Ok(json!({"status":status,"normal":risk(normal),"samples":samples}))
}

fn omission_result(
    input: &stock_cash_account::Input,
    case: &Omission<'_>,
    fills: &BTreeSet<(String, &str, bool)>,
    sessions: &[NaiveDate],
    normal: &StressRisk,
) -> Result<Value> {
    let omit = |day: &str, code: &str, buy| case.excludes(day, code, buy);
    let book = stock_cash_account::replay_with_omission(input, &omit).map_err(|_| invalid())?;
    let book = serde_json::to_value(book).map_err(|_| invalid())?;
    let tables = stock_cash_tables::encode_book_rows(&book, input.slippage_bps.is_some()).map_err(|_| invalid())?;
    stock_cash_ledger_audit::audit_with_omission(input, tables, &omit)?;
    let daily = book["daily_equity"].as_array().ok_or_else(invalid)?;
    let expected: Vec<_> = sessions.iter().map(ToString::to_string).collect();
    if daily
        .iter()
        .map(|row| wire::text(row, "trade_date"))
        .ne(expected.iter().map(String::as_str))
    {
        return Err(invalid());
    }
    let returns = daily
        .iter()
        .map(|row| row["daily_return"].as_f64().ok_or_else(invalid))
        .collect::<Result<Vec<_>>>()?;
    let measured = metrics::stress_risk(sessions, &returns).map_err(|_| invalid())?;
    let mut intents = BTreeSet::new();
    for order in book["orders"].as_array().ok_or_else(invalid)? {
        if order["status"] == "stress_order_omitted" {
            let qty = order["requested_quantity"].as_i64().ok_or_else(invalid)?;
            intents.insert((
                wire::text(order, "trade_date").to_owned(),
                wire::text(order, "ts_code"),
                qty > 0,
            ));
        }
    }
    Ok(
        json!({"status":"available","metrics":risk(measured),"delta":gaps(&measured, normal),
        "suppressed_intents":intents.len(),"baseline_fills_with_suppressed_intent":intents.intersection(fills).count()}),
    )
}
