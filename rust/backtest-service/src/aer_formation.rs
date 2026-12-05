//! Engineering AER historical target formation from pinned market inputs.
//!
//! This covers the two admitted `aer_reconstruction_v1` definitions. It
//! computes signals only; it is not an account runner, independent financial
//! auditor, or service admission path.

use crate::{aer_blas::{AerBlas, RiskLayout}, aer_selector::{self, Bond, Rule}, wire};
use bytes::Bytes;
use chrono::{DateTime, Utc};
use parquet::{file::reader::{FileReader, SerializedFileReader}, record::Field};
use serde_json::{json, Value};
use std::{collections::{BTreeMap, BTreeSet}, fs};

type Result<T> = std::result::Result<T, &'static str>;
const SIGNAL: &str = "2bbb9c3afa1cbffe1b01b993047f232965724729c0686db7e66d0e74b71e1e59";
const DAY_NS: i64 = 86_400_000_000_000;

#[derive(Debug)]
pub struct Formation {
    dates: Vec<i64>,
    codes: Vec<String>,
    pub roles: BTreeMap<String, Vec<Vec<f64>>>,
    pub receipts: BTreeMap<String, Vec<Value>>,
    pub ready: Vec<bool>,
}

impl Formation {
    pub fn dates(&self) -> &[i64] { &self.dates }
    pub fn codes(&self) -> &[String] { &self.codes }
}

pub(crate) fn pinned(reference: &Value) -> Result<Vec<u8>> {
    let path = reference["path"].as_str().filter(|s| !s.is_empty()).ok_or("aer_source_reference")?;
    let digest = reference["sha256"].as_str().filter(|s| wire::digest(s)).ok_or("aer_source_reference")?;
    let size = reference["bytes"].as_u64().ok_or("aer_source_reference")?;
    let path = std::path::Path::new(path);
    let bytes = fs::read(path).map_err(|error| {
        if error.kind() == std::io::ErrorKind::NotFound && path.parent().is_some_and(|p| p.is_dir()) {
            "aer_source_missing"
        } else { "aer_source_unavailable" }
    })?;
    if bytes.len() as u64 != size || wire::sha256(&bytes) != digest { return Err("aer_source_changed"); }
    Ok(bytes)
}

fn strings(value: &Value) -> Result<Vec<String>> {
    let values = value.as_array().filter(|a| !a.is_empty()).ok_or("aer_formation_contract")?;
    let list = values.iter().map(|v| v.as_str().filter(|s| !s.is_empty())
        .map(str::to_owned).ok_or("aer_formation_contract")).collect::<Result<Vec<_>>>()?;
    if list.iter().collect::<BTreeSet<_>>().len() != list.len() { return Err("aer_formation_contract"); }
    Ok(list)
}

struct Frame<T> { dates: Vec<i64>, values: Vec<Vec<T>> }

fn frame<T>(bytes: Vec<u8>, date_name: &str, codes: &[String],
    convert: impl Fn(&Field) -> Result<T>) -> Result<Frame<T>> {
    let reader = SerializedFileReader::new(Bytes::from(bytes)).map_err(|_| "aer_parquet_invalid")?;
    let mut dates = Vec::new();
    let mut values = Vec::new();
    for row in reader.get_row_iter(None).map_err(|_| "aer_parquet_invalid")? {
        let row = row.map_err(|_| "aer_parquet_invalid")?;
        let fields = row.get_column_iter().collect::<Vec<_>>();
        if fields.len() != codes.len() + 1 || fields[0].0 != date_name { return Err("aer_parquet_schema"); }
        let date = match fields[0].1 { Field::Long(n) if n.rem_euclid(DAY_NS) == 0 => *n,
            _ => return Err("aer_parquet_date") };
        if dates.last().is_some_and(|previous| *previous >= date) { return Err("aer_parquet_dates"); }
        let mut row_values = Vec::with_capacity(codes.len());
        for ((name, field), code) in fields[1..].iter().zip(codes) {
            if *name != code { return Err("aer_parquet_schema"); }
            row_values.push(convert(field)?);
        }
        dates.push(date);
        values.push(row_values);
    }
    if dates.is_empty() { return Err("aer_parquet_empty"); }
    Ok(Frame { dates, values })
}

fn numeric(bytes: Vec<u8>, date_name: &str, codes: &[String]) -> Result<Frame<f64>> {
    frame(bytes, date_name, codes, |field| match field {
        Field::Double(value) => Ok(*value), Field::Null => Ok(f64::NAN), _ => Err("aer_parquet_schema"),
    })
}

fn observed(bytes: Vec<u8>, codes: &[String]) -> Result<Frame<bool>> {
    frame(bytes, "trade_date", codes, |field| match field {
        Field::Bool(value) => Ok(*value), Field::Null => Ok(false), _ => Err("aer_parquet_schema"),
    })
}

// The frozen source contains two distinct selectors in the same code file.
// The candidate's source receipt records which selector formed this contract.
fn source_rule(reference: &Value) -> Result<Rule> {
    let reader=SerializedFileReader::new(Bytes::from(pinned(reference)?)).map_err(|_| "aer_parquet_invalid")?;
    let mut selected=None;
    for row in reader.get_row_iter(None).map_err(|_| "aer_parquet_invalid")? {
        let row=row.map_err(|_| "aer_parquet_invalid")?;
        let kind=row.get_column_iter().find_map(|(name,value)| (name=="kind").then_some(value));
        let role=row.get_column_iter().find_map(|(name,value)| (name=="role").then_some(value));
        if !matches!(role,Some(Field::Str(value)) if value=="information") { return Err("aer_formation_contract"); }
        let rule=match kind {
            Some(Field::Str(value)) if value=="style_volatility_regime" => Rule::Style,
            Some(Field::Str(value)) if value=="duration_cost_hurdle" => Rule::Duration,
            _ => return Err("aer_formation_contract"),
        };
        if selected.is_some_and(|previous| previous!=rule) { return Err("aer_formation_contract"); }
        selected=Some(rule);
    }
    selected.ok_or("aer_formation_contract")
}

/// Build all target days for one frozen AER reconstruction plan. Callers must
/// establish that `plan` is an approved plan before invoking this function.
pub fn from_plan(plan: &Value, blas: &AerBlas) -> Result<(Formation, Value)> {
    if plan["runner"] != "aer_reconstruction" || plan["lane"] != "adaptive_etf_rotation"
        || plan["execution"]["schema"] != "aer_reconstruction_v1" { return Err("aer_formation_contract"); }
    let execution = &plan["execution"];
    let formation_bytes = pinned(&execution["formation_ref"])?;
    let formation = wire::parse(&formation_bytes).map_err(|_| "aer_formation_contract")?;
    let market = wire::parse(&pinned(&execution["market_plan_ref"])?).map_err(|_| "aer_formation_contract")?;
    if formation["schema"] != "aer_historical_reconstruction_formation_v1"
        || formation["item"] != execution["item"] || formation["cohort"] != execution["cohort"]
        || formation["candidate_id"] != plan["definition_sha256"] || formation["signal_code_ref"]["sha256"] != SIGNAL
        || market["runner"] != "historical" || market["lane"] != "adaptive_etf_rotation"
        || market["execution"]["cohort"] != execution["cohort"] {
        return Err("aer_formation_contract");
    }
    let candidate=&formation["roles"]["candidate"];
    if execution["original_comparison"] == true {
        if market["definition_sha256"] != plan["definition_sha256"] || candidate["verification"]["status"]!="exact" {
            return Err("aer_formation_contract");
        }
    } else if execution["original_comparison"] != false || candidate["verification"]["status"]!="no_original_account" {
        return Err("aer_formation_contract");
    }
    let roles = formation["roles"].as_object().ok_or("aer_formation_contract")?;
    let actual_roles=roles.keys().map(String::as_str).collect::<BTreeSet<_>>();
    let style_roles:&[&str]=&["candidate", "deployed", "fixed_dividend", "matched"];
    let duration_roles:&[&str]=&["candidate", "deployed", "fixed_five_year", "fixed_ten_year", "matched"];
    let rule=source_rule(&candidate["receipt_ref"])?;
    let wanted_roles=match rule {Rule::Style=>style_roles, Rule::Duration=>duration_roles};
    if actual_roles!=wanted_roles.iter().copied().collect() { return Err("aer_formation_contract"); }
    let execution_codes = strings(&formation["execution_codes"])?;
    let math_codes = strings(&formation["math_codes"])?;
    let execution_index = execution_codes.iter().enumerate().map(|(i, c)| (c.as_str(), i)).collect::<BTreeMap<_,_>>();
    let math_indices = math_codes.iter().map(|c| execution_index.get(c.as_str()).copied()
        .ok_or("aer_formation_contract")).collect::<Result<Vec<_>>>()?;
    let returns = numeric(pinned(&formation["source_evidence"]["risk_sources"]["returns"])? , "trade_date", &math_codes)?;
    let seen = observed(pinned(&formation["source_evidence"]["risk_sources"]["observed"])? , &math_codes)?;
    let base = numeric(pinned(&formation["roles"]["deployed"]["targets_ref"])? , "formation_date", &execution_codes)?;
    if returns.dates != seen.dates || base.dates.len() as u64 != formation["sessions"].as_u64().ok_or("aer_formation_contract")? {
        return Err("aer_formation_contract");
    }
    let math_set = math_indices.iter().copied().collect::<BTreeSet<_>>();
    if base.values.iter().any(|row| row.iter().enumerate().any(|(i, value)|
        !value.is_finite() || *value < 0.0 || (!math_set.contains(&i) && *value != 0.0))) {
        return Err("aer_formation_contract");
    }
    let mut result = Formation { dates: base.dates.clone(), codes: execution_codes.clone(),
        roles: wanted_roles.iter().map(|r| ((*r).to_owned(), Vec::with_capacity(base.dates.len()))).collect(),
        receipts: if rule == Rule::Style { ["candidate","matched","fixed_dividend"].into_iter()
            .map(|r|(r.to_owned(),Vec::with_capacity(base.dates.len()))).collect() } else { BTreeMap::new() },
        ready: Vec::with_capacity(base.dates.len()) };
    let mut current = Bond::TenYear;
    for (date, base_row) in base.dates.iter().zip(&base.values) {
        let end = returns.dates.partition_point(|day| day <= date);
        let start = end.saturating_sub(63);
        let window = &returns.values[start..end];
        let observations = math_codes.iter().enumerate().map(|(j, code)| (code.clone(),
            seen.values[start..end].iter().map(|row| row[j]).collect::<Vec<_>>())).collect::<BTreeMap<_,_>>();
        let math_base = math_indices.iter().map(|i| base_row[*i]).collect::<Vec<_>>();
        let allocation = aer_selector::allocate(blas, RiskLayout::ColumnContiguous, rule,
            &math_codes, &math_base, window, &observations, current)?;
        current = allocation.selected_bond;
        result.ready.push(allocation.ready);
        if rule == Rule::Style {
            let date = DateTime::<Utc>::from_timestamp(*date / 1_000_000_000,0)
                .ok_or("aer_formation_contract")?.date_naive().format("%Y-%m-%d").to_string();
            let style = allocation.style_selection.as_ref();
            let information = allocation.details.get("information");
            let matched = allocation.details.get("matched");
            for role in ["candidate","matched"] {
                result.receipts.get_mut(role).unwrap().push(json!({
                    "formation_date":date,"risk_ready":allocation.ready,"base_fallback":!allocation.ready,
                    "base_gross":allocation.base_gross,
                    "growth_vol20":style.map(|v|v.growth_volatility),
                    "dividend_vol20":style.map(|v|v.dividend_volatility),
                    "selected":style.map(|v|v.selected.symbol()),
                    "parent":style.map(|_|"static_style_half"),"base_variance":allocation.base_variance,
                    "information_scale":information.map(|v|v.scale),"information_variance":information.map(|v|v.variance),
                    "information_gross":information.map(|v|v.gross),"information_raw":information.map(|v|v.raw.as_str()),
                    "matched_scale":matched.map(|v|v.scale),"matched_variance":matched.map(|v|v.variance),
                    "matched_gross":matched.map(|v|v.gross),"matched_raw":matched.map(|v|v.raw.as_str()),
                    "role":if role=="candidate" { "information" } else { "matched" },
                    "kind":"style_volatility_regime",
                    "information_clock":"T close observed prefix; first vintage and opening depth uncertified",
                    "source_qualified":1
                }));
            }
            let fixed = allocation.details.get("fixed_dividend");
            result.receipts.get_mut("fixed_dividend").unwrap().push(json!({
                "formation_date":date,"risk_ready":allocation.ready,"base_fallback":!allocation.ready,
                "base_gross":allocation.base_gross,"selected":fixed.map(|_|"510880.SH"),
                "base_variance":allocation.base_variance,"fixed_dividend_scale":fixed.map(|v|v.scale),
                "fixed_dividend_variance":fixed.map(|v|v.variance),"fixed_dividend_gross":fixed.map(|v|v.gross),
                "fixed_dividend_raw":fixed.map(|v|v.raw.as_str()),"role":"fixed_dividend",
                "kind":"style_volatility_regime",
                "information_clock":"T close observed prefix; first vintage and opening depth uncertified",
                "source_qualified":1
            }));
        }
        result.roles.get_mut("deployed").unwrap().push(base_row.clone());
        for (name, weights) in allocation.targets {
            let role = if name == "information" { "candidate" } else { name };
            let mut row = vec![0.0; execution_codes.len()];
            for (i, value) in math_indices.iter().zip(weights) { row[*i] = value; }
            result.roles.get_mut(role).ok_or("aer_formation_contract")?.push(row);
        }
    }
    // pandas forms the union of keys produced across the cohort. When no day
    // reaches the risk-ready branch, that branch's optional columns do not
    // exist in the historical receipt at all.
    if rule == Rule::Style && !result.ready.iter().any(|ready| *ready) {
        for rows in result.receipts.values_mut() {
            for row in rows {
                row.as_object_mut().unwrap().retain(|name, _| matches!(name.as_str(),
                    "formation_date" | "risk_ready" | "base_fallback" | "base_gross" | "role" |
                    "kind" | "information_clock" | "source_qualified"));
            }
        }
    }
    Ok((result, formation))
}

/// Compare newly formed AER232 receipt facts against the pinned original.
/// Deployed Base and duration-reconstruction receipt formats are separate.
pub fn compare_style_receipts(formed: &Formation, formation: &Value) -> Result<Value> {
    if formed.receipts.len()!=3 { return Err("aer_receipt_contract_unsupported"); }
    let mut output = serde_json::Map::new();
    for (role,actual) in &formed.receipts {
        let data = pinned(&formation["roles"][role]["receipt_ref"])?;
        let reader = SerializedFileReader::new(Bytes::from(data)).map_err(|_| "aer_parquet_invalid")?;
        let mut rows = 0usize;
        let mut cells = 0usize;
        let mut differences = 0usize;
        for source in reader.get_row_iter(None).map_err(|_| "aer_parquet_invalid")? {
            let source = source.map_err(|_| "aer_parquet_invalid")?;
            let target = actual.get(rows).ok_or("aer_receipt_calendar_differs")?;
            let fields = source.get_column_iter().collect::<Vec<_>>();
            if target.as_object().map_or(0,|m|m.len()) != fields.len() { return Err("aer_receipt_schema_differs"); }
            for (name, field) in fields {
                let value = target.get(name).ok_or("aer_receipt_schema_differs")?;
                let matches = match field {
                    Field::Null => value.is_null(),
                    Field::Bool(x) => value.as_bool() == Some(*x),
                    Field::Long(x) if name == "formation_date" && x.rem_euclid(DAY_NS)==0 =>
                        DateTime::<Utc>::from_timestamp(x / 1_000_000_000,0).map(|d|d.date_naive().format("%Y-%m-%d").to_string())
                            .as_deref() == value.as_str(),
                    Field::Long(x) => value.as_i64() == Some(*x),
                    Field::Double(x) if x.is_nan() => value.is_null(),
                    Field::Double(x) => value.as_f64().is_some_and(|y|x.to_bits()==y.to_bits()),
                    Field::Str(x) => value.as_str() == Some(x.as_str()),
                    _ => return Err("aer_receipt_schema_differs"),
                };
                cells += 1;
                if !matches { differences += 1; }
            }
            rows += 1;
        }
        if rows != actual.len() { return Err("aer_receipt_calendar_differs"); }
        output.insert(role.clone(),json!({"rows":rows,"cells":cells,"differences":differences}));
    }
    Ok(Value::Object(output))
}

/// Compare formed targets against the pinned historical formation files.
/// The reference files are read only here and are never used to form signals.
pub fn compare_targets(formed: &Formation, formation: &Value) -> Result<Value> {
    let mut compared = 0u64;
    let mut roles = serde_json::Map::new();
    for (role, rows) in &formed.roles {
        let expected = numeric(pinned(&formation["roles"][role]["targets_ref"])? , "formation_date", &formed.codes)?;
        if expected.dates != formed.dates || expected.values.len() != rows.len() { return Err("aer_target_calendar_differs"); }
        let mut cells = 0u64;
        let mut differences = 0u64;
        for (actual, wanted) in rows.iter().zip(expected.values) {
            for (a, b) in actual.iter().zip(wanted) {
                cells += 1;
                if a.to_bits() != b.to_bits() { differences += 1; }
            }
        }
        compared += cells;
        roles.insert(role.clone(), json!({"cells":cells,"bit_differences":differences}));
    }
    Ok(json!({"roles":roles,"cells":compared,"ready_sessions":formed.ready.iter().filter(|v| **v).count(),
        "sessions":formed.dates.len()}))
}
