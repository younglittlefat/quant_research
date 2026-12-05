//! Pure validation of the admitted dividend core/satellite v2 definition.
use serde_json::Value;
use std::collections::BTreeSet;

pub const RULES: [(&str, &str); 5] = [
    ("relative_total_return_126", "static_dual_etf"),
    ("downside_rms_63", "static_dual_etf"),
    ("paid_cash_growth_12_24", "static_dual_etf"),
    ("total_return_trend_10_months", "static_cash"),
    ("paid_yield_previous_36_months_q25", "static_cash"),
];
const FIRST_STUDY: &str = "dividend-income-core-satellite-20261201";

pub fn validate_variant(value: &Value) -> std::result::Result<(), &'static str> {
    if value["schema"] != "qr-dividend-core-satellite-v2" { return Err("dividend_prepare_requires_v2"); }
    let fields = value.as_object().ok_or("invalid_dividend_variant_fields")?;
    if fields.len()!=4 || !["schema","study_id","core_weight","candidates"].iter().all(|k|fields.contains_key(*k)) {
        return Err("invalid_dividend_variant_fields");
    }
    let study=value["study_id"].as_str().unwrap_or("");
    let suffix=study.strip_prefix("dividend-income-").unwrap_or("");
    if suffix.is_empty() || study.len()>90 || study==FIRST_STUDY ||
        suffix.split('-').any(|segment|segment.is_empty() ||
            !segment.bytes().all(|b|b.is_ascii_lowercase() || b.is_ascii_digit())) {
        return Err("invalid_dividend_variant_study");
    }
    let digits=value["core_weight"].as_str().and_then(|s|s.strip_prefix("0.")).unwrap_or("");
    if !(1..=6).contains(&digits.len()) || !digits.bytes().all(|b|b.is_ascii_digit()) ||
        !digits.bytes().any(|b|b!=b'0') { return Err("invalid_dividend_variant_core_weight"); }
    let candidates=value["candidates"].as_object().filter(|v|!v.is_empty() && v.len()<=RULES.len())
        .ok_or("invalid_dividend_variant_candidates")?;
    let mut used=BTreeSet::new();
    for (candidate,rule) in candidates {
        let chars=candidate.as_bytes();
        let valid=(1..=24).contains(&chars.len()) && chars[0].is_ascii_uppercase() &&
            chars[1..].iter().all(|b|b.is_ascii_uppercase() || b.is_ascii_digit() || *b==b'-');
        let rule=rule.as_str().ok_or("invalid_dividend_variant_candidates")?;
        if !valid || !RULES.iter().any(|r|r.0==rule) || !used.insert(rule) {
            return Err("invalid_dividend_variant_candidates");
        }
    }
    Ok(())
}
