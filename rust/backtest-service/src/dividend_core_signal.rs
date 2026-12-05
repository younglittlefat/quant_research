//! DCS v1 monthly signal formation from frozen, point-in-time ETF inputs.
//! Account funding and service admission are separate components.

use crate::trend_signal_rolling;
use crate::stock_cash_account::Target;
use chrono::{Datelike, Months, NaiveDate};
use serde_json::{json,Value};
use std::collections::BTreeMap;

type Result<T> = std::result::Result<T, &'static str>;
const CORE: &str = "510880.SH";
const ALT: &str = "515180.SH";

#[derive(Clone)]
struct Event {
    code: String, id: String, visible: NaiveDate, record: NaiveDate,
    ex: NaiveDate, pay: NaiveDate, amount: f64,
}

fn date(value: &Value) -> Result<NaiveDate> {
    let raw = value.as_str().ok_or("dcs_invalid_history")?;
    let day = NaiveDate::parse_from_str(raw,"%Y-%m-%d").map_err(|_| "dcs_invalid_history")?;
    if day.format("%Y-%m-%d").to_string()!=raw { return Err("dcs_invalid_history"); }
    Ok(day)
}
fn string<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    value[key].as_str().filter(|s|!s.is_empty()).ok_or("dcs_invalid_history")
}
fn finite(value: &Value) -> Result<f64> {
    value.as_f64().filter(|v|v.is_finite()).ok_or("dcs_invalid_history")
}
fn offset(day: NaiveDate, months: u32) -> Result<NaiveDate> {
    day.checked_sub_months(Months::new(months)).ok_or("dcs_invalid_history")
}
fn higher(left: Option<f64>, right: Option<f64>) -> bool {
    match (left,right) {
        (Some(l),Some(r)) if l.is_finite() && r.is_finite() => r > l && (r-l).abs() > 1e-12 + 1e-12*r.abs(),
        _ => false,
    }
}

fn total_return(days: &[NaiveDate], prices: &[Option<f64>], events: &[Event], code: &str) -> Vec<Option<f64>> {
    let mut rights = BTreeMap::<NaiveDate,Vec<&Event>>::new();
    for event in events.iter().filter(|e|e.code==code) { rights.entry(event.record).or_default().push(event); }
    let mut pending: Vec<(&str,NaiveDate,NaiveDate,f64)> = Vec::new();
    let (mut units,mut cash) = (0.0_f64,0.0_f64);
    let mut out = Vec::with_capacity(days.len());
    for (day,price) in days.iter().zip(prices) {
        let mut remaining = Vec::with_capacity(pending.len());
        for (id,ex,pay,amount) in pending {
            if pay <= *day { cash += amount; } else { remaining.push((id,ex,pay,amount)); }
        }
        pending = remaining;
        if let Some(price) = price {
            if units == 0.0 { units=1.0; }
            units += cash / price;
            cash = 0.0;
        }
        let amount_due = pending.iter().filter(|(_,ex,_,_)|ex<=day).map(|(_,_,_,amount)|*amount).sum::<f64>();
        out.push(price.map(|price|units*price+amount_due));
        if let Some(credited) = rights.get(day) {
            for event in credited { pending.push((&event.id,event.ex,event.pay,units*event.amount)); }
        }
    }
    out
}

fn rolling(values: &[Option<f64>], window: usize) -> Vec<Option<f64>> {
    // A missing observation breaks completeness; each contiguous finite run
    // uses pandas' compensated rolling mean in the existing shared component.
    let mut output = vec![None;values.len()];
    let mut start = 0;
    while start < values.len() {
        while start < values.len() && values[start].is_none() { start += 1; }
        let mut end=start;
        while end < values.len() && values[end].is_some() { end += 1; }
        if end>start {
            let segment = values[start..end].iter().map(|v|v.unwrap()).collect::<Vec<_>>();
            output[start..end].copy_from_slice(&trend_signal_rolling::rolling_mean(&segment,window));
        }
        start=end;
    }
    output
}

fn paid(events: &[Event], code: &str, day: NaiveDate, months: u32) -> Result<f64> {
    let since=offset(day,months)?;
    Ok(events.iter().filter(|event|event.code==code && since<event.pay && event.pay<=day && event.visible<=day)
        .map(|event|event.amount).sum())
}

fn quartile(values: &[Option<f64>], end: usize) -> Option<f64> {
    if end<36 { return None; }
    let mut window=values[end-36..end].iter().copied().collect::<Option<Vec<_>>>()?;
    window.sort_by(|a,b|a.total_cmp(b));
    let left=window[8];let right=window[9];
    Some(left+(right-left)*0.75)
}

/// Form all eight choices and their observable facts for the frozen DCS v1
/// two-ETF history. Share conversions are not present in that contract.
pub fn form(history: &Value) -> Result<Vec<Value>> {
    let days=history["sessions"].as_array().filter(|v|!v.is_empty()).ok_or("dcs_invalid_history")?
        .iter().map(date).collect::<Result<Vec<_>>>()?;
    if days.windows(2).any(|w|w[0]>=w[1]) || !history["conversions"].as_array().is_some_and(|v|v.is_empty()) {
        return Err("dcs_invalid_history");
    }
    let mut prices=BTreeMap::<&str,Vec<Option<f64>>>::new();
    for code in [CORE,ALT] {
        let rows=history["close"][code].as_array().filter(|v|v.len()==days.len()).ok_or("dcs_invalid_history")?;
        let mut values=Vec::with_capacity(rows.len());
        for value in rows {
            if value.is_null() { values.push(None); }
            else { let v=finite(value)?; if v<=0.0 { return Err("dcs_invalid_history"); } values.push(Some(v)); }
        }
        let first=values.iter().position(Option::is_some).unwrap_or(values.len());
        if values[first..].iter().any(Option::is_none) { return Err("dcs_internal_quote_gap_unsupported"); }
        prices.insert(code,values);
    }
    let coverage = [CORE,ALT].iter().map(|code|Ok((*code,date(&history["cash_history_start"][*code])?)))
        .collect::<Result<BTreeMap<_,_>>>()?;
    let mut events=Vec::new();
    for row in history["distributions"].as_array().ok_or("dcs_invalid_history")? {
        let code=string(row,"code")?;
        if ![CORE,ALT].contains(&code) { return Err("dcs_invalid_history"); }
        let event=Event { code:code.to_owned(),id:string(row,"id")?.to_owned(),visible:date(&row["visible"])?,
            record:date(&row["record"])?,ex:date(&row["ex"])?,pay:date(&row["pay"])?,amount:finite(&row["amount"])? };
        if event.amount<=0.0 || event.visible>event.record || event.record>=event.ex || event.ex>event.pay {
            return Err("dcs_invalid_history");
        }
        events.push(event);
    }
    let totals = [CORE,ALT].iter().map(|code|(*code,total_return(&days,&prices[code],&events,code))).collect::<BTreeMap<_,_>>();
    let mut relative=BTreeMap::new();
    let mut downside=BTreeMap::new();
    for code in [CORE,ALT] {
        let total=&totals[code];
        let returns=(0..days.len()).map(|i|if i==0 {None} else {
            total[i].zip(total[i-1]).and_then(|(a,b)|(b!=0.0).then_some(a/b-1.0))
        }).collect::<Vec<_>>();
        let relative_values=(0..days.len()).map(|i| {
            if i<126 || returns[i-125..=i].iter().any(Option::is_none) { return None; }
            total[i].zip(total[i-126]).and_then(|(a,b)|(b!=0.0).then_some(a/b-1.0))
        }).collect::<Vec<_>>();
        let squared=returns.iter().map(|v|v.map(|r|r.min(0.0).powi(2))).collect::<Vec<_>>();
        relative.insert(code,relative_values);
        downside.insert(code,rolling(&squared,63).into_iter().map(|v|v.map(f64::sqrt)).collect::<Vec<_>>());
    }
    let months=(0..days.len()).filter(|i|*i+1==days.len() || days[*i].year()!=days[*i+1].year()
        || days[*i].month()!=days[*i+1].month()).collect::<Vec<_>>();
    let monthly_total=months.iter().map(|i|totals[CORE][*i]).collect::<Vec<_>>();
    let trend=rolling(&monthly_total,10);
    let mut yields=Vec::with_capacity(months.len());
    let mut paid_by_month=BTreeMap::<&str,Vec<Option<f64>>>::new();
    for code in [CORE,ALT] {
        let mut paid_values=Vec::with_capacity(months.len());
        for &i in &months {
            paid_values.push(if offset(days[i],12)?>=coverage[code] {Some(paid(&events,code,days[i],12)?)} else {None});
        }
        paid_by_month.insert(code,paid_values);
    }
    for (m,&i) in months.iter().enumerate() {
        yields.push(paid_by_month[CORE][m].zip(prices[CORE][i]).map(|(v,p)|v/p));
    }
    let mut result=Vec::with_capacity(months.len());
    for (m,&i) in months.iter().enumerate() {
        let day=days[i];
        let eligible=prices[ALT][i].is_some() && events.iter().any(|e|e.code==ALT && e.pay<=day && e.visible<=day);
        let mut growth=BTreeMap::new();
        for code in [CORE,ALT] {
            let recent=paid_by_month[code][m];
            let earlier=recent.map(|v|paid(&events,code,day,24).map(|twice|twice-v)).transpose()?;
            let enough=offset(day,24)?>=coverage[code];
            growth.insert(code,recent.zip(earlier).and_then(|(a,b)|(enough && a>0.0 && b>0.0).then_some(a/b-1.0)));
        }
        let select=|predicate:bool| if eligible && predicate {ALT} else {CORE};
        let prior=quartile(&yields,m);
        let choices=json!({
            "relative_total_return_126":select(higher(relative[CORE][i],relative[ALT][i])),
            "downside_rms_63":select(higher(downside[ALT][i],downside[CORE][i])),
            "paid_cash_growth_12_24":select(higher(growth[CORE],growth[ALT])),
            "total_return_trend_10_months":if higher(totals[CORE][i],trend[m]) {"cash"} else {CORE},
            "paid_yield_previous_36_months_q25":if higher(yields[m],prior) {"cash"} else {CORE},
            "static_dual_etf":select(true),"static_cash":"cash","base":CORE
        });
        let scores=json!({
            "relative_total_return_126":{(CORE):relative[CORE][i],(ALT):relative[ALT][i]},
            "downside_rms_63":{(CORE):downside[CORE][i],(ALT):downside[ALT][i]},
            "paid_cash_growth_12_24":{(CORE):growth[CORE],(ALT):growth[ALT]},
            "total_return_trend_10_months":{"close":totals[CORE][i],"mean":trend[m]},
            "paid_yield_previous_36_months_q25":{"yield":yields[m],"quartile":prior}
        });
        result.push(json!({"formation_date":day.format("%Y-%m-%d").to_string(),
            "alternate_eligible":eligible,"choices":choices,"scores":scores}));
    }
    Ok(result)
}

/// Translate the monthly formation into the admitted core/satellite requests.
/// The complete history is retained; the account selects its execution window.
pub fn targets(rows: &[Value], mechanism: &str, core_weight: f64) -> Result<Vec<Target>> {
    if !matches!(mechanism, "relative_total_return_126" | "downside_rms_63" |
        "paid_cash_growth_12_24" | "total_return_trend_10_months" |
        "paid_yield_previous_36_months_q25" | "static_dual_etf" | "static_cash" | "base")
        || !core_weight.is_finite() || !(0.0..1.0).contains(&core_weight) {
        return Err("dcs_invalid_target_contract");
    }
    let mut result=Vec::with_capacity(rows.len()*2);
    let mut previous=None;
    for row in rows {
        let day=date(&row["formation_date"])?;
        if previous.is_some_and(|before|before>=day) { return Err("dcs_invalid_target_order"); }
        previous=Some(day);
        let day=day.format("%Y-%m-%d").to_string();
        let choice=row["choices"][mechanism].as_str().ok_or("dcs_missing_target_choice")?;
        if !matches!(choice, CORE | ALT | "cash") { return Err("dcs_invalid_target_choice"); }
        result.push(Target { formation_date:day.clone(),ts_code:CORE.to_owned(),
            target_weight:if choice==CORE {1.0} else {core_weight},priority:Some(0) });
        if choice==ALT {
            result.push(Target { formation_date:day,ts_code:ALT.to_owned(),
                target_weight:1.0-core_weight,priority:Some(1) });
        }
    }
    Ok(result)
}
