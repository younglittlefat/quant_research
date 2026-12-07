//! Frozen, authenticated dividend-search inputs for the shared cash engine.
//! The old signed formation is an engineering witness, not a new signal.
use super::*;

const SOURCE: &str = "8ebe40421b30e4a594fc3f5413ec6c7a2be682b6aad5f62503f6c0304e11a64b";
const PACKET: &str = "2cc2d857801380e8518efb6570e82a07fc891849d17c06e18d500613bd2de54a";
type Archive<'a> = zip::ZipArchive<Cursor<&'a [u8]>>;

fn archive_error(error: zip::result::ZipError) -> MarketError {
    invalid(format!("Dividend source archive: {error}"))
}
fn read_member(archive: &mut Archive<'_>, name: &str) -> Result<Vec<u8>> {
    let mut file=archive.by_name(name).map_err(archive_error)?;
    if file.is_dir() || file.size()>64*1024*1024 { return Err(invalid("Dividend archive member exceeds its bound")); }
    let mut data=Vec::with_capacity(file.size() as usize);
    file.read_to_end(&mut data).map_err(|error|invalid(format!("Dividend archive read: {error}")))?;
    Ok(data)
}
fn source_member(archive: &mut Archive<'_>, manifest: &Value, name: &str) -> Result<Vec<u8>> {
    let expected=as_text(&manifest["files"][name])?;
    if !hex_hash(expected) { return Err(invalid("Invalid dividend source member digest")); }
    let raw=read_member(archive,name)?;
    if digest(&raw)!=expected { return Err(invalid(format!("Dividend source member changed: {name}"))); }
    Ok(raw)
}
fn optional_text<'a>(row: &'a Row, name: &str) -> Result<Option<&'a str>> {
    match column(row,name)? { Field::Null=>Ok(None),Field::Str(value) if value.is_empty()=>Ok(None),
        Field::Str(value)=>Ok(Some(value)),_=>Err(invalid(format!("Invalid text column: {name}"))) }
}
fn formation_rows(raw: &[u8], reference: &SourceRef, role: &str) -> Result<Vec<Target>> {
    reference.check(raw,"signed dividend formation")?;
    let mut targets=Vec::new();
    read_rows(raw,|row| {
        if text(&row,"role")? != role { return Ok(()); }
        let priority=match column(&row,"priority")? { Field::Long(value) if *value>=0=>*value as usize,
            _=>return Err(invalid("Invalid dividend formation priority")) };
        targets.push(Target { formation_date:parquet_date(&row,"formation_date")?.to_string(),
            ts_code:text(&row,"ts_code")?.to_owned(),target_weight:number(&row,"target_weight")?,priority:Some(priority) });
        Ok(())
    })?;
    if targets.is_empty() { return Err(invalid("Signed dividend formation has no requested role")); }
    Ok(targets)
}

/// Extract a role from a previously authenticated signed formation. The caller
/// must verify that this reference belongs to the original signed bundle.
pub fn dividend_search_targets(raw: &[u8], reference: &SourceRef, role: &str) -> Result<Vec<Target>> {
    formation_rows(raw,reference,role)
}

fn opening_suspension(timing: Option<&str>) -> bool {
    let Some(timing)=timing.filter(|text|!text.trim().is_empty()) else { return true; };
    let bytes=timing.as_bytes();
    fn integer(bytes:&[u8], mut i:usize, min:usize,max:usize)->Option<(usize,usize)> {
        let start=i;let mut value=0;
        while i<bytes.len() && i-start<max && bytes[i].is_ascii_digit() {
            value=value*10+usize::from(bytes[i]-b'0');i+=1;
        }
        (i-start>=min).then_some((value,i))
    }
    fn interval(bytes:&[u8],start:usize)->Option<(usize,usize,usize,usize,usize)> {
        let (hour,mut i)=integer(bytes,start,1,2)?;
        if bytes.get(i)!=Some(&b':') {return None} i+=1;
        let (minute,j)=integer(bytes,i,2,2)?;i=j;
        while bytes.get(i).is_some_and(u8::is_ascii_whitespace) {i+=1;}
        if bytes.get(i)!=Some(&b'-') {return None} i+=1;
        while bytes.get(i).is_some_and(u8::is_ascii_whitespace) {i+=1;}
        let (end_hour,j)=integer(bytes,i,1,2)?;i=j;
        if bytes.get(i)!=Some(&b':') {return None} i+=1;
        let (end_minute,end)=integer(bytes,i,2,2)?;
        Some((hour,minute,end_hour,end_minute,end))
    }
    let mut start=0;
    while start<bytes.len() {
        if let Some((hour,minute,end_hour,end_minute,end))=interval(bytes,start) {
            if (hour,minute)<=(9,30) && (9,30)<(end_hour,end_minute) {return true;}
            // Python findall consumes the entire first match; a later scan
            // must not restart at the second digit of an already matched hour.
            start=end;
        } else {start+=1;}
    }
    false
}

#[cfg(test)]
mod tests {
    use super::opening_suspension;
    #[test]
    fn suspension_intervals_match_nonoverlapping_python_search() {
        assert!(opening_suspension(None));
        assert!(opening_suspension(Some("  ")));
        assert!(opening_suspension(Some("09:30-10:00")));
        assert!(opening_suspension(Some("13:00-13:10, 9:30-9:40")));
        assert!(!opening_suspension(Some("11:17-11:27")));
        assert!(!opening_suspension(Some("09:31-09:41")));
        assert!(!opening_suspension(Some("13:00-15:00")));
        assert!(!opening_suspension(Some("unknown")));
    }
}

fn session_halts(timing: Option<&str>, quote: &Quote) -> (bool, bool) {
    let opening = opening_suspension(timing);
    let missing_bar = quote.close.is_none() || quote.volume.is_none_or(|volume| volume == 0.);
    (opening, missing_bar)
}

#[cfg(test)]
mod halt_tests {
    use super::*;
    #[test]
    fn afternoon_halt_is_never_an_opening_halt() {
        let mut quote = empty_quote();
        quote.open = Some(10.4);
        for volume in [Some(100.), Some(0.), None] {
            quote.volume = volume;
            assert_eq!(session_halts(Some("13:00-15:00"), &quote), (false, true));
            assert_eq!(session_halts(Some("09:00-15:00"), &quote), (true, true));
        }
    }
}

fn value_date(value: &Value) -> Result<String> { Ok(day(value)?.to_string()) }
fn normalized_event(mut row: Value) -> Result<Value> {
    for name in ["record_date","ex_date","pay_date","pay_session","share_available_date"] {
        normalize_date_field(&mut row,name,true)?;
    }
    Ok(row)
}
fn issue_row(row: &Value) -> Result<Issue> {
    let mut projected=Map::new();
    for key in ["event_id","ts_code","record_date","ex_date","pay_date","error","source_ref","exposure_basis"] {
        projected.insert(key.to_owned(),row.get(key).cloned().unwrap_or(Value::Null));
    }
    let mut value=Value::Object(projected);
    for key in ["record_date","ex_date","pay_date"] {normalize_date_field(&mut value,key,true)?;}
    serde_json::from_value(value).map_err(|error|invalid(format!("Invalid dividend issue: {error}")))
}
fn source_actions(events: Value, notices: Value, wanted: &BTreeSet<String>) -> Result<Vec<Action>> {
    let mut conversions=BTreeMap::new();
    for notice in array(&notices["share_actions"])? {
        if notice["investor_rounding"]!="ceil_funded_by_manager" || !notice["confirmation"].is_object() {continue}
        let ratio=as_text(&notice["post_split_shares_per_old_share"])?.parse::<f64>()
            .map_err(|_|invalid("Invalid dividend conversion ratio"))?;
        if ratio>=1.0 {continue}
        let key=(as_text(&notice["ts_code"])?.to_owned(),value_date(&notice["effective_date"])?);
        if conversions.insert(key,notice.clone()).is_some() {return Err(invalid("Repeated dividend conversion notice"));}
    }
    let mut actions=Vec::new();
    for source in array(&events)? {
        let code=as_text(&source["ts_code"])?;
        if !wanted.contains(code) {continue}
        let mut event=normalized_event(source.clone())?;
        let key=(code.to_owned(),as_text(&event["ex_date"])?.to_owned());
        if let Some(notice)=conversions.get(&key) {
            let old=event["share_ratio"].as_f64().ok_or_else(||invalid("Invalid dividend share ratio"))?;
            if old<0.0 {
                let ratio=as_text(&notice["post_split_shares_per_old_share"])?.parse::<f64>()
                    .map_err(|_|invalid("Invalid dividend conversion ratio"))?;
                if (1.0+old-ratio).abs()>1e-10 || event["record_date"]!=value_date(&notice["record_date"])?
                    || event["cash_per_share"].as_f64()!=Some(0.0)
                    || event["taxable_bonus_per_share"].as_f64()!=Some(0.0) {
                    return Err(invalid("Dividend share conversion differs from issuer notice"));
                }
                event["action_type"]=serde_json::json!("etf_reverse_split");
                event["pay_date"]=Value::Null;event["pay_session"]=Value::Null;
                event["share_ratio"]=serde_json::json!(0);
                event["distribution_type"]=serde_json::json!("fund_share_conversion");
                event["conversion_ratio"]=notice["post_split_shares_per_old_share"].clone();
                event["conversion_rounding"]=notice["investor_rounding"].clone();
                event["source_ref"]=notice["source_ref"].clone();
                event["source_sha256"]=notice["source_sha256"].clone();
                event["conversion_confirmation_sha256"]=notice["confirmation"]["source_sha256"].clone();
            }
        }
        actions.push(serde_json::from_value(event).map_err(|error|invalid(format!("Invalid dividend action: {error}")))?);
    }
    Ok(actions)
}

/// Market facts for the union of role instruments. The approved input ZIP is
/// hashed as a whole and each used member is also checked against its packet.
pub struct DividendSearchMarket {
    market: Market, source_sha: String, packet_sha: String,
    opening_halts: BTreeSet<(String, String)>,
    valuation_halts: BTreeSet<(String, String)>,
}

pub fn load_dividend_search_market(raw: &[u8], wanted: &BTreeSet<String>) -> Result<DividendSearchMarket> {
    if digest(raw)!=SOURCE || wanted.is_empty() {return Err(invalid("Unapproved dividend market source"));}
    let mut archive=zip::ZipArchive::new(Cursor::new(raw)).map_err(archive_error)?;
    let names=archive.file_names().map(str::to_owned).collect::<Vec<_>>();
    let mut distinct=BTreeSet::new();
    for name in &names {
        if !distinct.insert(name) || name.contains('\\') || name.contains(':') || name.starts_with('/')
            || name.split('/').any(|part|part==".." || part==".")
            || !matches!(name.split('/').next(),Some("input" | "prepared" | "protocol")) {
            return Err(invalid("Unsafe or repeated dividend archive member"));
        }
    }
    let manifest_raw=read_member(&mut archive,"prepared/manifest.json")?;
    if digest(&manifest_raw)!=PACKET {return Err(invalid("Dividend packet digest differs"));}
    let manifest=json(&manifest_raw)?;
    if manifest["schema"]!="dividend-income-packet-v1" {return Err(invalid("Unknown dividend packet"));}
    let universe=array(&manifest["codes"])?.iter().map(as_text).collect::<Result<BTreeSet<_>>>()?;
    if wanted.iter().any(|code|!universe.contains(code.as_str())) {return Err(invalid("Dividend target outside packet universe"));}
    let source_stocks=array(&manifest["stocks"])?.iter().map(as_text).collect::<Result<BTreeSet<_>>>()?;
    let codes=wanted.iter().cloned().collect::<Vec<_>>();
    let stocks=codes.iter().filter(|code|source_stocks.contains(code.as_str())).cloned().collect::<Vec<_>>();
    let mut dates=Vec::new();
    read_rows(&source_member(&mut archive,&manifest,"input/calendar.parquet")?,|row| {
        let date=parquet_date(&row,"cal_date")?;
        if date>=parse_date("2019-11-01")? {dates.push(date)}
        Ok(())
    })?;
    let sessions=calendar(dates)?;
    let day_index=sessions.iter().enumerate().map(|(i,s)|(s.as_str(),i)).collect::<BTreeMap<_,_>>();
    let code_index=codes.iter().enumerate().map(|(i,s)|(s.as_str(),i)).collect::<BTreeMap<_,_>>();
    let mut quotes=vec![vec![empty_quote();codes.len()];sessions.len()];
    let mut present=vec![vec![false;codes.len()];sessions.len()];
    for (j,code) in codes.iter().enumerate() {
        let name=format!("input/quotes_verified/{code}.parquet");
        let mut entries=Vec::new();
        read_rows(&source_member(&mut archive,&manifest,&name)?,|row| {
            if text(&row,"ts_code")?!=code {return Err(invalid("Dividend quote symbol differs"));}
            let date=parquet_date(&row,"trade_date")?.to_string();
            let amount=number(&row,"amount")?;
            entries.push((date,Quote{open:optional_number(&row,"open")?,close:optional_number(&row,"close")?,
                pre_close:optional_number(&row,"pre_close")?,volume:optional_number(&row,"volume")?,adv20:None,
                up_limit:optional_number(&row,"up_limit")?,down_limit:optional_number(&row,"down_limit")?},amount));
            Ok(())
        })?;
        if entries.windows(2).any(|pair|pair[0].0>=pair[1].0) {return Err(invalid("Dividend quote chronology differs"));}
        let amounts=entries.iter().map(|row|row.2*1000.0).collect::<Vec<_>>();
        let means=rolling_mean(&amounts,20);
        for (n,(date,mut quote,_)) in entries.into_iter().enumerate() {
            let Some(&i)=day_index.get(date.as_str()) else {continue};
            quote.adv20=n.checked_sub(1).and_then(|before|means[before]);
            quotes[i][j]=quote;present[i][j]=true;
        }
    }
    for name in names.iter().filter(|name|name.starts_with("input/limits_tail/") && name.ends_with(".parquet")) {
        read_rows(&source_member(&mut archive,&manifest,name)?,|row| {
            let code=text(&row,"ts_code")?;let date=parquet_date(&row,"trade_date")?.to_string();
            if let (Some(&i),Some(&j))=(day_index.get(date.as_str()),code_index.get(code)) {
                if present[i][j] {
                    if let Some(value)=optional_number(&row,"up_limit")? {quotes[i][j].up_limit=Some(value)}
                    if let Some(value)=optional_number(&row,"down_limit")? {quotes[i][j].down_limit=Some(value)}
                }
            }
            Ok(())
        })?;
    }
    let mut opening_halts=BTreeSet::new();
    let mut valuation_halts=BTreeSet::new();
    read_rows(&source_member(&mut archive,&manifest,"input/suspensions.parquet")?,|row| {
        if text(&row,"suspend_type")?!="S" {return Ok(());}
        let code=text(&row,"ts_code")?;let date=parquet_date(&row,"trade_date")?.to_string();
        if let (Some(&i),Some(&j))=(day_index.get(date.as_str()),code_index.get(code)) {
            let (at_open, missing_bar) = session_halts(optional_text(&row,"suspend_timing")?, &quotes[i][j]);
            if at_open {
                opening_halts.insert((date.clone(),code.to_owned()));
            }
            if missing_bar {
                valuation_halts.insert((date,code.to_owned()));
            }
        }
        Ok(())
    })?;
    let mut delisted=BTreeMap::new();
    let mut delisting_order=Vec::new();
    for name in ["input/stock_master.parquet","input/etf_master.parquet"] {
        read_rows(&source_member(&mut archive,&manifest,name)?,|row| {
            let code=text(&row,"ts_code")?;
            if wanted.contains(code) {
                if let Some(raw)=optional_text(&row,"delist_date")? {
                    if delisted.insert(code.to_owned(),parse_date(raw)?.to_string()).is_none() {
                        delisting_order.push(code.to_owned());
                    }
                }
            }
            Ok(())
        })?;
    }
    let events=json(&source_member(&mut archive,&manifest,"prepared/actions.json")?)?;
    let notices=json(&source_member(&mut archive,&manifest,"prepared/fund-notices.json")?)?;
    let actions=source_actions(events,notices,wanted)?;
    let raw_issues=json(&source_member(&mut archive,&manifest,"prepared/issues.json")?)?;
    let mut issues=array(&raw_issues)?.iter().filter(|row|row["ts_code"].as_str().is_some_and(|c|wanted.contains(c)))
        .map(issue_row).collect::<Result<Vec<_>>>()?;
    for code in &delisting_order {
        let date=&delisted[code];
        if day_index.contains_key(date.as_str()) {
            issues.push(Issue {event_id:Some(format!("delisting:{code}")),ts_code:code.clone(),record_date:None,
                ex_date:Some(date.clone()),pay_date:None,error:"terminal security disposition requires source".into(),
                source_ref:None,exposure_basis:Some("ownership_at_delisting".into())});
        }
    }
    Ok(DividendSearchMarket {market:Market {sessions,codes,stocks,quotes,actions,issues,
        suspensions:Vec::new(),delisted,pauses:BTreeMap::new()},
        opening_halts,valuation_halts,
        source_sha:SOURCE.into(),packet_sha:PACKET.into()})
}

fn contract(plan: &Value, definition: &[u8], freeze: &[u8]) -> Result<Vec<String>> {
    let x=&plan["execution"];
    let mut names = vec!["definition_ref","freeze_ref","input_zip_sha256","packet_sha256"];
    if x.get("opening_clock").is_some() { names.push("opening_clock"); }
    fields(x,&names)?;
    let def:SourceRef=serde_json::from_value(x["definition_ref"].clone()).map_err(|e|invalid(e.to_string()))?;
    let frozen:SourceRef=serde_json::from_value(x["freeze_ref"].clone()).map_err(|e|invalid(e.to_string()))?;
    def.check(definition,"dividend search definition")?;frozen.check(freeze,"dividend search freeze")?;
    let (study,prefix)=match frozen.sha256.as_str() {
        "487302f057a8bf2ca97b7afc9e09ec6d01d8b8dd416177d22daeee84327acd99" => ("dividend-advantage-search-20261201-a-r1","DSS"),
        "55deddb97e32934c568c498696f150107ae6f5587f6a25ee126420770072546b" => ("dividend-advantage-search-20261201-b-r1","DSB"),
        "d7d9c4f8446148a36591df7102f3e45489c28fe243c78b36e0f343fcff910272" => ("dividend-advantage-search-20261201-c-r1","DSC"),
        "38d411f4d35f304059c36b23ab50a72e9f7148a03621391dbc311dd596f23f7c" => ("dividend-advantage-search-20261201-d","DSD"),
        _=>return Err(invalid("Unapproved dividend search contract")),
    };
    let candidates=(1..=5).map(|i|format!("{prefix}{i:02}")).collect::<Vec<_>>();
    let controls=candidates.iter().map(|name|format!("control_{name}")).collect::<Vec<_>>();
    let definition=json(definition)?;
    fields(&definition,&["schema","study_id","candidates","controls","freeze_sha256"])?;
    if definition["schema"]!="qr-dividend-search-v1" || definition["study_id"]!=study
        || definition["freeze_sha256"]!=frozen.sha256 || definition["candidates"]!=serde_json::json!(candidates)
        || definition["controls"]!=serde_json::json!(controls)
        || plan["lane"]!="a_share_dividend_income" || plan["runner"]!="dividend_search"
        || plan["task_id"]!=study || plan["trial_id"]!=format!("{study}:batch")
        || plan["definition_sha256"]!=def.sha256 || plan["plan_revision"]!=hash(x)?
        || x["input_zip_sha256"]!=SOURCE || x["packet_sha256"]!=PACKET {
        return Err(invalid("Dividend search identity differs from approved contract"));
    }
    let mut roles=candidates;roles.push("base".into());roles.extend(controls);
    let mut expected=Vec::new();
    for role in &roles {
        for scenario in ["normal","high_cost","delayed","capital_500k"] {
            for cohort in std::iter::once("continuous".to_owned()).chain((2020..=2026).map(|year|year.to_string())) {
                expected.push(serde_json::json!({"role":role,"scenario":scenario,"cohort":cohort}));
            }
        }
    }
    if plan["accounts"]!=serde_json::json!(expected) {return Err(invalid("Dividend search account matrix differs"));}
    Ok(roles)
}

impl DividendSearchMarket {
    /// Build one account from an authenticated old formation. This is a
    /// comparison adapter; signal regeneration and independent audit remain
    /// separate and are required before enabling a service runner.
    pub fn account(&self, plan: &Value, definition: &[u8], freeze: &[u8],
        formation: &[u8], formation_ref: &SourceRef, role: &str, cohort: &str, scenario: &str) -> Result<Input> {
        let roles=contract(plan,definition,freeze)?;
        if !roles.iter().any(|name|name==role) || plan["execution"]["input_zip_sha256"]!=self.source_sha
            || plan["execution"]["packet_sha256"]!=self.packet_sha {
            return Err(invalid("Dividend search role or source differs"));
        }
        let targets=formation_rows(formation,formation_ref,role)?;
        let wanted=targets.iter().map(|row|row.ts_code.clone()).collect::<BTreeSet<_>>();
        let indices=wanted.iter().map(|code|self.market.codes.binary_search(code)
            .map_err(|_|invalid("Dividend role market is incomplete"))).collect::<Result<Vec<_>>>()?;
        let codes=wanted.iter().cloned().collect::<Vec<_>>();
        let stocks=self.market.stocks.iter().filter(|code|wanted.contains(*code)).cloned().collect::<Vec<_>>();
        let quotes=self.market.quotes.iter().map(|row|indices.iter().map(|i|row[*i]).collect()).collect();
        let actions=self.market.actions.iter().filter(|row|wanted.contains(&row.ts_code)).cloned().collect();
        let issues=self.market.issues.iter().filter(|row|wanted.contains(&row.ts_code)).cloned().collect();
        let clock = plan_clock(&plan["execution"])?;
        let mut halts = self.opening_halts.clone();
        if clock.legacy() { halts.extend(self.valuation_halts.iter().cloned()); }
        let suspensions=halts.into_iter().filter(|(_,code)|wanted.contains(code)).collect();
        let delisted=self.market.delisted.iter().filter(|(code,_)|wanted.contains(*code))
            .map(|(key,value)|(key.clone(),value.clone())).collect();
        let market=Market {sessions:self.market.sessions.clone(),codes,stocks,quotes,actions,issues,suspensions,
            delisted,pauses:BTreeMap::new()};
        let (start,end)=if cohort=="continuous" {("2020-01-01".to_owned(),"2026-11-30".to_owned())}
            else {let year=cohort.parse::<i32>().ok().filter(|year|(2020..=2026).contains(year) && cohort==year.to_string())
                    .ok_or_else(||invalid("Unknown dividend search cohort"))?;
                (format!("{year}-01-01"),if year==2026 {"2026-11-30".to_owned()} else {format!("{year}-12-31")})};
        let (capital,cost,delay)=dcs_scenario(scenario)?;
        let mut input = market.account(targets,AccountTerms {start,end,capital,cost,delay,
            policy:if role=="base" {Policy::CoreCash} else {Policy::Formation},
            withdrawal:false,mixed:true,exchange:None,live_cost:false})?;
        input.opening_clock = clock;
        if !clock.legacy() {
            input.valuation_halts = self.valuation_halts.iter().filter(|(_,c)| wanted.contains(c)).cloned().collect();
        }
        Ok(input)
    }
}
