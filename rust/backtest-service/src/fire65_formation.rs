//! Three completed positive cash years, with the original same-pool controls.
use super::{
    fire49::{pick, Fire49Formation, Fire49Receipt, Fire49Target, Listed},
    fire_paid_cash::{AnnualCash, FirePaidCash},
    *,
};

pub(super) enum IncomeSource<'a> {
    EconomicPayments(&'a FirePaidCash),
    FrozenFeaturePanel,
}

pub(super) fn paid_income_groups(
    features: &[u8],
    source: IncomeSource<'_>,
) -> Result<BTreeMap<NaiveDate, Vec<(Listed, f64)>>> {
    let mut groups = BTreeMap::<NaiveDate, Vec<(Listed, f64)>>::new();
    let mut seen = BTreeSet::new();
    read_rows(features, |row| {
        let date = parquet_date(&row, "formation_date")?;
        let symbol = text(&row, "ts_code")?;
        if !seen.insert((date, symbol.to_owned())) {
            return Err(invalid("FIRE65 duplicate instrument on formation day"));
        }
        if matches!(column(&row, "industry")?, Field::Null)
            || matches!(column(&row, "available_at")?, Field::Null)
            || matches!(column(&row, "end_date")?, Field::Null)
        {
            return Ok(());
        }
        let available = parquet_date(&row, "available_at")?;
        let age = (date - parquet_date(&row, "end_date")?).num_days();
        if available > date || !(0..=550).contains(&age) {
            return Ok(());
        }
        let (Some(size), Some(adv), Some(beta), Some(vol), Some(payout), Some(price), Some(_)) = (
            optional_number(&row, "circ_mv")?,
            optional_number(&row, "adv20")?,
            optional_number(&row, "beta120")?,
            optional_number(&row, "vol120")?,
            optional_number(&row, "payout")?,
            optional_number(&row, "close_price")?,
            optional_number(&row, "momentum")?,
        ) else {
            return Ok(());
        };
        if size <= 0.0 || adv <= 1e7 || payout <= 0.0 || !positive(price) {
            return Ok(());
        }
        let yields = match source {
            IncomeSource::EconomicPayments(events) => events
                .economic_cash(symbol, date)
                .map(|cash| cash / price)
                .filter(|value| positive(*value))
                .map(|value| (value, value)),
            IncomeSource::FrozenFeaturePanel => {
                if optional_number(&row, "momentum_price_common")?.is_some() {
                    optional_number(&row, "paid_price_common")?
                        .zip(optional_number(&row, "paid_yield_1y")?)
                } else {
                    None
                }
            }
        };
        let Some((template_yield, role_yield)) = yields else {
            return Ok(());
        };
        groups.entry(date).or_default().push((
            Listed {
                symbol: symbol.to_owned(),
                industry: text(&row, "industry")?.to_owned(),
                listed: [size, adv, beta, vol],
                annual_available: available,
                announced: parquet_date(&row, "source_ann_date")?,
                candidate: Some(template_yield),
                parent: role_yield,
            },
            price,
        ));
        Ok(())
    })?;
    if groups.len() != 28 {
        return Err(invalid("FIRE65 requires all 28 frozen formations"));
    }
    Ok(groups)
}

pub fn form_fire65(features: &[u8], actions: &[u8]) -> Result<Fire49Formation> {
    let events = FirePaidCash::from_parquet(actions)?;
    let groups = paid_income_groups(features, IncomeSource::EconomicPayments(&events))?;
    let mut result = Fire49Formation::default();
    for (day, group) in groups {
        let (template, prices): (Vec<_>, Vec<_>) = group.into_iter().unzip();
        let (_, qualified, std, source_ann) = pick(&template, "candidate")?;
        let mut industry = BTreeMap::<_, usize>::new();
        for row in &template {
            *industry.entry(row.industry.clone()).or_default() += 1;
        }
        let eligible = |row: &Listed, price: f64| {
            industry[&row.industry] >= 4
                && price * 100.0 <= 49000.0
                && events.eligible_share_units(&row.symbol, day)
        };
        let mut yearly: Vec<_> = template
            .iter()
            .zip(prices)
            .filter_map(|(row, price)| {
                if !eligible(row, price) {
                    return None;
                }
                let AnnualCash {
                    min,
                    mean,
                    min_unpriced,
                    ..
                } = events.completed_annual(&row.symbol, day, price)?;
                Some((row, [min, mean, row.parent, min_unpriced]))
            })
            .collect();
        if yearly.len() < 40 {
            return Err(invalid(format!(
                "FIRE65 annual cash source pool undersized on {day}"
            )));
        }
        let date = day.to_string();
        for (role, field, reverse) in [
            ("candidate", 0, false),
            ("control", 1, false),
            ("parent", 2, false),
            ("extra", 3, false),
            ("reverse", 0, true),
        ] {
            yearly.sort_by(|(a, x), (b, y)| {
                (if reverse {
                    x[field].total_cmp(&y[field])
                } else {
                    y[field].total_cmp(&x[field])
                })
                .then_with(|| a.symbol.cmp(&b.symbol))
            });
            let mut sectors = BTreeMap::<_, usize>::new();
            let mut targets = Vec::new();
            for (row, features) in &yearly {
                let sector = sectors.entry(row.industry.as_str()).or_default();
                if *sector == 2 {
                    continue;
                }
                *sector += 1;
                targets.push(Fire49Target {
                    formation_date: date.clone(),
                    ts_code: row.symbol.clone(),
                    target_weight: 0.05,
                    available_at: row.annual_available.to_string(),
                    industry: row.industry.clone(),
                    feature: Some(features[field]),
                    beta120: Some(row.listed[2]),
                    circ_mv: Some(row.listed[0]),
                    adv20: Some(row.listed[1]),
                });
                if targets.len() == 10 {
                    break;
                }
            }
            if targets.len() != 10 {
                return Err(invalid(format!(
                    "FIRE65 industry cap cannot be filled on {day}"
                )));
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
            result.targets.entry(role).or_default().extend(targets);
            result
                .receipts
                .entry(role)
                .or_default()
                .push(Fire49Receipt {
                    formation_date: date.clone(),
                    source_ann_max: source_ann.to_string(),
                    source_qualified: qualified,
                    selected: 10,
                    residual_std: std,
                    formation_gross: 1.0,
                    economic_policy: None,
                });
        }
    }
    Ok(result)
}
