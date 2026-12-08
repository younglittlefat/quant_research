//! Operator-pinned research order admissions. General order submissions are unchanged.
use crate::{error::{Error, Result}, plan, wire};
use chrono::NaiveDate;
use serde_json::Value;
use std::{fs, path::Path};

fn invalid() -> Error { Error::bad("invalid_research_order_admission") }

pub(crate) fn reference(value: &Value) -> bool {
    wire::fields(value, &["bytes", "sha256"])
        && value["bytes"].as_u64().is_some_and(|n| n > 0)
        && wire::digest(wire::text(value, "sha256"))
}

pub(crate) fn read(release: &Path, sha: &str) -> Result<(Vec<u8>, Value)> {
    if !wire::digest(sha) { return Err(invalid()); }
    let root = release.canonicalize().map_err(|_| invalid())?;
    let path = crate::checked_file(&root.join("order-admissions").join(format!("{sha}.json")))
        .map_err(|_| Error::bad("research_order_admission_unavailable"))?;
    if path.parent() != Some(root.join("order-admissions").as_path()) { return Err(invalid()); }
    let raw = fs::read(path).map_err(|_| invalid())?;
    if wire::sha256(&raw) != sha { return Err(invalid()); }
    let admission = wire::parse(&raw)?;
    Ok((raw, admission))
}

pub(crate) fn dividend_source_fields(source: &Value) -> bool {
    let mut fields = vec!["definition_ref", "freeze_ref", "input_zip_sha256", "packet_sha256"];
    if let Some(clock) = source.get("opening_clock") {
        if !matches!(clock.as_str(), Some("legacy_v1" | "pre_open_v2")) { return false; }
        fields.push("opening_clock");
    }
    wire::fields(source, &fields)
}

fn date(value: &Value) -> Option<NaiveDate> {
    let text = value.as_str()?;
    let date = NaiveDate::parse_from_str(text, "%Y-%m-%d").ok()?;
    (date.format("%Y-%m-%d").to_string() == text).then_some(date)
}

pub(crate) fn check(admission: &Value, plan: &Value) -> Result<()> {
    let fields = ["schema", "trial_id", "task_id", "lane", "principal", "build_sha256",
        "strategy_ref", "market_ref", "formation_ref", "clock", "accounts"];
    let version_ok = match admission["schema"].as_str() {
        Some("qr-research-order-admission-v1") => wire::fields(admission, &fields)
            && plan["execution"].get("formation_contract").is_none(),
        Some("qr-research-order-admission-v2") => {
            let mut fields = fields.to_vec();
            fields.push("formation_contract");
            if let Some(source) = admission.get("source_execution") {
                fields.push("source_execution");
                let valid = match admission["formation_contract"].as_str() {
                    Some("trend_stock_round_v1") => source["schema"]=="trend_stock_round_v1"
                        && source["runtime_ref"]==admission["market_ref"] && source["opening_clock"]=="pre_open_v2"
                        && source["initial_cash"]==100000 && plan["lane"]=="trend_following"
                        && plan["accounts"].as_array().is_some_and(|a|a.iter().all(|r|r["cohort"]==source["cohort"])),
                    Some("dividend_search") => dividend_source_fields(source)
                        && reference(&source["freeze_ref"])
                        && ["input_zip_sha256","packet_sha256"].iter().all(|key| wire::digest(wire::text(source,key))),
                    Some("trend_round" | "trend_diagnostic") => !(source["schema"] != "trend_round_v1"
                    || admission["formation_contract"] == "trend_diagnostic" && !(matches!(source["purpose"].as_str(),
                        Some("parameter_neighborhood" | "event_exclusion" | "single_asset_exclusion"))
                        && wire::run_id(wire::text(&source["parent_run"],"run_id"))
                        && reference(&source["parent_run"]["artifact"])) || source["runtime_ref"] != admission["market_ref"]
                    || source["cost_policy"] != "trend_live_daily_20261204" || source["initial_cash"].as_f64()!=Some(100_000.0)
                    || source.get("minimum_rebalance_notional").is_some()
                    || plan["accounts"].as_array().is_none_or(|rows|rows.iter().any(|row| row["cohort"]!=source["cohort"]))),
                    _ => false,
                };
                if !valid || source["definition_ref"] != admission["strategy_ref"] {
                    return Err(invalid());
                }
            }
            wire::fields(admission, &fields)
                && (!matches!(admission["formation_contract"].as_str(),Some("trend_diagnostic"|"trend_stock_round_v1")) || admission.get("source_execution").is_some())
                && admission.get("source_execution") == plan["execution"].get("source_execution")
                && matches!(admission["formation_contract"].as_str(),
                    Some("trend_stock_round_v1" | "trend_round" | "trend_diagnostic" | "dividend_search" | "dividend_core_satellite" | "fire_historical_cost" | "aer_reconstruction"))
                && admission["formation_contract"] == plan["execution"]["formation_contract"]
        }
        _ => false,
    };
    if !version_ok
        || ["trial_id", "task_id", "lane", "build_sha256"].iter().any(|key| admission[*key] != plan[*key])
        || plan["principals"].as_array().is_none_or(|owners| owners.as_slice() != std::slice::from_ref(&admission["principal"]))
        || ["strategy_ref", "market_ref", "formation_ref"].iter().any(|key| !reference(&admission[*key]))
        || admission["accounts"] != plan["execution"]["accounts"] {
        return Err(invalid());
    }
    let clock = &admission["clock"];
    if !wire::fields(clock, &["information_cutoff", "execution_phase", "timezone"])
        || date(&clock["information_cutoff"]).is_none()
        || clock["execution_phase"] != "open" || clock["timezone"] != "Asia/Shanghai" {
        return Err(invalid());
    }
    let admitted = admission["accounts"].as_array().ok_or_else(invalid)?;
    let rows = Value::Array(admitted.iter().map(|binding| serde_json::json!({"role":binding["role"],
        "cohort":binding["cohort"], "scenario":binding["scenario"]})).collect());
    if plan::account_matrix(&rows, true)? != plan::account_matrix(&plan["accounts"], true)? {
        return Err(invalid());
    }
    Ok(())
}

pub(crate) fn load(release: &Path, plan: &Value) -> Result<Option<(Vec<u8>, Value)>> {
    let Some(reference_value) = plan["execution"].get("admission_ref") else { return Ok(None) };
    if !reference(reference_value) { return Err(invalid()); }
    let (raw, admission) = read(release, wire::text(reference_value, "sha256"))?;
    if reference_value["bytes"] != raw.len() { return Err(invalid()); }
    check(&admission, plan)?;
    Ok(Some((raw, admission)))
}

pub(crate) fn check_end(admission: &Value, last_session: &str) -> Result<()> {
    let last = date(&Value::String(last_session.into())).ok_or_else(invalid)?;
    if Some(last) > date(&admission["clock"]["information_cutoff"]) {
        return Err(Error::bad("research_order_session_after_snapshot_cutoff"));
    }
    Ok(())
}
