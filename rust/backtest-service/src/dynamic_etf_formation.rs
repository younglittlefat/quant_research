//! Engineering-only retrospective passive formation from the pinned provider packet.
use crate::{error::{Error, Result}, wire};
use serde::Deserialize;
use serde_json::Value;
use std::{collections::{BTreeMap, BTreeSet}, io::{Cursor, Read}};
use zip::ZipArchive;

pub(crate) type Targets = BTreeMap<String, BTreeMap<String, f64>>;

// Engineering source admission. A different vintage must be measured and admitted separately.
pub(crate) const SOURCE: &str = "987da1b89c5035e95672e6fc120ba20dd46689c4a915435939d4212268a81bad";
pub(crate) const SOURCE_BYTES: usize = 58_609_768;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Contract {
    pub schema: String,
    pub source_ref: Value,
    pub program_sha256: String,
    pub passive: String,
    pub formation_step: usize,
    pub targets: Targets,
}

fn invalid() -> Error { Error::bad("engineering_etf_vintage_formation_differs") }

pub(crate) fn program_hash() -> String {
    wire::sha256(include_bytes!("dynamic_etf_formation.rs"))
}

type Packet<'a> = ZipArchive<Cursor<&'a [u8]>>;

fn zip(bytes: &[u8]) -> Result<Packet<'_>> {
    ZipArchive::new(Cursor::new(bytes)).map_err(|_| invalid())
}

fn member(packet: &mut Packet<'_>, name: &str) -> Result<Vec<u8>> {
    let mut entry = packet.by_name(name).map_err(|_| invalid())?;
    if entry.size() > 32_000_000 { return Err(invalid()); }
    let mut bytes = Vec::new();
    entry.read_to_end(&mut bytes).map_err(|_| invalid())?;
    Ok(bytes)
}

fn json(bytes: &[u8]) -> Result<Value> { serde_json::from_slice(bytes).map_err(|_| invalid()) }

fn array(v: &Value) -> Result<&Vec<Value>> { v.as_array().ok_or_else(invalid) }
fn string(v: &Value) -> Result<&str> { v.as_str().ok_or_else(invalid) }

fn source_member(packet: &mut Packet<'_>, versions: &Value, name: &str) -> Result<Vec<u8>> {
    let data = member(packet, &format!("raw/{name}"))?;
    let pinned = &versions[name];
    if pinned["bytes"] != data.len() || pinned["sha256"] != wire::sha256(&data) { return Err(invalid()); }
    Ok(data)
}

fn page(archive: &mut Packet<'_>, entry: &Value) -> Result<Value> {
    let raw = member(archive, string(&entry["member"])?)?;
    if entry["bytes"] != raw.len() || entry["sha256"] != wire::sha256(&raw) { return Err(invalid()); }
    let body = json(&raw)?;
    if body["code"] != 0 || body["data"]["fields"] != entry["fields"]
        || entry["rows"] != array(&body["data"]["items"])?.len() { return Err(invalid()); }
    Ok(body)
}

fn field(body: &Value, key: &str) -> Result<usize> {
    array(&body["data"]["fields"])?.iter().position(|v| v == key).ok_or_else(invalid)
}

fn calendar(packet: &mut Packet<'_>, versions: &Value) -> Result<Vec<String>> {
    let raw = source_member(packet, versions, "master.zip")?;
    let mut archive = zip(&raw)?;
    let pages = json(&member(&mut archive, "pages.json")?)?;
    let mut calendars = Vec::new();
    for p in array(&pages)?.iter().filter(|p| p["api"] == "trade_cal") {
        let body = page(&mut archive, p)?;
        let col = field(&body, "cal_date")?;
        let mut dates = array(&body["data"]["items"])?.iter().map(|r| string(&r[col]).map(str::to_owned))
            .collect::<Result<Vec<_>>>()?;
        dates.sort();
        if !dates.windows(2).all(|w| w[0] < w[1]) { return Err(invalid()); }
        calendars.push(dates);
    }
    if calendars.len()!=2 || calendars[0]!=calendars[1] { return Err(invalid()); }
    Ok(calendars.remove(0))
}

#[derive(Default, Clone, Copy)]
struct Bar { close: Option<f64>, amount: Option<f64>, vol: Option<f64>, factor: Option<f64> }

fn bars(raw: &[u8], code: &str, index: &BTreeMap<&str,usize>) -> Result<Vec<Bar>> {
    let mut result = vec![Bar::default(); index.len()];
    let mut archive = zip(raw)?;
    let pages = json(&member(&mut archive,"pages.json")?)?;
    for p in array(&pages)? {
        let daily = match p["api"].as_str() {
            Some("fund_daily") => true, Some("fund_adj") => false, _ => continue,
        };
        let body = page(&mut archive,p)?;
        let day = field(&body,"trade_date")?;
        let symbol = field(&body,"ts_code")?;
        let price = field(&body, if daily {"close"} else {"adj_factor"})?;
        let amount = if daily { field(&body,"amount")? } else { 0 };
        let vol = if daily { field(&body,"vol")? } else { 0 };
        for row in array(&body["data"]["items"])? {
            if row[symbol] != code { return Err(invalid()); }
            let i = *index.get(string(&row[day])?).ok_or_else(invalid)?;
            let b = &mut result[i];
            if daily {
                if b.close.is_some() { return Err(invalid()); }
                b.close=row[price].as_f64(); b.amount=row[amount].as_f64(); b.vol=row[vol].as_f64();
            } else {
                if b.factor.is_some() { return Err(invalid()); }
                b.factor=row[price].as_f64();
            }
        }
    }
    Ok(result)
}

fn liquidity(series: &[Bar], i: usize) -> Option<f64> {
    if i < 60 || series[i].vol? <= 0. { return None; }
    let mut amounts = [0.;20];
    for (dst,b) in amounts.iter_mut().zip(&series[i-19..=i]) { *dst = b.amount?; }
    amounts.sort_by(f64::total_cmp);
    let median = (amounts[9]+amounts[10])*0.5;
    if median < 10_000. { return None; }
    let mut mean = 0.;
    let mut variance = 0.;
    let mut previous: Option<f64> = None;
    for (n,b) in series[i-60..=i].iter().enumerate() {
        let price = b.close? * b.factor?;
        if price<=0. { return None; }
        let log = price.ln();
        if let Some(old) = previous {
            let ret = log-old;
            let delta = ret-mean;
            mean += delta/n as f64;
            variance += delta*(ret-mean);
        }
        previous = Some(log);
    }
    ((variance/60.0_f64).sqrt()>=0.003).then_some(median)
}

fn weights(scores: &[(String,f64)], top: usize) -> BTreeMap<String,f64> {
    let seats = top.min(scores.len());
    let mut start=0;
    let mut result=BTreeMap::new();
    while start<seats {
        let end=start+scores[start..].partition_point(|row|row.1==scores[start].1);
        let weight=(end.min(seats)-start) as f64/((end-start)*seats) as f64;
        for (code,_) in &scores[start..end] { result.insert(code.clone(),weight); }
        start=end;
    }
    result
}

pub(crate) type Grid = BTreeMap<String,Vec<(String,f64)>>;

pub(crate) fn eligibility_grid(bytes: &[u8], sessions: &[String], step: usize) -> Result<Grid> {
    if !matches!(step,1|3|5|20) || sessions.len()<2 { return Err(invalid()); }
    let mut packet=zip(bytes)?;
    let metadata=json(&member(&mut packet,"metadata.json")?)?;
    let versions=&metadata["source_versions"];
    let dates=calendar(&mut packet,versions)?;
    let index: BTreeMap<_,_>=dates.iter().enumerate().map(|(i,d)|(d.as_str(),i)).collect();
    let positions = sessions.iter().map(|s|index.get(s.replace('-', "").as_str()).copied().ok_or_else(invalid))
        .collect::<Result<Vec<_>>>()?;
    if !positions.windows(2).all(|w|w[1]==w[0]+1) { return Err(invalid()); }
    let grid: Vec<_>=positions[..sessions.len()-1].iter().copied().step_by(step).collect();
    let mut scores=vec![Vec::new();grid.len()];
    let directory=json(&member(&mut packet,"directory.json")?)?;
    let rows=array(&directory)?;
    let mut codes=BTreeSet::new();
    if rows.len()!=1878 || rows.iter().filter(|r|r["list_status"]=="D").count()!=131
        || versions.as_object().is_none_or(|v|v.len()!=1879) { return Err(invalid()); }
    for row in rows {
        let code=string(&row["ts_code"])?;
        if !codes.insert(code) { return Err(invalid()); }
        let raw=source_member(&mut packet,versions,&format!("{code}.zip"))?;
        let Some(list)=row["list_date"].as_str() else { continue };
        let mature=dates.partition_point(|s|s.as_str()<list)+62;
        let series=bars(&raw,code,&index)?;
        for (j,&day) in grid.iter().enumerate() {
            if day<mature || row["delist_date"].as_str().is_some_and(|end|dates[day].as_str()>=end) { continue; }
            if let Some(value)=liquidity(&series,day) { scores[j].push((code.to_owned(),value)); }
        }
    }
    for row in &mut scores { row.sort_by(|a,b|b.1.total_cmp(&a.1)); }
    Ok(sessions.iter().step_by(step).cloned().zip(scores).collect())
}

pub(crate) fn re_form(grid: &Grid, contract: &Contract) -> Result<Targets> {
    let top = match contract.passive.as_str() {
        "Passive-Top20-Liq" => 20, "Passive-Full-Equal" => usize::MAX, _ => return Err(invalid()),
    };
    let targets=grid.iter().map(|(day,scores)|(day.clone(),weights(scores,top))).collect();
    if targets != contract.targets { return Err(invalid()); }
    Ok(targets)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn boundary_ties_share_slots_and_low_volatility_never_ranks() {
        assert_eq!(weights(&[("a".into(),3.),("b".into(),2.),("c".into(),2.)],2),
            BTreeMap::from([("a".into(),0.5),("b".into(),0.25),("c".into(),0.25)]));
        let mut rows=vec![Bar{close:Some(10.),factor:Some(1.),vol:Some(1.),amount:Some(10100.)};65];
        assert_eq!(liquidity(&rows,60),None);
        rows[56].close=Some(11.);
        assert_eq!(liquidity(&rows,60),Some(10100.));
        rows[15].factor=None;
        assert_eq!(liquidity(&rows,60),None);
    }
}

