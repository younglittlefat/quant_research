//! FIRE69 and FIRE70: same raw turnover and price clock, distinct statistical signals.
use super::{
    fire49::{pick, score_population, Fire49Formation, Fire49Receipt, Fire49Target, Listed},
    fire65::{paid_income_groups, IncomeSource},
    fire_paid_cash::FirePaidCash,
    *,
};

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum FireAmountRule {
    NegativeAmountImpact,
    AmountMoveAlignment,
}

#[derive(Clone, Copy, Default)]
struct Turnover {
    open: Option<f64>,
    close: Option<f64>,
    volume: Option<f64>,
    amount: Option<f64>,
    suspended: bool,
    present: bool,
}

fn turnover(prices: &[u8], calendar: &[NaiveDate]) -> Result<BTreeMap<String, Vec<Turnover>>> {
    let mut observations = BTreeMap::<String, Vec<Turnover>>::new();
    read_rows(prices, |row| {
        let date = parquet_date(&row, "trade_date")?;
        let Ok(index) = calendar.binary_search(&date) else {
            return Err(invalid(
                "FIRE turnover is dated outside the admitted market calendar",
            ));
        };
        let symbol = text(&row, "ts_code")?;
        let entry = &mut observations
            .entry(symbol.to_owned())
            .or_insert_with(|| vec![Turnover::default(); calendar.len()])[index];
        if entry.present {
            return Err(invalid("duplicated FIRE turnover quote"));
        }
        let close = optional_number(&row, "close")?;
        let volume = optional_number(&row, "volume")?;
        let amount = optional_number(&row, "amount")?
            .map(|value| value * 1000.0)
            .filter(|value| positive(*value));
        if amount.is_some() {
            for (source, native, tolerance) in [
                ("source_close", close, 1e-6),
                ("source_volume", volume, 1e-5),
            ] {
                let actual = optional_number(&row, source)?;
                if !actual.zip(native).is_some_and(|(left, right)| {
                    (left - right).abs() <= tolerance + 1e-6 * right.abs()
                }) {
                    return Err(invalid(format!(
                        "FIRE raw turnover source quote differs: {date}/{symbol}/{source}"
                    )));
                }
            }
        }
        let suspended = match column(&row, "suspended")? {
            Field::Bool(value) => *value,
            _ => return Err(invalid("FIRE turnover lacks native suspension marker")),
        };
        *entry = Turnover {
            open: optional_number(&row, "open")?,
            close,
            volume,
            amount,
            suspended,
            present: true,
        };
        Ok(())
    })?;
    Ok(observations)
}

fn factors(
    rule: FireAmountRule,
    prices: &[Turnover],
    dates: &[NaiveDate],
    symbol: &str,
    events: &FirePaidCash,
) -> Option<[f64; 4]> {
    let mut valid = Vec::new();
    let mut adjacency = 0;
    let mut previous = false;
    for (&date, pair) in dates.iter().zip(prices.windows(2)) {
        let old = pair[0];
        let row = pair[1];
        let observation = if !row.suspended
            && !old.suspended
            && !events.excludes_daily_return(symbol, date)
            && row.open.is_some_and(positive)
            && row.volume.is_some_and(positive)
            && old.volume.is_some_and(positive)
        {
            row.close
                .filter(|num| positive(*num))
                .zip(old.close.filter(|num| positive(*num)))
                .zip(row.amount)
                .map(|((close, prior), amount)| ((close / prior).ln(), amount))
        } else {
            None
        };
        if let Some(value) = observation {
            valid.push(value);
        }
        adjacency += usize::from(previous && observation.is_some());
        previous = observation.is_some();
    }
    if valid.len() < 90 {
        return None;
    }
    let count = valid.len() as f64;
    let amounts = valid.iter().map(|(_, amount)| amount).sum::<f64>() / count;
    let mean_abs = valid.iter().map(|(daily, _)| daily.abs()).sum::<f64>() / count;
    let mean_ratio = valid
        .iter()
        .map(|(daily, amount)| daily.abs() / amount)
        .sum::<f64>()
        / count;
    if rule == FireAmountRule::NegativeAmountImpact {
        let losses: Vec<_> = valid.iter().filter(|(daily, _)| *daily < 0.0).collect();
        if losses.len() < 20 || valid.iter().filter(|(daily, _)| *daily > 0.0).count() < 20 {
            return None;
        }
        let size = losses.len() as f64;
        let impact = losses
            .iter()
            .map(|(daily, amount)| daily.abs() / amount)
            .sum::<f64>()
            / size;
        let magnitude = losses.iter().map(|(daily, _)| daily.abs()).sum::<f64>() / size;
        Some([-impact, -mean_ratio, -magnitude, amounts])
    } else {
        if adjacency < 60 {
            return None;
        }
        let log_mean = valid.iter().map(|(_, amount)| amount.ln()).sum::<f64>() / count;
        let (mut product, mut log_var, mut abs_var) = (0.0, 0.0, 0.0);
        for &(daily, amount) in &valid {
            let a = amount.ln() - log_mean;
            let b = daily.abs() - mean_abs;
            product += a * b;
            log_var += a * a;
            abs_var += b * b;
        }
        let scale = (log_var / count).sqrt() * (abs_var / count).sqrt();
        positive(scale).then_some([product / count / scale, amounts, -mean_abs, -mean_ratio])
    }
}

pub struct FireAmountInputs {
    events: FirePaidCash,
    groups: BTreeMap<NaiveDate, Vec<(Listed, f64)>>,
    quotes: BTreeMap<String, Vec<Turnover>>,
    calendar: Vec<NaiveDate>,
}

impl FireAmountInputs {
    pub fn new(
        features: &[u8],
        actions: &[u8],
        prices: &[u8],
        calendar: Vec<NaiveDate>,
    ) -> Result<Self> {
        if calendar.windows(2).any(|pair| pair[0] >= pair[1]) {
            return Err(invalid("FIRE turnover calendar is not ordered"));
        }
        let events = FirePaidCash::from_parquet(actions)?;
        let groups = paid_income_groups(features, IncomeSource::FrozenFeaturePanel)?;
        let quotes = turnover(prices, &calendar)?;
        Ok(Self {
            events,
            groups,
            quotes,
            calendar,
        })
    }

    pub fn form(&self, rule: FireAmountRule) -> Result<Fire49Formation> {
        let Self {
            events,
            groups,
            quotes,
            calendar,
        } = self;
        let start = parse_date("2022-07-06")?;
        let mut formation = Fire49Formation::default();
        for (&day, group) in groups {
            let template: Vec<_> = group.iter().map(|(row, _)| row.clone()).collect();
            let (_, qualified, std, announced) = pick(&template, "candidate")?;
            let mut industry = BTreeMap::<_, usize>::new();
            for row in &template {
                *industry.entry(row.industry.as_str()).or_default() += 1;
            }
            let warmup = day < start;
            let window = if warmup {
                None
            } else {
                let end = calendar
                    .binary_search(&day)
                    .map_err(|_| invalid("FIRE amount formation missing from market calendar"))?;
                let first = end.checked_sub(120).ok_or_else(|| {
                    invalid("FIRE amount source needs 120 observed sessions and a preceding close")
                })?;
                Some((first, end))
            };
            let mut population = Vec::new();
            for (row, price) in group {
                if industry[row.industry.as_str()] < 4
                    || price * 100.0 > 43000.0
                    || !events.eligible_share_units(&row.symbol, day)
                {
                    continue;
                }
                let values = if let Some((first, end)) = window {
                    quotes.get(&row.symbol).and_then(|history| {
                        factors(
                            rule,
                            &history[first..=end],
                            &calendar[first + 1..=end],
                            &row.symbol,
                            &events,
                        )
                    })
                } else {
                    Some([row.parent; 4])
                };
                if let Some(values) =
                    values.filter(|values| values.iter().all(|value| value.is_finite()))
                {
                    population.push((row, values));
                }
            }
            if population.len() < 40 {
                return Err(invalid(format!(
                    "FIRE turnover common source pool undersized on {day}"
                )));
            }
            let date = day.to_string();
            for (role, field) in [
                ("candidate", 0),
                ("control", 1),
                ("parent", 2),
                ("extra", 3),
                ("reverse", 0),
            ] {
                let scores = if warmup && rule == FireAmountRule::NegativeAmountImpact {
                    population.iter().map(|(_, value)| value[field]).collect()
                } else {
                    score_population(
                        &population
                            .iter()
                            .map(|(row, values)| (*row, values[field]))
                            .collect::<Vec<_>>(),
                    )?
                    .0
                };
                let mut choices: Vec<_> = (0..population.len()).collect();
                let reverse = role == "reverse" && !warmup;
                choices.sort_unstable_by(|&a, &b| {
                    (if reverse {
                        scores[a].total_cmp(&scores[b])
                    } else {
                        scores[b].total_cmp(&scores[a])
                    })
                    .then_with(|| population[a].0.symbol.cmp(&population[b].0.symbol))
                });
                let mut sectors = BTreeMap::<_, usize>::new();
                let mut targets = Vec::new();
                for index in choices {
                    let row = population[index].0;
                    let count = sectors.entry(row.industry.as_str()).or_default();
                    if *count >= 2 {
                        continue;
                    }
                    *count += 1;
                    targets.push(Fire49Target {
                        formation_date: date.clone(),
                        ts_code: row.symbol.clone(),
                        target_weight: 0.05,
                        available_at: row.annual_available.to_string(),
                        industry: row.industry.clone(),
                        feature: Some(scores[index]),
                        beta120: Some(row.listed[2]),
                        circ_mv: Some(row.listed[0]),
                        adv20: Some(row.listed[1]),
                    });
                    if targets.len() == 10 {
                        break;
                    }
                }
                if targets.len() != 10 {
                    return Err(invalid(
                        "FIRE amount pool cannot satisfy the original industry cap",
                    ));
                }
                for (symbol, weight) in [("511010.SH", 0.35), ("511260.SH", 0.15)] {
                    targets.push(Fire49Target {
                        formation_date: date.clone(),
                        ts_code: symbol.to_owned(),
                        target_weight: weight,
                        available_at: date.clone(),
                        industry: "government_fund".to_owned(),
                        feature: None,
                        beta120: None,
                        circ_mv: None,
                        adv20: None,
                    });
                }
                targets.sort_unstable_by(|a, b| a.ts_code.cmp(&b.ts_code));
                formation.targets.entry(role).or_default().extend(targets);
                formation
                    .receipts
                    .entry(role)
                    .or_default()
                    .push(Fire49Receipt {
                        formation_date: date.clone(),
                        source_ann_max: announced.to_string(),
                        source_qualified: qualified,
                        selected: 10,
                        residual_std: std,
                        formation_gross: 1.0,
                        economic_policy: None,
                    });
            }
        }
        Ok(formation)
    }
}
