//! Seasonal cash coverage and the original 25-observation risk and budget controls.
use super::{
    fire49::{pick, Fire49Formation, Fire49Receipt, Fire49Target, Listed},
    fire65::{paid_income_groups, IncomeSource},
    fire_paid_cash::FirePaidCash,
    *,
};
use chrono::{Datelike, Days};

pub fn form_fire66(
    features: &[u8],
    actions: &[u8],
    prices: &[u8],
    market_calendar: &[NaiveDate],
) -> Result<Fire49Formation> {
    if market_calendar.windows(2).any(|pair| pair[0] >= pair[1]) {
        return Err(invalid("FIRE66 market calendar is not ordered"));
    }
    let events = FirePaidCash::from_parquet(actions)?;
    let groups = paid_income_groups(features, IncomeSource::EconomicPayments(&events))?;
    let mut by_day = BTreeMap::<NaiveDate, BTreeMap<String, Option<f64>>>::new();
    read_rows(prices, |row| {
        let day = parquet_date(&row, "formation_date")?;
        let symbol = text(&row, "ts_code")?;
        if by_day
            .entry(day)
            .or_default()
            .insert(symbol.to_owned(), optional_number(&row, "close_price")?)
            .is_some()
        {
            return Err(invalid("FIRE66 duplicated raw sampled close"));
        }
        Ok(())
    })?;
    let sampled: Vec<_> = by_day.keys().copied().collect();
    let mut book = Fire49Formation::default();
    for (day, group) in groups {
        let (template, prices): (Vec<_>, Vec<_>) = group.into_iter().unzip();
        let (_, qualified, std, announced) = pick(&template, "candidate")?;
        let mut sectors = BTreeMap::<_, usize>::new();
        for row in &template {
            *sectors.entry(row.industry.as_str()).or_default() += 1;
        }
        let sample_count = sampled.partition_point(|sample| *sample <= day);
        let sequence = sample_count
            .checked_sub(25)
            .map(|start| &sampled[start..sample_count]);
        let mut choices = Vec::<(&Listed, f64, f64, f64)>::new();
        for (row, price) in template.iter().zip(prices) {
            if sectors[row.industry.as_str()] < 4
                || price * 100.0 > 39000.0
                || !events.eligible_share_units(&row.symbol, day)
            {
                continue;
            }
            let Some(annual) = events.completed_annual(&row.symbol, day, price) else {
                continue;
            };
            let drawdown = if let Some(dates) = sequence {
                let observed = dates
                    .iter()
                    .map(|date| by_day[date].get(&row.symbol).copied().flatten())
                    .collect::<Option<Vec<_>>>();
                let Some(drawdown) = observed.and_then(|values| {
                    events.split_adjusted_peak_drawdown(&row.symbol, dates, values, day)
                }) else {
                    continue;
                };
                drawdown
            } else {
                0.0
            };
            choices.push((row, annual.seasonal, annual.mean, drawdown));
        }
        if choices.len() < 40 {
            return Err(invalid(format!(
                "FIRE66 seasonal stock pool undersized on {day}"
            )));
        }
        let ranks = if sequence.is_some() {
            let cash = percentile(&choices.iter().map(|row| row.1).collect::<Vec<_>>());
            let guard = percentile(&choices.iter().map(|row| row.3).collect::<Vec<_>>());
            cash.into_iter()
                .zip(guard)
                .map(|(income, risk)| income.min(risk))
                .collect::<Vec<_>>()
        } else {
            choices.iter().map(|row| row.1).collect()
        };
        let mut ordering: Vec<_> = (0..choices.len()).collect();
        ordering.sort_unstable_by(|&a, &b| {
            ranks[b]
                .total_cmp(&ranks[a])
                .then_with(|| choices[b].2.total_cmp(&choices[a].2))
                .then_with(|| choices[a].0.symbol.cmp(&choices[b].0.symbol))
        });
        let mut industry = BTreeMap::<_, usize>::new();
        let mut selected = Vec::new();
        for index in ordering {
            let count = industry
                .entry(choices[index].0.industry.as_str())
                .or_default();
            if *count < 2 {
                *count += 1;
                selected.push(index);
            }
            if selected.len() == 10 {
                break;
            }
        }
        if selected.len() != 10 {
            return Err(invalid("FIRE66 seasonal industry cap cannot be filled"));
        }
        let due = if sequence.is_some() {
            next_due(day, market_calendar)
        } else {
            None
        };
        let projected = 1e6
            * selected
                .iter()
                .map(|&index| 0.05 * choices[index].1)
                .sum::<f64>();
        let date = day.to_string();
        for role in ["candidate", "control", "parent", "extra", "reverse"] {
            let (equity, bonds) = if let Some(due) = due {
                let short = projected < due;
                if role == "extra" {
                    (0.045, [0.385, 0.165])
                } else if role == "parent"
                    || role == "candidate" && short
                    || role == "reverse" && !short
                {
                    (0.04, [0.42, 0.18])
                } else {
                    (0.05, [0.35, 0.15])
                }
            } else {
                (0.05, [0.35, 0.15])
            };
            let mut targets = Vec::new();
            for &index in &selected {
                let row = choices[index].0;
                targets.push(Fire49Target {
                    formation_date: date.clone(),
                    ts_code: row.symbol.clone(),
                    target_weight: equity,
                    available_at: row.annual_available.to_string(),
                    industry: row.industry.clone(),
                    feature: Some(ranks[index]),
                    beta120: Some(row.listed[2]),
                    circ_mv: Some(row.listed[0]),
                    adv20: Some(row.listed[1]),
                });
            }
            for (symbol, weight) in ["511010.SH", "511260.SH"].into_iter().zip(bonds) {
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
            book.targets.entry(role).or_default().extend(targets);
            book.receipts.entry(role).or_default().push(Fire49Receipt {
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
    Ok(book)
}

fn percentile(values: &[f64]) -> Vec<f64> {
    let mut order: Vec<_> = (0..values.len()).collect();
    order.sort_unstable_by(|&a, &b| values[a].total_cmp(&values[b]));
    let mut ranked = vec![0.0; values.len()];
    let mut first = 0;
    while first < order.len() {
        let mut next = first + 1;
        while next < order.len() && values[order[first]] == values[order[next]] {
            next += 1;
        }
        let rank = (first + next + 1) as f64 / (2 * values.len()) as f64;
        for &index in &order[first..next] {
            ranked[index] = rank;
        }
        first = next;
    }
    ranked
}

fn next_due(day: NaiveDate, calendar: &[NaiveDate]) -> Option<f64> {
    let end = day.checked_add_days(Days::new(90))?;
    if end > *calendar.last()? {
        return None;
    }
    let total = calendar
        .iter()
        .enumerate()
        .filter(|(i, date)| {
            **date > day && **date <= end && (*i == 0 || calendar[*i - 1].month() != date.month())
        })
        .map(|(_, date)| 1e6 * 0.04 * 1.02_f64.powi(date.year() - 2022) / 12.0)
        .sum();
    Some(total)
}
