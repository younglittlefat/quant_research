//! Lane evaluations calculated from the independently reconciled stock ledgers.
use crate::{error::{Error, Result}, metrics, stock_cash_account::Input,
    stock_cash_ledger_audit::{self, Cells, TableRef}, trend_base_evaluation::{GroupSum, metric, pair}, wire};
use parquet::record::Row;
use serde_json::{json, Map, Value};
use std::{collections::{BTreeMap, BTreeSet}, path::Path};

fn invalid() -> Error { Error::bad("stock_order_evaluation_differs") }
fn sum(rows: &[Row], field: &str) -> Result<f64> {
    let values = rows.iter().map(|r| r.num(field)).collect::<std::result::Result<Vec<_>,_>>()?;
    Ok(metrics::numpy_sum(&values, |x| x))
}

pub(crate) struct StockRound {
    daily: BTreeMap<(String,String,String), (Vec<String>,Vec<f64>)>,
    summaries: Vec<Value>,
    stress: crate::worker_dividend::OrderStress,
    cohorts: BTreeMap<String,(String,String)>,
}

impl StockRound {
    pub(crate) fn latest_summary(&self) -> Result<&Value> {
        self.summaries.last().ok_or_else(invalid)
    }
    pub(crate) fn new(accounts: &Value) -> Result<Self> {
        let mut normals = BTreeMap::<String,BTreeSet<String>>::new();
        for row in accounts.as_array().ok_or_else(invalid)? {
            if row["scenario"] == "normal" {
                normals.entry(wire::text(row,"role").to_owned()).or_default().insert(wire::text(row,"cohort").to_owned());
            }
        }
        let mut cohorts = BTreeMap::new();
        for (role, windows) in normals {
            let annual = windows.iter().filter(|w| {
                let y=w.strip_prefix("cash_start_").unwrap_or(w);
                y.len()==4 && y.starts_with("20") && y.bytes().all(|b| b.is_ascii_digit())
            }).next_back();
            let main = windows.iter().find(|w|w.contains("continuous")).or(annual).or(windows.first()).ok_or_else(invalid)?;
            cohorts.insert(role,(main.clone(), annual.unwrap_or(main).clone()));
        }
        Ok(Self{daily:BTreeMap::new(),summaries:vec![],stress:Default::default(),cohorts})
    }
    pub(crate) fn observe(&mut self, row: &Value, input: &Input, directory: &Path, refs: &BTreeMap<String,TableRef>,
        audit: &Value, fire: bool) -> Result<()> {
        let read = |name| stock_cash_ledger_audit::verified_table(directory, refs, name);
        let equity = read("daily_equity")?;
        let actions = read("corporate_actions")?;
        let orders = read("orders")?;
        let dates = equity.iter().map(|r| r.day("trade_date").map(|d| d.to_string())).collect::<std::result::Result<Vec<_>,_>>()?;
        let returns = equity.iter().map(|r| r.num("daily_return")).collect::<std::result::Result<Vec<_>,_>>()?;
        let last = equity.last().ok_or_else(invalid)?;
        let n = equity.len() as f64;
        let mut all_paid = vec![];
        let mut fund_paid = vec![];
        let mut vendor_events = BTreeSet::new();
        let mut months = BTreeMap::<String,GroupSum>::new();
        for action in &actions {
            if !matches!(action.text("phase")?,"pay_close"|"weekend_pay_open") { continue; }
            let amount = action.num("cash")?;
            all_paid.push(amount);
            if amount > 0.0 {
                months.entry(action.day("trade_date")?.format("%Y-%m").to_string()).or_default().add(amount);
            }
            if !fire {
                let kind = action.text("distribution_type")?;
                if kind.starts_with("fund") { fund_paid.push(amount); }
                if kind=="fund_vendor_schedule" { vendor_events.insert(action.text("event_id")?); }
            }
        }
        let gross = metrics::numpy_sum(&all_paid, |x|x);
        let nav = last.num("nav_cny")?;
        let role = wire::text(row, "role");
        let cohort = wire::text(row, "cohort");
        let scenario = wire::text(row, "scenario");
        let mut summary = if fire {
            let tax = sum(&orders, "dividend_tax_cny")?;
            let withdrawals = sum(&equity, "withdrawal_cny")?;
            let fee = sum(&orders, "fee_cny")?;
            let mut buys = vec![];
            let mut sells = vec![];
            for order in &orders {
                let shares = order.int("fill_quantity")?;
                if shares > 0 { buys.push(shares as f64 * order.num("execution_price")?); }
                if shares < 0 { sells.push(-shares as f64 * order.num("execution_price")?); }
            }
            let cash = last.num("cash_cny")?;
            let bridge = input.initial_cash + metrics::numpy_sum(&sells,|x|x) - metrics::numpy_sum(&buys,|x|x)
                + gross - tax - fee - withdrawals - cash;
            if bridge.abs() >= 0.02 || (sum(&read("accounting")?, "settlement_cashflow")?-gross).abs()>=0.02 { return Err(invalid()); }
            let mut withdrawal_dates = vec![];
            let mut breaches = 0;
            let mut fractions = vec![];
            for (r, day) in equity.iter().zip(&dates) {
                if r.num("withdrawal_cny")?!=0.0 || r.num("unmet_withdrawal_cny")?!=0.0 { withdrawal_dates.push(day); }
                breaches += usize::from(r.yes("reserve_breach")?);
                fractions.push(r.num("cash_cny")? / r.num("nav_cny")?);
            }
            let months: BTreeMap<_, _> = months.into_iter().map(|(k,v)|(k,v.sum)).collect();
            let mut activity = json!({"end_nav_cny":nav,"end_wealth_cny":last.num("total_wealth_cny")?,
                "mean_cash_fraction":metrics::numpy_sum(&fractions, |x|x)/n,"fees_cny":fee,"tax_cny":tax,
                "filled_orders":buys.len()+sells.len(),"paid_withdrawals_cny":withdrawals,
                "unmet_withdrawals_cny":sum(&equity,"unmet_withdrawal_cny")?,
                "forced_sales":sum(&equity,"forced_sale_count")? as usize,"reserve_breach_days":breaches,
                "gross_paid_dividends_cny":gross,"net_paid_dividends_cny":gross-tax,
                "net_paid_coverage":(withdrawals!=0.0).then(||(gross-tax)/withdrawals),"paid_dividends_by_month_cny":months,
                "withdrawal_dates":withdrawal_dates,"ending_receivable_cny":last.num("receivable_cny")?,"cash_bridge_residual_cny":bridge});
            if let Some(bps)=input.slippage_bps { activity["slippage_bps"]=json!(bps); activity["slippage_cny"]=json!(sum(&orders,"slippage_cny")?); }
            activity
        } else {
            let issues = read("corporate_action_issues")?;
            let affected = issues.iter().map(|r| r.yes("affects_positions")).collect::<std::result::Result<Vec<_>,_>>()?
                .into_iter().filter(|v| *v).count();
            if affected > 0 {
                if role == "base" { return Err(invalid()); }
                let mut unavailable = row.clone();
                unavailable["status"] = json!("unavailable");
                unavailable["reason"] = json!("held corporate action unresolved");
                unavailable["affected_events"] = json!(affected);
                self.summaries.push(unavailable);
                return Ok(());
            }
            let etf = metrics::numpy_sum(&fund_paid,|x|x);
            let taxes = sum(&equity, "dividend_tax_paid_cny")?;
            let average = sum(&equity, "nav_cny")? / n;
            if !vendor_events.is_empty() || (role=="base" && orders.iter().any(|r|
                r.text("ts_code").ok()!=Some("510880.SH") || r.int("fill_quantity").ok().is_none_or(|q|q<0))) { return Err(invalid()); }
            let mut report = metric(metrics::metrics(&returns).map_err(|_|invalid())?);
            let extra = json!({"start":dates.first(),"end":dates.last(),"initial_cash":input.initial_cash,"gross_cash":gross,
                "stock_gross":gross-etf,"etf_gross":etf,"tax_paid":taxes,"net_cash":gross-taxes,
                "potential_tax":last.num("potential_dividend_tax_cny")?,"pending_tax":last.num("dividend_tax_payable_cny")?,
                "receivable":last.num("receivable_cny")?,"cash_yield":(gross-taxes)/average,
                "funding_exposure":sum(&equity,"exposure")?/n,"turnover":sum(&equity,"traded_cny")?/average,
                "vendor_only_etf_payments":vendor_events.len()});
            report.as_object_mut().ok_or_else(invalid)?.extend(extra.as_object().ok_or_else(invalid)?.clone());
            json!({"status":"verified","metrics":report,"audit":audit})
        };
        let (main,sample) = self.cohorts.get(role).ok_or_else(invalid)?;
        if main == cohort || (sample == cohort && scenario == "normal") {
            let session_pnl = equity.iter().map(|r| Ok(metrics::stress_concentration::SessionPnl {
                trade_date:r.day("trade_date")?, daily_return:r.num("daily_return")?,
                ending_nav:r.num("nav_cny")?, paid_withdrawal:r.num("withdrawal_cny")?,
            })).collect::<Result<Vec<_>>>()?;
            self.stress.observe(role, scenario, input, &orders, &read("positions")?, &session_pnl,
                main==cohort, sample==cohort)?;
        }
        summary.as_object_mut().ok_or_else(invalid)?.extend(row.as_object().ok_or_else(invalid)?.clone());
        let key = (wire::text(row,"cohort").to_owned(),role.to_owned(),wire::text(row,"scenario").to_owned());
        if self.daily.insert(key,(dates,returns)).is_some() { return Err(invalid()); }
        self.summaries.push(summary);
        Ok(())
    }

    pub(crate) fn finish(self, evaluation: &mut Value, fire: bool) -> Result<()> {
        let mut pairs = Map::new();
        let mut activity = Map::new();
        let excluded: BTreeSet<_> = self.summaries.iter().filter(|r| r["status"] == "unavailable")
            .map(|r| (wire::text(r,"cohort"), wire::text(r,"role"), wire::text(r,"scenario"))).collect();
        for summary in &self.summaries {
            let role = wire::text(summary,"role");
            let cohort = wire::text(summary,"cohort");
            let scenario = wire::text(summary,"scenario");
            let key = format!("{role}/{cohort}/{scenario}");
            if fire { activity.insert(key.clone(),summary.clone()); }
            let peers = if fire {
                if role=="candidate" { continue; } vec![("candidate",role.to_string())]
            } else {
                if role=="base" || role.starts_with("control_") { continue; }
                vec![(role,"base".to_owned()),(role,format!("control_{role}"))]
            };
            let daily = |r: &str| self.daily.get(&(cohort.to_owned(), r.to_owned(), scenario.to_owned())).ok_or_else(invalid);
            for (candidate, peer) in peers {
                if !fire && (excluded.contains(&(cohort,candidate,scenario)) || excluded.contains(&(cohort,peer.as_str(),scenario))) {
                    pairs.insert(format!("{candidate}/{peer}/{cohort}/{scenario}"),
                        json!({"status":"unavailable","reason":"held corporate action unresolved"}));
                    continue;
                }
                let (dates, returns) = daily(candidate)?;
                let (peer_dates, peer_returns) = daily(&peer)?;
                let result = metrics::paired_metrics(dates,returns,peer_dates,peer_returns).map_err(|_|invalid())?;
                pairs.insert(format!("{candidate}/{peer}/{cohort}/{scenario}"),pair(result));
            }
        }
        evaluation["comparisons"]=Value::Object(pairs);
        evaluation["stress_reference"] = if excluded.is_empty() {
            self.stress.finish_cohorts(self.summaries.len(), &self.cohorts)?
        } else {
            json!({"schema":"qr-advisory-stress-v1","purpose":"research_reference_only","status":"unavailable",
                "reason":"The matrix contains accounts excluded for unresolved held corporate actions."})
        };
        evaluation["accounts"]=json!(self.summaries);
        if fire { evaluation["activity"]=Value::Object(activity); }
        Ok(())
    }
}
