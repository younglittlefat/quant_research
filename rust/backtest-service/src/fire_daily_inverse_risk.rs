//! Original FIRE daily bank risk sleeve and the clock-preserving C207 prefix.
use super::{fire_deployed::FireBaseTarget, *};
use crate::trend_signal_rolling::numpy_sum;

#[derive(Serialize)]
pub struct RiskTarget {
    formation_date: String,
    ts_code: String,
    target_weight: f64,
    available_at: String,
    feature: f64,
}

#[derive(Serialize)]
pub struct RiskReceipt {
    formation_date: String,
    source_qualified: usize,
    formation_gross: f64,
    economic_policy: &'static str,
}

#[derive(Serialize)]
pub struct FireDailyFormation {
    pub targets: BTreeMap<&'static str, Vec<RiskTarget>>,
    pub receipts: BTreeMap<&'static str, Vec<RiskReceipt>>,
}

impl FireDailyFormation {
    pub(super) fn into_account_targets(mut self, role: &str) -> Result<Vec<Target>> {
        self.targets
            .remove(role)
            .ok_or_else(|| invalid("daily bank sleeve role is absent"))
            .map(|rows| {
                rows.into_iter()
                    .map(|row| Target {
                        formation_date: row.formation_date,
                        ts_code: row.ts_code,
                        target_weight: row.target_weight,
                        priority: None,
                    })
                    .collect()
            })
    }
}

pub fn form_fire_inverse_risk(
    base: &FireBaseFormation,
    manifest: &[u8],
    market_bytes: &[u8],
    quote_bytes: &[u8],
    source_identity: &str,
    cohort_entry: &str,
    source_end: &str,
    initial_lag: usize,
) -> Result<FireDailyFormation> {
    if !matches!(initial_lag, 1 | 2) {
        return Err(invalid(
            "daily bank sleeve source supports the original one- or two-session opening lag",
        ));
    }
    let manifest = fire_manifest(manifest, source_identity)?;
    hash_ref(
        &manifest["entries"]["market.json"],
        market_bytes,
        "daily bank sleeve actual market",
    )?;
    hash_ref(
        &manifest["entries"]["quotes.npz"],
        quote_bytes,
        "daily bank sleeve actual quotes",
    )?;
    let market = fire_market(market_bytes, quote_bytes)?;
    form_inverse_risk_on_market(base, &market, cohort_entry, source_end, initial_lag)
}

pub(super) fn form_inverse_risk_on_market(
    base: &FireBaseFormation,
    market: &Market,
    cohort_entry: &str,
    source_end: &str,
    initial_lag: usize,
) -> Result<FireDailyFormation> {
    let opening = market
        .sessions
        .binary_search(&parse_date(cohort_entry)?.to_string())
        .map_err(|_| invalid("daily bank sleeve cohort entry is outside source"))?;
    let first = opening
        .checked_sub(initial_lag)
        .ok_or_else(|| invalid("daily bank sleeve initial formation lag is absent"))?;
    let last = market
        .sessions
        .binary_search(&parse_date(source_end)?.to_string())
        .map_err(|_| invalid("daily bank sleeve source end is outside market"))?;
    let codes: BTreeMap<_, _> = market
        .codes
        .iter()
        .enumerate()
        .map(|(i, code)| (code.as_str(), i))
        .collect();
    let stocks: BTreeSet<_> = market.stocks.iter().map(String::as_str).collect();
    let gold = *codes
        .get("518880.SH")
        .ok_or_else(|| invalid("daily bank sleeve gold quote missing"))?;
    let supported_codes: BTreeSet<_> = base
        .targets
        .iter()
        .filter(|row| stocks.contains(row.ts_code.as_str()))
        .map(|row| {
            codes
                .get(row.ts_code.as_str())
                .copied()
                .ok_or_else(|| invalid("daily bank sleeve stock quote missing"))
        })
        .chain(std::iter::once(Ok(gold)))
        .collect::<Result<_>>()?;
    let mut history = BTreeMap::new();
    for code in supported_codes {
        let closes: Vec<_> = market.quotes.iter().map(|row| row[code].close).collect();
        let mut returns = vec![None; market.sessions.len()];
        for (index, values) in closes.windows(2).enumerate() {
            returns[index + 1] = values[1]
                .zip(values[0])
                .map(|(close, prior)| close / prior - 1.0)
                .filter(|value| value.is_finite());
        }
        for action in market
            .actions
            .iter()
            .filter(|action| action.ts_code == market.codes[code])
        {
            if let Ok(index) = market.sessions.binary_search(&action.ex_date) {
                if index == 0 {
                    continue;
                }
                if let Some(previous) = closes[index - 1].filter(|price| positive(*price)) {
                    let cash = action
                        .cash_per_share
                        .as_f64()
                        .ok_or_else(|| invalid("daily bank sleeve dividend amount is missing"))?;
                    returns[index] = closes[index]
                        .map(|close| (close * (1.0 + action.share_ratio) + cash) / previous - 1.0);
                }
            }
        }
        history.insert(code, returns);
    }
    let mut groups = BTreeMap::<_, Vec<&FireBaseTarget>>::new();
    for row in &base.targets {
        if row.formation_date >= market.sessions[first]
            && row.formation_date <= market.sessions[last]
        {
            groups
                .entry(row.formation_date.as_str())
                .or_default()
                .push(row);
        }
    }
    if !groups.contains_key(market.sessions[first].as_str()) {
        return Err(invalid(
            "daily bank sleeve initial Base formation is absent",
        ));
    }
    let mut formation = FireDailyFormation {
        targets: BTreeMap::new(),
        receipts: BTreeMap::new(),
    };
    for (date, rows) in groups {
        let index = market.sessions[first..=last]
            .binary_search_by(|session| session.as_str().cmp(date))
            .map_err(|_| invalid("daily bank sleeve Base formation is outside the market"))?
            + first;
        let day = &market.sessions[index];
        let start = (index + 1)
            .checked_sub(126)
            .ok_or_else(|| invalid("daily bank sleeve has fewer than 126 total returns"))?;
        let mut used = BTreeSet::new();
        let portfolio: Vec<_> = rows
            .into_iter()
            .map(|row| {
                let code = *codes
                    .get(row.ts_code.as_str())
                    .ok_or_else(|| invalid("daily bank sleeve Base holding has no carrier"))?;
                if !used.insert(code) || !positive(row.target_weight) {
                    return Err(invalid(
                        "daily bank sleeve duplicate or invalid Base weight",
                    ));
                }
                Ok((row, code))
            })
            .collect::<Result<_>>()?;
        let mut vol = BTreeMap::new();
        let mut bank_weights = Vec::new();
        for (row, code) in &portfolio {
            if stocks.contains(row.ts_code.as_str()) {
                bank_weights.push(row.target_weight);
                let values = history[code][start..=index]
                    .iter()
                    .copied()
                    .collect::<Option<Vec<_>>>()
                    .ok_or_else(|| {
                        invalid(format!(
                            "daily bank sleeve missing 126 returns on {day}/{}",
                            row.ts_code
                        ))
                    })?;
                let mean = numpy_sum(&values) / 126.0;
                let centered: Vec<_> = values
                    .iter()
                    .map(|value| {
                        let deviation = value - mean;
                        deviation * deviation
                    })
                    .collect();
                let sigma = (numpy_sum(&centered) / 125.0).sqrt() * 252.0_f64.sqrt();
                if !positive(sigma) {
                    return Err(invalid(
                        "daily bank sleeve has invalid total-return volatility",
                    ));
                }
                vol.insert(*code, sigma);
            }
        }
        if vol.is_empty() || history[&gold][start..=index].iter().any(Option::is_none) {
            return Err(invalid(
                "daily bank sleeve inactive or incompletely observed",
            ));
        }
        let total = numpy_sum(&bank_weights);
        let sigmas: Vec<_> = portfolio
            .iter()
            .filter_map(|(_, code)| vol.get(code).copied())
            .collect();
        let feature = numpy_sum(&sigmas) / sigmas.len() as f64;
        for role in ["candidate", "control", "reverse"] {
            let score = |sigma: f64| match role {
                "candidate" => 1.0 / sigma,
                "reverse" => sigma,
                _ => 1.0,
            };
            let sum = numpy_sum(&sigmas.iter().map(|&sigma| score(sigma)).collect::<Vec<_>>());
            let rows: Vec<_> = portfolio
                .iter()
                .map(|(row, code)| RiskTarget {
                    formation_date: day.to_owned(),
                    ts_code: row.ts_code.clone(),
                    target_weight: vol
                        .get(code)
                        .map_or(row.target_weight, |&sigma| total * score(sigma) / sum),
                    available_at: day.to_owned(),
                    feature,
                })
                .collect();
            let gross = if initial_lag == 2 && index == first {
                numpy_sum(&rows.iter().map(|row| row.target_weight).collect::<Vec<_>>())
            } else {
                let (mut sum, mut correction) = (0.0, 0.0);
                for row in &rows {
                    let value = row.target_weight - correction;
                    let next = sum + value;
                    correction = (next - sum) - value;
                    sum = next;
                }
                sum
            };
            formation
                .receipts
                .entry(role)
                .or_default()
                .push(RiskReceipt {
                    formation_date: day.to_owned(),
                    source_qualified: rows.len(),
                    formation_gross: gross,
                    economic_policy: "deployed_daily_carry",
                });
            formation.targets.entry(role).or_default().extend(rows);
        }
    }
    Ok(formation)
}
