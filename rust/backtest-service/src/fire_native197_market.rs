//! Source-bound market admission for the six scoped native197 FIRE definitions.
use super::*;

const CARRIER: &str = "58fc3bf73811db0fb4bae39cf42ea69f2063bcc8fb95e2d489afbd5f181ba062";
const V6: &str = "fe75ff984624fa9d319dbc2945ba204e83d68e365c67baf727534a0db5223813";
const CROSSWALK: &str = "8e1dc1deb243c79be039bb13cc40e1dfa85ed5d860c969ee50d408d4a790a619";
const CATALOG: &str = "f8144e5b3aed3e7d12b5dcbbf91b7aff715918802afa89b97ec13c3974578648";
const SOURCE50: &str = "a537ab1ea34b8d541e8a73e4732306b9b81d00d58afd422b0cade7eefc686927";
const ADOPTION: &str = "88892bcd7d535e33a72029335a88bebf243816f258d93d34f6bfcb8be37f9c74";
const EXCHANGE: &str = "b0bc916df0c92b565ccc6ded8654154d42677570a28bc897600cf7be0385ce31";
const EXCHANGE_CEIL: &str = "1173f99677fd8f7016cd00a5995af093d9fc7a33a68077d7b8803fc0ba7faa01";
const PROTOCOL: &str = "87d77e94148cbf465de22a12a0cec0c636032b0a9c894d13183b66854be7420b";
const ISSUER: &str = "90d0b5ff7fab215833288a4bd0498071f85e2dc363eeddddc58cca777d11590c";

fn bound(
    read: &mut impl FnMut(&Value) -> Result<Vec<u8>>,
    reference: &Value,
    expected: &str,
    name: &str,
) -> Result<Vec<u8>> {
    if reference["sha256"] != expected {
        return Err(invalid(format!("native197 {name} identity differs")));
    }
    let raw = read(reference)?;
    hash_ref(reference, &raw, name)?;
    Ok(raw)
}

fn match_ref(actual: &Value, expected: &Value) -> bool {
    actual["sha256"] == expected["sha256"] && actual["path"] == expected["path"]
}

pub(super) fn exchange(
    config: &Value,
    read: &mut impl FnMut(&Value) -> Result<Vec<u8>>,
    event: Exchange,
) -> Result<Exchange> {
    let (descriptor_sha, endpoint) = match event {
        Exchange::Fire601989Floor => (EXCHANGE, "floor"),
        Exchange::Fire601989Ceil => (EXCHANGE_CEIL, "ceil"),
        _ => return Err(invalid("exchange outside the original FIRE 601989 carrier")),
    };
    let descriptor = json(&bound(
        read,
        &config["share_exchange_ref"],
        descriptor_sha,
        "601989 descriptor",
    )?)?;
    if descriptor["event"]
        != serde_json::json!({"event_id":"601989_20250904","old_code":"601989.SH","new_code":"600150.SH",
        "record_date":"2025-09-04","effective_date":"2025-09-05","release_date":"2025-09-16",
        "ratio_numerator":1339,"ratio_denominator":10000,"endpoint":endpoint,"protocol_sha":PROTOCOL,"source_sha":ISSUER,
        "locked_rights_valuation":"same_day_successor_raw_close","quantity_status":"research_integer_endpoint_not_broker_allocation"})
    {
        return Err(invalid("native197 601989 event terms differ"));
    }
    bound(
        read,
        &descriptor["protocol_ref"],
        PROTOCOL,
        "601989 protocol",
    )?;
    bound(
        read,
        &descriptor["source_ref"],
        ISSUER,
        "601989 issuer source",
    )?;
    let admitted = &descriptor["market_admission_ref"];
    let raw = read(admitted)?;
    hash_ref(admitted, &raw, "601989 actual successor market admission")?;
    Ok(event)
}

/// Pinned pre-native197 carrier for independent read-back of the nonzero
/// exchange exposure in the signed FIRE43 control and candidate books.
#[cfg(test)]
pub fn load_fire43_exchange_audit_market(
    approved: &Value,
    market_manifest: &[u8],
    market_bytes: &[u8],
    quote_bytes: &[u8],
    mut read: impl FnMut(&Value) -> Result<Vec<u8>>,
) -> Result<FireNative197Market> {
    let execution = &approved["execution"];
    let (identity, event) = match execution["comparison_id"].as_str() {
        Some(
            "campaign:7f895d41fe5760af9afa9db1dd6249ec7205351fbb21884200fb0ab9c088d059:FIRE43-01",
        ) => (
            "7f895d41fe5760af9afa9db1dd6249ec7205351fbb21884200fb0ab9c088d059",
            Exchange::Fire601989Ceil,
        ),
        Some(
            "campaign:7e28193a04f92d1d07e73151f7994e64dfaea9dac189514ddaa52436610fb269:FIRE43-01",
        ) => (
            "7e28193a04f92d1d07e73151f7994e64dfaea9dac189514ddaa52436610fb269",
            Exchange::Fire601989Floor,
        ),
        _ => return Err(invalid("not a signed FIRE43 exchange witness")),
    };
    if approved["lane"] != "bank_fire_cashflow"
        || approved["runner"] != "historical"
        || execution["schema"] != "historical_legacy_campaign_replay_v1"
        || execution["cohort"] != "continuous"
    {
        return Err(invalid("not the signed FIRE43 exchange witness"));
    }
    let reference = &execution["plan_ref"];
    let campaign = json(&bound(
        &mut read,
        reference,
        as_text(&reference["sha256"])?,
        "FIRE43 audited comparison",
    )?)?;
    if hash(&campaign)? != identity {
        return Err(invalid("FIRE43 comparison identity differs"));
    }
    let provider = &campaign["delivery_contract"]["base_provider"];
    let config = &provider["config"];
    if config["source_identity"] != FIRE_SOURCE || config["strategy_id"] != FIRE_STRATEGY {
        return Err(invalid("FIRE43 execution contract differs"));
    }
    bound(
        &mut read,
        &provider["entrypoint"],
        V6,
        "FIRE43 original v6 carrier",
    )?;
    let catalog = json(&bound(
        &mut read,
        &config["target_catalog_ref"],
        CATALOG,
        "FIRE43 original formation witnesses",
    )?)?;
    let snapshot = fire_manifest(market_manifest, FIRE_SOURCE)?;
    hash_ref(
        &snapshot["entries"]["market.json"],
        market_bytes,
        "FIRE43 original market.json",
    )?;
    hash_ref(
        &snapshot["entries"]["quotes.npz"],
        quote_bytes,
        "FIRE43 original quotes.npz",
    )?;
    Ok(FireNative197Market {
        market: fire_market(market_bytes, quote_bytes)?,
        exchange: exchange(config, &mut read, event)?,
        item: "FIRE43-01".to_owned(),
        campaign,
        role_catalog: catalog["items"]["FIRE43-01"].clone(),
        catalog_days: catalog["global_formations"].clone(),
        base_ref: snapshot["entries"]["base_targets.parquet"].clone(),
        approved: approved.clone(),
    })
}

fn candidate_id(experiment: &Value) -> Result<String> {
    let fields = [
        "lane",
        "formula",
        "sources",
        "timing",
        "universe",
        "holding_sessions",
        "decision_time",
        "execution_time",
        "timezone",
    ];
    let selected: Map<String, Value> = fields
        .into_iter()
        .filter_map(|key| {
            experiment.get(key).map(|value| {
                (
                    key.to_owned(),
                    value.as_str().map_or_else(
                        || value.clone(),
                        |text| Value::String(text.split_whitespace().collect::<Vec<_>>().join(" ")),
                    ),
                )
            })
        })
        .collect();
    hash(&Value::Object(selected))
}

pub struct FireNative197Market {
    market: Market,
    exchange: Exchange,
    item: String,
    campaign: Value,
    role_catalog: Value,
    catalog_days: Value,
    base_ref: Value,
    approved: Value,
}

enum FormationInput<'a> {
    AuditWitness(&'a [u8]),
    Regenerated(Vec<Target>),
}

pub enum FireNative197FormationInput<'a> {
    AnnualMargin(Fire49Input<'a>),
    MonthlyCash {
        annual: Fire49Input<'a>,
        actions: &'a [u8],
    },
    CompleteAnnualCash {
        features: &'a [u8],
        actions: &'a [u8],
    },
    SeasonalBudget {
        features: &'a [u8],
        actions: &'a [u8],
        prices: &'a [u8],
        calendar: &'a [NaiveDate],
    },
    Turnover(&'a FireAmountInputs),
}

impl FireNative197Market {
    pub fn item(&self) -> &str {
        &self.item
    }

    /// Use the original frozen target stream only to audit existing historical books.
    pub fn historical_audit_input(
        self,
        role: &str,
        scenario: &str,
        targets_raw: &[u8],
    ) -> Result<Input> {
        self.account(role, scenario, FormationInput::AuditWitness(targets_raw))
    }

    pub fn form_fire49_account(
        self,
        role: &str,
        scenario: &str,
        sources: Fire49Input<'_>,
    ) -> Result<Input> {
        self.form_account(
            role,
            scenario,
            FireNative197FormationInput::AnnualMargin(sources),
        )
    }

    pub fn form_account(
        self,
        role: &str,
        scenario: &str,
        sources: FireNative197FormationInput<'_>,
    ) -> Result<Input> {
        use FireNative197FormationInput::*;
        let mut formation = match (
            as_text(&self.role_catalog["experiment"]["formula_key"])?,
            sources,
        ) {
            ("bank_fire_cashflow:fire49:recurring_margin:v1", AnnualMargin(input)) => {
                form_fire49(input)?
            }
            (
                "bank_fire_cashflow:fire54:cash_quarter_floor:v2",
                MonthlyCash { annual, actions },
            ) => form_fire54(annual, actions)?,
            (
                "bank_fire_cashflow:fire65:annual_cash_floor:v1",
                CompleteAnnualCash { features, actions },
            ) => form_fire65(features, actions)?,
            (
                "bank_fire_cashflow:fire66:season_due_budget:v1",
                SeasonalBudget {
                    features,
                    actions,
                    prices,
                    calendar,
                },
            ) => form_fire66(features, actions, prices, calendar)?,
            ("bank_fire_cashflow:fire69:negative_amount_impact:v1", Turnover(input)) => {
                input.form(FireAmountRule::NegativeAmountImpact)?
            }
            ("bank_fire_cashflow:fire70:amount_move_alignment:v1", Turnover(input)) => {
                input.form(FireAmountRule::AmountMoveAlignment)?
            }
            _ => {
                return Err(invalid(
                    "native197 formation source has no admitted rule for this candidate",
                ))
            }
        };
        let rows = formation.targets.remove(role).ok_or_else(|| {
            invalid("native197 account needs a migrated candidate or control role")
        })?;
        let targets = rows
            .into_iter()
            .map(|row| Target {
                formation_date: row.formation_date,
                ts_code: row.ts_code,
                target_weight: row.target_weight,
                priority: None,
            })
            .collect();
        self.account(role, scenario, FormationInput::Regenerated(targets))
    }

    fn account(self, role: &str, scenario: &str, formation: FormationInput<'_>) -> Result<Input> {
        let cohort = as_text(&self.approved["execution"]["cohort"])?;
        if array(&self.approved["accounts"])?
            .iter()
            .filter(|row| {
                row["role"] == role && row["scenario"] == scenario && row["cohort"] == cohort
            })
            .count()
            != 1
        {
            return Err(invalid(
                "native197 account role, cohort or scenario differs",
            ));
        }
        let is_base = matches!(role, "base:candidate" | "deployed");
        let origin = if is_base { "candidate" } else { role };
        let job = if scenario == "normal" {
            origin.to_owned()
        } else {
            format!("{origin}_{scenario}")
        };
        let mut jobs = array(&self.campaign["account_jobs"])?
            .iter()
            .filter(|row| row[0] == job && row[1] == origin);
        let terms = jobs
            .next()
            .ok_or_else(|| invalid("native197 account job missing"))?;
        if jobs.next().is_some() || array(terms)?.len() != 5 {
            return Err(invalid("ambiguous native197 account job"));
        }
        let cost = terms[2]
            .as_f64()
            .filter(|cost| matches!(cost, 1.0 | 2.0))
            .ok_or_else(|| invalid("native197 cost rule differs"))?;
        let delay = terms[3]
            .as_u64()
            .filter(|lag| matches!(lag, 1 | 2))
            .ok_or_else(|| invalid("native197 execution lag differs"))?
            as usize;
        let withdrawal = terms[4]
            .as_bool()
            .ok_or_else(|| invalid("native197 withdrawal rule missing"))?;
        let sessions = array(&self.campaign["delivery_contract"]["sessions"])?;
        let start = day(sessions
            .first()
            .ok_or_else(|| invalid("native197 session list is empty"))?)?
        .to_string();
        let end = day(sessions.last().unwrap())?.to_string();
        let first = self
            .market
            .sessions
            .binary_search(&start)
            .map_err(|_| invalid("native197 opening session not in execution market"))?;
        let last = self
            .market
            .sessions
            .binary_search(&end)
            .map_err(|_| invalid("native197 closing session not in execution market"))?;
        if first >= last
            || self.market.sessions[first..=last]
                .iter()
                .map(String::as_str)
                .ne(sessions.iter().map(|date| date.as_str().unwrap_or("")))
        {
            return Err(invalid("native197 execution calendar differs"));
        }
        let lower = &self.market.sessions[first
            .checked_sub(2)
            .ok_or_else(|| invalid("native197 initial formation lag missing"))?];
        let policy = if is_base {
            let FormationInput::AuditWitness(targets_raw) = &formation else {
                return Err(invalid(
                    "native197 deployed DailyCarry has no native original formation here",
                ));
            };
            hash_ref(
                &self.base_ref,
                targets_raw,
                "native197 deployed DailyCarry witness",
            )?;
            Policy::DailyCarry
        } else {
            let direction = self.campaign["target_directions"][origin]
                .as_i64()
                .ok_or_else(|| invalid("native197 role lacks frozen direction"))?
                .to_string();
            let chosen = &self.role_catalog["directions"][direction];
            if chosen["coherent_stream"] != true || !array(&chosen["source_gaps"])?.is_empty() {
                return Err(invalid(
                    "native197 source gap or incoherent formation obligation",
                ));
            }
            if let FormationInput::AuditWitness(targets_raw) = &formation {
                hash_ref(
                    &chosen["targets_ref"],
                    targets_raw,
                    "native197 frozen formation witness for audit",
                )?;
            }
            Policy::Formation
        };
        let targets = match formation {
            FormationInput::AuditWitness(bytes) => fire_target_rows(bytes, lower, &end)?,
            FormationInput::Regenerated(targets) => targets
                .into_iter()
                .filter(|row| row.formation_date >= *lower && row.formation_date < end)
                .collect(),
        };
        if policy == Policy::Formation {
            let expected: BTreeSet<_> = array(&self.catalog_days)?
                .iter()
                .map(|value| day(value).map(|date| date.to_string()))
                .collect::<Result<_>>()?;
            if targets
                .iter()
                .map(|target| &target.formation_date)
                .collect::<BTreeSet<_>>()
                != expected
                    .iter()
                    .filter(|date| *date >= lower && *date < &end)
                    .collect()
            {
                return Err(invalid("native197 historical formation dates differ"));
            }
        }
        self.market.account(
            targets,
            AccountTerms {
                start,
                end,
                capital: 1_000_000.0,
                cost,
                delay,
                policy,
                withdrawal,
                mixed: false,
                exchange: Some(self.exchange),
                live_cost: false,
            },
        )
    }
}

pub fn load_fire_native197_market(
    approved: &Value,
    market_manifest: &[u8],
    market_bytes: &[u8],
    quote_bytes: &[u8],
    mut read: impl FnMut(&Value) -> Result<Vec<u8>>,
) -> Result<FireNative197Market> {
    let execution = &approved["execution"];
    if approved["lane"] != "bank_fire_cashflow"
        || approved["runner"] != "historical"
        || execution["schema"] != "historical_legacy_campaign_replay_v1"
        || execution.get("share_exchange_amendment").is_some()
        || execution.get("cost_policy").is_some()
    {
        return Err(invalid(
            "native197 historical lane or execution policy differs",
        ));
    }
    let campaign = json(&bound(
        &mut read,
        &execution["plan_ref"],
        as_text(&execution["plan_ref"]["sha256"])?,
        "native197 campaign",
    )?)?;
    let identifier = as_text(&execution["comparison_id"])?;
    let (plan_id, item) = identifier
        .strip_prefix("campaign:")
        .and_then(|value| value.split_once(':'))
        .ok_or_else(|| invalid("native197 comparison identity differs"))?;
    if plan_id != hash(&campaign)?
        || campaign["lane"] != approved["lane"]
        || campaign["initial_cash"].as_f64() != Some(1_000_000.0)
    {
        return Err(invalid("native197 campaign or scoped candidate differs"));
    }
    let experiments = array(&campaign["experiments"])?;
    let [experiment] = experiments else {
        return Err(invalid("native197 expects the admitted single candidate"));
    };
    let cid = candidate_id(experiment)?;
    if experiment["item_id"] != item
        || campaign["historical_supplement"]["definitions"][item] != cid
    {
        return Err(invalid("native197 experiment economic identity differs"));
    }
    let provider = &campaign["delivery_contract"]["base_provider"];
    let config = &provider["config"];
    if provider["function"] != "prepare"
        || config["strategy_id"] != FIRE_STRATEGY
        || config["source_identity"] != FIRE_SOURCE
    {
        return Err(invalid("native197 Base or source snapshot differs"));
    }
    bound(
        &mut read,
        &provider["entrypoint"],
        CARRIER,
        "native197 carrier",
    )?;
    bound(
        &mut read,
        &provider["dependency_modules"]["fire_period_provider_v6"],
        V6,
        "native197 v6 market carrier",
    )?;
    let old = json(&bound(
        &mut read,
        &config["native197_Source50_descriptor_ref"],
        SOURCE50,
        "original Source50 descriptor",
    )?)?;
    let mut original_config = config
        .as_object()
        .ok_or_else(|| invalid("missing native197 provider config"))?
        .clone();
    for field in [
        "native197_manifest_ref",
        "native197_Source50_descriptor_ref",
        "native197_parent_route_adoption_ref",
    ] {
        original_config.remove(field);
    }
    if old["function"] != "prepare"
        || old["config"] != Value::Object(original_config)
        || !match_ref(
            &old["dependency_modules"]["fire_period_provider_v6"],
            &provider["dependency_modules"]["fire_period_provider_v6"],
        )
    {
        return Err(invalid(
            "native197 original Source50 economic contract differs",
        ));
    }
    let manifest = json(&bound(
        &mut read,
        &config["native197_manifest_ref"],
        CROSSWALK,
        "native197 CID crosswalk",
    )?)?;
    let catalog = json(&bound(
        &mut read,
        &config["target_catalog_ref"],
        CATALOG,
        "native197 original coherent catalog",
    )?)?;
    let adoption = json(&bound(
        &mut read,
        &config["native197_parent_route_adoption_ref"],
        ADOPTION,
        "native197 original source admission",
    )?)?;
    if manifest["schema"] != "native_FIRE197_existing_catalog_CID_crosswalk_v2"
        || manifest["definitions"] != 197
        || array(&manifest["members"])?.len() != 197
        || array(&manifest["excluded"])?.len() != 15
        || catalog["coherent_streams"] != true
        || catalog["items"].as_object().map(Map::len) != Some(212)
        || adoption["schema"] != "native_FIRE197_Root_route_adoption_v1"
        || adoption["status"] != "approved_original_native197_route_source_only"
        || adoption["original_formula_source_chain_accepted"] != true
        || !match_ref(&adoption["carrier_ref"], &provider["entrypoint"])
        || !match_ref(&adoption["catalog_ref"], &config["target_catalog_ref"])
        || !match_ref(&adoption["manifest_ref"], &config["native197_manifest_ref"])
        || !match_ref(
            &adoption["original_Source50_descriptor_ref"],
            &config["native197_Source50_descriptor_ref"],
        )
    {
        return Err(invalid("native197 original source/CID admission differs"));
    }
    let mut matches = array(&manifest["members"])?
        .iter()
        .filter(|member| member["candidate_id"] == cid);
    let member = matches
        .next()
        .ok_or_else(|| invalid("native197 full candidate identity not found"))?;
    let row = &catalog["items"][item];
    if matches.next().is_some()
        || member["catalog_key"] != item
        || row["candidate_id"] != cid
        || row["experiment"] != *experiment
        || member["experiment"] != *experiment
        || member["strategy_key"] != row["key"]
        || member["original_plan_ref"] != row["original_plan_ref"]
        || member["research_policy"] != row["research_policy"]
        || member["account_jobs"] != row["account_jobs"]
        || row["account_jobs"] != campaign["account_jobs"]
        || member["target_directions"] != row["target_directions"]
        || row["target_directions"] != campaign["target_directions"]
    {
        return Err(invalid(
            "native197 full economic identity or role contract differs",
        ));
    }
    let directions = array(&member["directions"])?;
    if row["directions"].as_object().map(Map::len) != Some(directions.len()) {
        return Err(invalid("native197 direction inventory differs"));
    }
    for record in directions {
        let direction = &row["directions"][as_text(&record["direction_key"])?];
        for field in [
            "role",
            "direction",
            "status",
            "coherent_stream",
            "targets_ref",
            "receipt_ref",
            "original_target_ref",
            "original_receipt_ref",
            "original_plan_ref",
            "source_gaps",
            "expected_formations",
            "source_version_overlap_changed_weight_rows",
        ] {
            if direction[field] != record[field] {
                return Err(invalid(format!(
                    "native197 frozen direction differs: {field}"
                )));
            }
        }
    }
    let snapshot = fire_manifest(market_manifest, FIRE_SOURCE)?;
    hash_ref(
        &snapshot["entries"]["market.json"],
        market_bytes,
        "native197 market.json",
    )?;
    hash_ref(
        &snapshot["entries"]["quotes.npz"],
        quote_bytes,
        "native197 quotes.npz",
    )?;
    let exchange = exchange(config, &mut read, Exchange::Fire601989Floor)?;
    let market = fire_market(market_bytes, quote_bytes)?;
    let successor = market
        .codes
        .iter()
        .position(|code| code == "600150.SH")
        .ok_or_else(|| invalid("native197 actual successor missing"))?;
    if !market.stocks.iter().any(|code| code == "600150.SH")
        || !market.stocks.iter().any(|code| code == "601989.SH")
    {
        return Err(invalid(
            "native197 successor or predecessor stock classification missing",
        ));
    }
    let lock = market
        .sessions
        .binary_search_by(|day| day.as_str().cmp("2025-09-05"))
        .map_err(|_| invalid("native197 lock date missing"))?;
    let release = market
        .sessions
        .binary_search_by(|day| day.as_str().cmp("2025-09-16"))
        .map_err(|_| invalid("native197 release date missing"))?;
    if lock >= release
        || !market.quotes[lock..=release]
            .iter()
            .all(|row| row[successor].close.is_some_and(positive))
    {
        return Err(invalid(
            "native197 actual raw successor mark missing during lock",
        ));
    }
    Ok(FireNative197Market {
        market,
        exchange,
        item: item.to_owned(),
        campaign,
        role_catalog: row.clone(),
        catalog_days: catalog["global_formations"].clone(),
        base_ref: snapshot["entries"]["base_targets.parquet"].clone(),
        approved: approved.clone(),
    })
}
