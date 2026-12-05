//! Monthly cash dispersion on the original ranked operating-cash source pool.
use super::{
    fire49::{
        annual_data, formation_days, pick, score_population, Fire49Formation, Fire49Receipt,
        Fire49Target, Listed,
    },
    fire_paid_cash::FirePaidCash,
    *,
};

pub fn form_fire54(input: Fire49Input<'_>, actions: &[u8]) -> Result<Fire49Formation> {
    if input
        .disclosure_calendar
        .windows(2)
        .any(|pair| pair[0] >= pair[1])
    {
        return Err(invalid("FIRE54 disclosure calendar is not ordered"));
    }
    let days = formation_days(input.formation_calendar)?;
    let annual = annual_data(&input)?;
    let events = FirePaidCash::from_parquet(actions)?;
    let mut groups = BTreeMap::<_, Vec<(Listed, [f64; 12], u32)>>::new();
    let mut seen = BTreeSet::new();
    read_rows(input.formation_features, |row| {
        let date = parquet_date(&row, "formation_date")?;
        if !days.contains(&date) {
            return Ok(());
        }
        let symbol = text(&row, "ts_code")?;
        if !seen.insert((date, symbol.to_owned())) {
            return Err(invalid("FIRE54 duplicate formation instrument"));
        }
        if matches!(column(&row, "industry")?, Field::Null) {
            return Ok(());
        }
        let (Some(size), Some(adv), Some(beta), Some(vol), Some(payout), Some(price)) = (
            optional_number(&row, "circ_mv")?,
            optional_number(&row, "adv20")?,
            optional_number(&row, "beta120")?,
            optional_number(&row, "vol120")?,
            optional_number(&row, "payout")?,
            optional_number(&row, "close_price")?,
        ) else {
            return Ok(());
        };
        if size <= 0.0 || adv <= 1e7 || payout <= 0.0 || !positive(price) {
            return Ok(());
        }
        let Some(reports) = annual.get(symbol) else {
            return Ok(());
        };
        let Some(report) = reports
            .partition_point(|row| row.available <= date)
            .checked_sub(1)
            .map(|i| &reports[i])
        else {
            return Ok(());
        };
        if !(0..=550).contains(&(date - report.year_end).num_days()) {
            return Ok(());
        }
        let Some((announced, value)) = report.fields.cash_gap() else {
            return Ok(());
        };
        let Some(profile) = events
            .available_profile(symbol, date, price)
            .filter(|profile| profile.recent_cash > 0.0)
        else {
            return Ok(());
        };
        let Some(month) = events.last_paid_month(symbol, date) else {
            return Ok(());
        };
        groups.entry(date).or_default().push((
            Listed {
                symbol: symbol.to_owned(),
                industry: text(&row, "industry")?.to_owned(),
                listed: [size, adv, beta, vol],
                annual_available: report.available,
                announced,
                candidate: Some(value),
                parent: value,
            },
            profile.monthly_yield,
            month,
        ));
        Ok(())
    })?;
    let mut result = Fire49Formation::default();
    for day in days {
        let mut rows = groups
            .remove(&day)
            .ok_or_else(|| invalid(format!("FIRE54 cash source empty on {day}")))?;
        rows.sort_unstable_by(|a, b| a.0.symbol.cmp(&b.0.symbol));
        let mut sectors = BTreeMap::<_, usize>::new();
        for (row, _, _) in &rows {
            *sectors.entry(row.industry.clone()).or_default() += 1;
        }
        rows.retain(|(row, _, _)| sectors[&row.industry] >= 4);
        let population: Vec<_> = rows.iter().map(|(row, _, _)| (row, row.parent)).collect();
        let (scores, _) = score_population(&population)?;
        let mut ranked: Vec<_> = (0..rows.len()).collect();
        ranked.sort_unstable_by(|&a, &b| {
            scores[b]
                .total_cmp(&scores[a])
                .then_with(|| rows[a].0.symbol.cmp(&rows[b].0.symbol))
        });
        let top = &ranked[..ranked.len().min(60)];
        let template: Vec<_> = rows
            .iter()
            .map(|(row, _, _)| Listed {
                symbol: row.symbol.clone(),
                industry: row.industry.clone(),
                listed: row.listed,
                annual_available: row.annual_available,
                announced: row.announced,
                candidate: row.candidate,
                parent: row.parent,
            })
            .collect();
        let (low, count, std, source_ann) = pick(&template, "reverse")?;
        let by_symbol: BTreeMap<_, _> = rows
            .iter()
            .enumerate()
            .map(|(i, row)| (row.0.symbol.as_str(), i))
            .collect();
        let date = day.to_string();
        for role in ["candidate", "control", "parent", "reverse"] {
            let indices = if role == "reverse" {
                low.iter()
                    .map(|(row, _)| by_symbol[row.symbol.as_str()])
                    .collect()
            } else {
                month_greedy(&rows, top, role)?
            };
            let mut targets = Vec::new();
            for index in indices {
                let row = &rows[index].0;
                targets.push(Fire49Target {
                    formation_date: date.clone(),
                    ts_code: row.symbol.clone(),
                    target_weight: if role == "reverse" {
                        0.075 * (0.5 / 0.75)
                    } else {
                        0.05
                    },
                    available_at: row.annual_available.to_string(),
                    industry: row.industry.clone(),
                    feature: row.candidate,
                    beta120: Some(row.listed[2]),
                    circ_mv: Some(row.listed[0]),
                    adv20: Some(row.listed[1]),
                });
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
                    source_qualified: count,
                    selected: 10,
                    residual_std: std,
                    formation_gross: 1.0,
                    economic_policy: Some("formation60"),
                });
        }
    }
    Ok(result)
}

fn month_greedy(
    rows: &[(Listed, [f64; 12], u32)],
    top: &[usize],
    role: &str,
) -> Result<Vec<usize>> {
    let mut selected = Vec::new();
    let mut industries = BTreeMap::<_, usize>::new();
    let mut months = BTreeSet::new();
    let mut monthly = [0.0; 12];
    for _ in 0..10 {
        let mut best: Option<(usize, f64)> = None;
        for (rank, &index) in top.iter().enumerate() {
            let (row, profile, month) = &rows[index];
            if selected.contains(&index) || industries.get(row.industry.as_str()) == Some(&2) {
                continue;
            }
            let rank_value = 1.0 - rank as f64 / top.len() as f64;
            let score = if role == "parent" {
                rank_value + 0.25 * f64::from(u8::from(!months.contains(month)))
            } else {
                let projected = monthly
                    .iter()
                    .zip(profile)
                    .map(|(held, yield_)| held + 0.05 * yield_);
                let dispersion = if role == "candidate" {
                    0.02 * projected
                        .clone()
                        .map(|value| (f64::max(value, 0.0) / 0.01).sqrt())
                        .sum::<f64>()
                } else {
                    0.0
                };
                rank_value + 10.0 * (dispersion + 0.25 * projected.sum::<f64>())
            };
            if best.is_none_or(|(other, score_old)| {
                score > score_old || score == score_old && row.symbol < rows[other].0.symbol
            }) {
                best = Some((index, score));
            }
        }
        let index = best
            .ok_or_else(|| invalid("FIRE54 monthly cash pool cannot satisfy industry cap"))?
            .0;
        selected.push(index);
        let (row, profile, month) = &rows[index];
        *industries.entry(row.industry.as_str()).or_default() += 1;
        months.insert(*month);
        for (left, right) in monthly.iter_mut().zip(profile) {
            *left += 0.05 * right;
        }
    }
    Ok(selected)
}
