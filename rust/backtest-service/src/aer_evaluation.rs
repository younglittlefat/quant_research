//! Evaluation and advisory stress from independently checked AER ledgers.
use crate::{aer_formation::Formation,aer_ledger_audit,metrics::{self,AdverseWindow,Metrics,StressRisk},wire};
use chrono::{DateTime,NaiveDate,Utc};
use serde_json::{json,Map,Value};
use std::{collections::{BTreeMap,BTreeSet},path::Path};

type Result<T> = std::result::Result<T,&'static str>;
fn text<'a>(row:&'a Value,key:&str)->Result<&'a str> {row[key].as_str().ok_or("aer_evaluation_schema")}
fn number(row:&Value,key:&str)->Result<f64> {row[key].as_f64().filter(|x|x.is_finite()).ok_or("aer_evaluation_schema")}
fn integer(row:&Value,key:&str)->Result<i64> {row[key].as_i64().ok_or("aer_evaluation_schema")}
fn metrics_value(v:Metrics)->Value {json!({"annual_return":v.annual_return,"annual_volatility":v.annual_volatility,
    "max_drawdown":v.max_drawdown,"sharpe":v.sharpe,"total_return":v.total_return,"sessions":v.sessions})}
fn risk_value(v:StressRisk)->Value {json!({"annual_return":v.annual_return,"annual_volatility":v.annual_volatility,
    "max_drawdown":v.max_drawdown,"total_return":v.total_return,"sessions":v.sessions})}
fn unavailable(reason:&str)->Value {json!({"status":"unavailable","reason":reason})}

struct Ledger {
    role:String,scenario:String,cohort:String,
    dates:Vec<String>,returns:Vec<f64>,daily:Vec<Value>,orders:Vec<Value>,holdings:Vec<Value>,actions:Vec<Value>,
    capacity:bool,
}

fn ledger(output:&Path,row:&Value,audit:&Value)->Result<Ledger> {
    let id=text(row,"computation_id")?;
    let account = row.get("account").unwrap_or(row);
    let checked = audit.get("account").unwrap_or(audit);
    if audit["computation_id"]!=id || ["role","cohort","scenario"].iter().any(|key| checked[*key]!=account[*key])
        || audit["audit"]["status"]!="passed" {return Err("aer_evaluation_scope");}
    let directory=output.join(id);let refs=&row["tables"];
    let daily=aer_ledger_audit::table(&directory,refs,"daily_equity")?;
    let orders=aer_ledger_audit::table(&directory,refs,"order_ledger")?;
    let holdings=aer_ledger_audit::table(&directory,refs,"holding_ledger")?;
    let actions=aer_ledger_audit::table(&directory,refs,"corporate_action_ledger")?;
    let dates=daily.iter().map(|row|text(row,"trade_date").map(str::to_owned)).collect::<Result<Vec<_>>>()?;
    let returns=daily.iter().map(|row|number(row,"daily_return")).collect::<Result<Vec<_>>>()?;
    Ok(Ledger {role:text(account,"role")?.to_owned(),scenario:text(account,"scenario")?.to_owned(),
        cohort:text(account,"cohort")?.to_owned(),dates,returns,daily,orders,holdings,actions,
        capacity:audit["audit"]["capacity"]["daily_adv_passed"].as_bool().ok_or("aer_evaluation_capacity")?})
}

fn concentration(book:&Ledger)->Result<Value> {
    use metrics::stress_concentration::{self,InstrumentPnl,SessionPnl};
    let dates=book.dates.iter().map(|day|NaiveDate::parse_from_str(day,"%Y-%m-%d").map_err(|_|"aer_evaluation_calendar"))
        .collect::<Result<Vec<_>>>()?;
    let indexes=book.dates.iter().enumerate().map(|(i,day)|(day.as_str(),i)).collect::<BTreeMap<_,_>>();
    let mut names=BTreeSet::new();
    for row in book.holdings.iter().chain(&book.orders) {names.insert(text(row,"ts_code")?.to_owned());}
    let names=names.into_iter().collect::<Vec<_>>();
    let codes=names.iter().enumerate().map(|(i,code)|(code.as_str(),i)).collect::<BTreeMap<_,_>>();
    let size=dates.len().checked_mul(names.len()).ok_or("aer_evaluation_schema")?;
    let mut value=vec![0.0;size];let mut shares=vec![0_i64;size];
    let mut notional=vec![0.0;size];let mut fees=vec![0.0;size];let mut dividends=vec![0.0;size];
    let index=|row:&Value|->Result<usize> {
        let day=*indexes.get(text(row,"trade_date")?).ok_or("aer_evaluation_calendar")?;
        let code=*codes.get(text(row,"ts_code")?).ok_or("aer_evaluation_schema")?;
        Ok(day*names.len()+code)
    };
    for row in &book.holdings {let i=index(row)?;value[i]+=number(row,"market_value_cny")?;shares[i]+=integer(row,"shares")?;}
    for row in &book.orders {
        let i=index(row)?;let quantity=integer(row,"filled_shares")?;
        if quantity!=0 {notional[i]+=quantity as f64*number(row,"execution_price")?;}
        fees[i]+=number(row,"commission_cny")?;
    }
    for row in &book.actions {
        if row["phase"]=="ex_receivable" && codes.contains_key(text(row,"ts_code")?) {
            let i=index(row)?;dividends[i]+=number(row,"entitlement_cny")?;
        }
    }
    let sessions=book.daily.iter().zip(&dates).map(|(row,day)|Ok(SessionPnl {trade_date:*day,
        ending_nav:number(row,"nav_cny")?,paid_withdrawal:0.0,daily_return:number(row,"daily_return")?}))
        .collect::<Result<Vec<_>>>()?;
    let mut contributions=Vec::new();
    for (i,day) in dates.iter().enumerate() {
        for (j,code) in names.iter().enumerate() {
            let k=i*names.len()+j;let previous=if i==0 {0.0} else {value[(i-1)*names.len()+j]};
            let pnl=value[k]-previous-notional[k]-fees[k]+dividends[k];
            if shares[k]!=0 || pnl!=0.0 {contributions.push(InstrumentPnl {trade_date:*day,instrument:Some(code),amount:pnl});}
        }
    }
    let result=stress_concentration::concentration(&sessions,&contributions).map_err(|_|"aer_evaluation_attribution")?;
    serde_json::to_value(result).map_err(|_|"aer_evaluation_schema")
}

fn ready_dates(formation:&Formation)->Result<BTreeSet<String>> {
    formation.dates().iter().zip(&formation.ready).filter(|(_,ready)|**ready).map(|(day,_)|
        DateTime::<Utc>::from_timestamp(day/1_000_000_000,0)
            .map(|d|d.date_naive().format("%Y-%m-%d").to_string()).ok_or("aer_evaluation_calendar"))
        .collect()
}

/// Recover the activity clock from the operator-pinned candidate formation receipt.
pub(crate) fn signed_ready_dates(raw:&[u8])->Result<BTreeSet<String>> {
    use parquet::file::reader::{FileReader, SerializedFileReader};
    use parquet::record::Field;
    let error = "aer_evaluation_formation_clock";
    let reader = SerializedFileReader::new(bytes::Bytes::copy_from_slice(raw)).map_err(|_|error)?;
    let mut previous = None;
    let mut ready = BTreeSet::new();
    for row in reader.get_row_iter(None).map_err(|_|error)? {
        let row = row.map_err(|_|error)?;
        let field = |key|row.get_column_iter().find_map(|(name,value)|(name==key).then_some(value));
        let stamp = match field("formation_date") {
            Some(Field::Date(day)) => i64::from(*day).checked_mul(86_400_000_000_000),
            Some(Field::TimestampMillis(ms)) => ms.checked_mul(1_000_000),
            Some(Field::TimestampMicros(us)) => us.checked_mul(1_000),
            Some(Field::Long(ns)) => Some(*ns),
            _ => None,
        }.ok_or(error)?;
        let Some(Field::Bool(active)) = field("risk_ready") else {return Err(error)};
        if stamp.rem_euclid(86_400_000_000_000)!=0 || previous.is_some_and(|prior| prior>=stamp) {
            return Err(error);
        }
        previous = Some(stamp);
        if *active {
            let day=DateTime::<Utc>::from_timestamp(stamp/1_000_000_000,0).ok_or(error)?;
            ready.insert(day.date_naive().to_string());
        }
    }
    if previous.is_none() {return Err(error);}
    Ok(ready)
}

/// Match a funded account to the AER reconstruction contract's frozen cost and execution clock.
pub(crate) fn formed_scenario(cost_bps: u16, execution_lag: usize, legacy: bool) -> Option<&'static str> {
    Some(match (cost_bps, execution_lag) {
        (5, 1) => "normal", (20, 1) if legacy => "cost", (10, 1) => "cost", (5, 2) => "delay", _ => return None,
    })
}

#[cfg(test)]
mod formation_clock_tests {
    use super::signed_ready_dates;
    use parquet::data_type::{BoolType, Int32Type, Int64Type};
    use parquet::file::writer::SerializedFileWriter;
    use parquet::schema::parser::parse_message_type;
    use std::sync::Arc;

    fn receipt(physical: &str, dates: &[i64]) -> Vec<u8> {
        let schema = format!("message receipt {{ REQUIRED {physical}; REQUIRED BOOLEAN risk_ready; }}");
        let mut writer = SerializedFileWriter::new(Vec::new(), Arc::new(parse_message_type(&schema).unwrap()),
            Default::default()).unwrap();
        let mut group = writer.next_row_group().unwrap();
        let mut column = group.next_column().unwrap().unwrap();
        if physical.starts_with("INT32") {
            let days: Vec<i32> = dates.iter().map(|&d| i32::try_from(d).unwrap()).collect();
            column.typed::<Int32Type>().write_batch(&days,None,None).unwrap();
        } else {
            column.typed::<Int64Type>().write_batch(dates,None,None).unwrap();
        }
        column.close().unwrap();
        let mut flag = group.next_column().unwrap().unwrap();
        let ready: Vec<_> = (0..dates.len()).map(|i| i==0).collect();
        flag.typed::<BoolType>().write_batch(&ready,None,None).unwrap();
        flag.close().unwrap();
        group.close().unwrap();
        writer.into_inner().unwrap()
    }

    #[test]
    fn signed_parquet_ready_clock_preserves_days_and_rejects_out_of_order_or_intraday_rows() {
        for (physical, day) in [("INT32 formation_date (DATE)",1i64),
            ("INT64 formation_date (TIMESTAMP_MILLIS)",86_400_000),
            ("INT64 formation_date (TIMESTAMP_MICROS)",86_400_000_000),
            ("INT64 formation_date (TIMESTAMP(NANOS,false))",86_400_000_000_000)] {
            let expected = ["1970-01-02".to_string()].into_iter().collect();
            assert_eq!(signed_ready_dates(&receipt(physical,&[day,2*day])).unwrap(),expected);
            assert!(signed_ready_dates(&receipt(physical,&[day,day])).is_err());
            assert!(signed_ready_dates(&receipt(physical,&[2*day,day])).is_err());
            if day>1 { assert!(signed_ready_dates(&receipt(physical,&[day+1])).is_err()); }
        }
    }
}

pub fn evaluate(plan:&Value,formation:&Formation,output:&Path,receipt:&Value,audited:&Value)->Result<Value> {
    if audited["status"]!="passed" || receipt["plan_sha256"]!=audited["plan_sha256"]
        || receipt["plan_sha256"]!=wire::hash(plan).map_err(|_|"aer_evaluation_scope")? {return Err("aer_evaluation_scope");}
    let rows=receipt["accounts"].as_array().ok_or("aer_evaluation_scope")?;
    let checks=audited["accounts"].as_array().filter(|x|x.len()==rows.len()).ok_or("aer_evaluation_scope")?;
    evaluate_checked_rows(output,rows,checks,&ready_dates(formation)?,&receipt["plan_sha256"])
}

pub(crate) fn evaluate_checked_rows(output:&Path,rows:&[Value],checks:&[Value],ready:&BTreeSet<String>,plan_hash:&Value)->Result<Value> {
    if rows.is_empty() || rows.len()!=checks.len() {return Err("aer_evaluation_scope");}
    let books=rows.iter().zip(checks).map(|(row,audit)|ledger(output,row,audit)).collect::<Result<Vec<_>>>()?;
    if books.iter().any(|book|book.cohort!=books[0].cohort) {return Err("aer_evaluation_scope");}
    let mut activity=Map::new();let mut comparisons=Map::new();
    let mut risks=BTreeMap::new();
    for book in &books {
        let risk=metrics::stress_risk(&book.dates,&book.returns).map_err(|_|"aer_evaluation_metrics")?;
        risks.insert((book.role.clone(),book.scenario.clone()),risk);
        let mut filled=0usize;let mut assets=BTreeMap::<String,usize>::new();
        for order in &book.orders {
            if integer(order,"filled_shares")?==0 {continue;} filled+=1;
            if book.role=="deployed" || ready.contains(text(order,"signal_date")?) {
                *assets.entry(text(order,"ts_code")?.to_owned()).or_default()+=1;
            }
        }
        let fees=book.daily.iter().map(|x|number(x,"commission_cny")).collect::<Result<Vec<_>>>()?;
        let cash=book.daily.iter().map(|x|number(x,"cash_weight")).collect::<Result<Vec<_>>>()?;
        activity.insert(format!("{}/{}",book.role,book.scenario),json!({"filled_orders":filled,
            "commission_cny":metrics::numpy_sum(&fees,|x|x),"mean_cash_fraction":metrics::numpy_sum(&cash,|x|x)/cash.len() as f64,
            "ready_day_fills_by_asset":assets,"capacity_passed":book.capacity}));
        if book.role!="candidate" {
            let candidate=books.iter().find(|x|x.role=="candidate" && x.scenario==book.scenario).ok_or("aer_evaluation_scope")?;
            let pair=metrics::paired_metrics(&candidate.dates,&candidate.returns,&book.dates,&book.returns)
                .map_err(|_|"aer_evaluation_metrics")?;
            comparisons.insert(format!("{}/{}",book.role,book.scenario),json!({"candidate":metrics_value(pair.candidate),
                "control":metrics_value(pair.control),"annual_return_gap":pair.annual_return_gap,
                "volatility_increment":pair.volatility_increment,"drawdown_increment":pair.drawdown_increment}));
        }
    }
    let mut roles=Map::new();
    for normal in books.iter().filter(|book|book.scenario=="normal") {
        let risk=*risks.get(&(normal.role.clone(),"normal".to_owned())).ok_or("aer_evaluation_scope")?;
        let window=match metrics::adverse_window(&normal.dates,&normal.returns).map_err(|_|"aer_evaluation_metrics")? {
            AdverseWindow::Available {sessions,start,end,total_return}=>json!({"status":"available","sessions":sessions,
                "start":start,"end":end,"total_return":total_return}),
            AdverseWindow::Unavailable {reason}=>unavailable(reason),
        };
        let mut variants=Map::new();
        for other in books.iter().filter(|book|book.role==normal.role && book.scenario!="normal") {
            if other.dates!=normal.dates {return Err("aer_evaluation_calendar");}
            let other_risk=*risks.get(&(other.role.clone(),other.scenario.clone())).ok_or("aer_evaluation_scope")?;
            let gap=metrics::stress_gaps(&other_risk,&risk);
            variants.insert(other.scenario.clone(),json!({"metrics":risk_value(other_risk),"delta":{
                "annual_return":gap.annual_return,"annual_volatility":gap.annual_volatility,"max_drawdown":gap.max_drawdown}}));
        }
        roles.insert(normal.role.clone(),json!({"cohort":normal.cohort,"normal":risk_value(risk),"verified_scenarios":variants,
            "worst_realized_20_sessions":window,"sector_concentration":unavailable("no frozen industry mapping for this account"),
            "concentration":concentration(normal)?,"execution_cohort":normal.cohort,
            "execution":unavailable("runner does not expose native execution injection")}));
    }
    let stress=json!({"schema":"qr-advisory-stress-v1","purpose":"research_reference_only",
        "approved_accounts":rows.len(),"roles":roles,"attribution_unit":"traded_instrument_no_fund_lookthrough",
        "risk_basis":"all recorded sessions; 252 sessions/year; signed drawdown; native funding-adjusted returns",
        "sample_basis":"latest independent year if present; first/middle/last fill days; one buy per day; most frequent buy instrument",
        "concentration_basis":"account currency; yearly top positive net instrument PnL / sum of positive net instrument PnLs"});
    Ok(json!({"schema":"qr-aer-reconstruction-evaluation-v1","plan_sha256":plan_hash,
        "comparisons":comparisons,"activity":activity,"stress_reference":stress,
        "limitations":["original financial-table comparison and service signing remain separate"]}))
}
