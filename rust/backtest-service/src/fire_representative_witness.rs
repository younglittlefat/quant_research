//! Engineering comparison only. Uses a previously authenticated signed account
//! manifest to bind a known carrier to its original formation dates and terms.
use super::*;

pub struct FireSpecialComparison<'a> {
    pub campaign: &'a [u8],
    pub market_manifest: &'a [u8],
    pub market: &'a [u8],
    pub quotes: &'a [u8],
    pub account_manifest: &'a [u8],
}

pub fn load_fire_special_comparison(
    approved: &Value,
    frozen: FireSpecialComparison<'_>,
    signed_target_stream: &[u8],
    native_daily: Option<FireDailyFormation>,
    mut read: impl FnMut(&Value) -> Result<Vec<u8>>,
) -> Result<Input> {
    let execution = &approved["execution"];
    if approved["lane"] != "bank_fire_cashflow"
        || !array(&approved["accounts"])?.iter().any(|row| {
            row["role"] == "candidate"
                && row["scenario"] == "normal"
                && row["cohort"] == "continuous"
        })
        || execution["cohort"] != "continuous"
        || execution.get("share_exchange_amendment").is_some()
    {
        return Err(invalid("FIRE special engineering comparison terms differ"));
    }
    let carrier = match (approved["runner"].as_str(), execution["schema"].as_str()) {
        (Some("historical"), Some("historical_legacy_campaign_replay_v1")) => execution,
        (Some("fire_reserve_reconstruction"), Some("fire_reserve_cash_start_v1")) => {
            &execution["account_carrier"]
        }
        _ => return Err(invalid("unsupported FIRE engineering comparison carrier")),
    };
    hash_ref(&carrier["plan_ref"], frozen.campaign, "FIRE campaign")?;
    let campaign = json(frozen.campaign)?;
    let id = as_text(&carrier["comparison_id"])?;
    let (plan_id, item) = id
        .strip_prefix("campaign:")
        .and_then(|id| id.split_once(':'))
        .ok_or_else(|| invalid("FIRE engineering comparison identity is malformed"))?;
    let provider = &campaign["delivery_contract"]["base_provider"];
    let config = &provider["config"];
    if plan_id != hash(&campaign)?
        || campaign["lane"] != approved["lane"]
        || !array(&campaign["experiments"])?
            .iter()
            .any(|row| row["item_id"] == item)
        || campaign["initial_cash"].as_f64() != Some(1_000_000.0)
        || !array(&campaign["account_jobs"])?
            .iter()
            .any(|row| row == &serde_json::json!(["candidate", "candidate", 1.0, 1, false]))
        || provider["function"] != "prepare"
        || config["source_identity"] != FIRE_SOURCE
        || config["strategy_id"] != FIRE_STRATEGY
    {
        return Err(invalid(
            "FIRE engineering comparison original campaign terms differ",
        ));
    }
    let policy = match (
        execution["schema"].as_str(),
        provider["entrypoint"]["sha256"].as_str(),
    ) {
        (
            Some("historical_legacy_campaign_replay_v1"),
            Some("c1b9ea0a1551c55e42ee41cf1927b0bc9a48a478b73eae109372f2454c422c11"),
        ) => Policy::DailyCarry,
        (
            Some("fire_reserve_cash_start_v1"),
            Some("58fc3bf73811db0fb4bae39cf42ea69f2063bcc8fb95e2d489afbd5f181ba062"),
        ) => Policy::Formation,
        _ => {
            return Err(invalid(
                "FIRE engineering comparison carrier and policy do not match",
            ))
        }
    };
    if (policy == Policy::DailyCarry) != native_daily.is_some() {
        return Err(invalid("FIRE engineering comparison source basis differs"));
    }
    let admission = fire_manifest(frozen.market_manifest, FIRE_SOURCE)?;
    hash_ref(
        &admission["entries"]["market.json"],
        frozen.market,
        "FIRE market",
    )?;
    hash_ref(
        &admission["entries"]["quotes.npz"],
        frozen.quotes,
        "FIRE quotes",
    )?;
    let exchange = fire_native197::exchange(config, &mut read, Exchange::Fire601989Floor)?;
    let market = fire_market(frozen.market, frozen.quotes)?;
    let manifest = json(frozen.account_manifest)?;
    let identity = &manifest["identity"];
    let scope = array(&campaign["delivery_contract"]["sessions"])?;
    let start = day(scope
        .first()
        .ok_or_else(|| invalid("FIRE comparison session list is empty"))?)?
    .to_string();
    let end = day(scope.last().unwrap())?.to_string();
    if identity["cost"].as_f64() != Some(1.0)
        || identity["delay"].as_u64() != Some(1)
        || identity["initial_cash"].as_f64() != Some(1_000_000.0)
        || identity["withdrawal"] != false
        || identity["fire"] != true
        || identity["execution_units"] != "a_share_board_v1"
        || identity["account_window"]["start"] != start
        || identity["account_window"]["end"] != end
        || (policy == Policy::Formation && execution["window"] != identity["account_window"])
    {
        return Err(invalid(
            "FIRE engineering comparison signed account terms differ",
        ));
    }
    let first = market
        .sessions
        .binary_search(&start)
        .map_err(|_| invalid("FIRE comparison opening market session is absent"))?;
    let last = market
        .sessions
        .binary_search(&end)
        .map_err(|_| invalid("FIRE comparison closing market session is absent"))?;
    if first >= last
        || market.sessions[first..=last]
            .iter()
            .map(String::as_str)
            .ne(scope.iter().map(|value| value.as_str().unwrap_or("")))
    {
        return Err(invalid(
            "FIRE engineering comparison market calendar differs",
        ));
    }
    let lower = &market.sessions[first
        .checked_sub(2)
        .ok_or_else(|| invalid("FIRE comparison prior market calendar is absent"))?];
    let mut targets = match native_daily {
        Some(formation) => formation.into_account_targets("candidate")?,
        None => fire_target_rows(signed_target_stream, lower, &end)?,
    };
    targets.retain(|row| row.formation_date >= *lower && row.formation_date < end);
    let dates: BTreeSet<_> = array(&identity["decision_dates"])?
        .iter()
        .map(|row| {
            as_text(row)
                .and_then(|raw| {
                    raw.get(..10)
                        .ok_or_else(|| invalid("signed formation date is malformed"))
                })
                .and_then(parse_date)
                .map(|date| date.to_string())
        })
        .collect::<Result<_>>()?;
    if targets
        .iter()
        .map(|row| &row.formation_date)
        .collect::<BTreeSet<_>>()
        != dates.iter().collect()
    {
        return Err(invalid("FIRE engineering comparison decision dates differ"));
    }
    market.account(
        targets,
        AccountTerms {
            start,
            end,
            capital: 1_000_000.0,
            cost: 1.0,
            delay: 1,
            policy,
            withdrawal: false,
            mixed: false,
            exchange: Some(exchange),
            live_cost: false,
        },
    )
}
