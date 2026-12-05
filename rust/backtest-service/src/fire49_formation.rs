//! FIRE49-02 point-in-time annual margin and original industry matched controls.
use super::*;
use chrono::Datelike;

pub struct Fire49Input<'a> {
    pub formation_calendar: &'a [NaiveDate],
    pub disclosure_calendar: &'a [NaiveDate],
    pub financial: [&'a [u8]; 6],
    pub formation_features: &'a [u8],
}

#[derive(Serialize)]
pub struct Fire49Target {
    pub formation_date: String,
    pub ts_code: String,
    pub target_weight: f64,
    pub available_at: String,
    pub industry: String,
    pub feature: Option<f64>,
    pub beta120: Option<f64>,
    pub circ_mv: Option<f64>,
    pub adv20: Option<f64>,
}

#[derive(Serialize)]
pub struct Fire49Receipt {
    pub formation_date: String,
    pub source_ann_max: String,
    pub source_qualified: usize,
    pub selected: usize,
    pub residual_std: f64,
    pub formation_gross: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub economic_policy: Option<&'static str>,
}

#[derive(Default, Serialize)]
pub struct Fire49Formation {
    pub targets: BTreeMap<&'static str, Vec<Fire49Target>>,
    pub receipts: BTreeMap<&'static str, Vec<Fire49Receipt>>,
}

#[derive(Default)]
pub(super) struct Annual {
    visible: Option<NaiveDate>,
    operating: Option<f64>,
    revenue: Option<f64>,
    recurring: Option<f64>,
    assets: Option<f64>,
    operating_cash: Option<f64>,
}

pub(super) struct DatedAnnual {
    pub available: NaiveDate,
    pub year_end: NaiveDate,
    pub fields: Annual,
}

impl Annual {
    pub(super) fn cash_gap(&self) -> Option<(NaiveDate, f64)> {
        let assets = self.assets.filter(|value| positive(*value))?;
        let earnings = self.recurring.filter(|value| *value > 1e6)?;
        let value = (self.operating_cash? - earnings) / assets;
        value.is_finite().then_some((self.visible?, value))
    }
}

fn compact_date(value: &str) -> Option<NaiveDate> {
    NaiveDate::parse_from_str(value, "%Y%m%d")
        .or_else(|_| NaiveDate::parse_from_str(value, "%Y-%m-%d"))
        .ok()
}

fn source_text<'a>(row: &'a Row, field: &str) -> Result<Option<&'a str>> {
    match row
        .get_column_iter()
        .find(|(name, _)| name.as_str() == field)
        .map(|(_, value)| value)
    {
        Some(Field::Str(value)) => Ok(Some(value)),
        Some(Field::Null) | None => Ok(None),
        _ => Err(invalid(format!(
            "FIRE49 non-text annual source field {field}"
        ))),
    }
}

fn optional_source_number(row: &Row, name: &str) -> Result<Option<f64>> {
    if row.get_column_iter().any(|(key, _)| key == name) {
        optional_number(row, name)
    } else {
        Ok(None)
    }
}

pub(super) fn annual_data(input: &Fire49Input) -> Result<BTreeMap<String, Vec<DatedAnnual>>> {
    let mut periods = BTreeMap::<(String, NaiveDate), Annual>::new();
    for (table, bytes) in input.financial.iter().enumerate() {
        let mut latest = BTreeMap::new();
        read_rows(bytes, |row| {
            let Some(year_end) = source_text(&row, "end_date")?.and_then(compact_date) else {
                return Ok(());
            };
            if year_end.month() != 12
                || year_end.day() != 31
                || table < 4 && source_text(&row, "report_type")? != Some("1")
            {
                return Ok(());
            }
            let announced = source_text(&row, "ann_date")?
                .and_then(compact_date)
                .max(source_text(&row, "f_ann_date")?.and_then(compact_date));
            let Some(visible) = announced else {
                return Ok(());
            };
            let flag = source_text(&row, "update_flag")?.map(str::to_owned);
            let key = (text(&row, "ts_code")?.to_owned(), year_end);
            let prefer = latest.get(&key).is_none_or(|(prior, rank, _)| {
                visible > *prior
                    || visible == *prior
                        && (flag.is_none(), &flag) >= (Option::<String>::is_none(rank), rank)
            });
            if prefer {
                let mut fields = Annual {
                    visible: Some(visible),
                    ..Annual::default()
                };
                if table == 0 {
                    fields.assets = optional_source_number(&row, "total_assets")?;
                } else if table == 1 {
                    fields.operating = optional_number(&row, "operate_profit")?;
                    fields.revenue = optional_number(&row, "revenue")?
                        .or(optional_number(&row, "total_revenue")?);
                } else if table == 3 {
                    fields.operating_cash = optional_source_number(&row, "n_cashflow_act")?;
                } else if table == 5 {
                    fields.recurring = optional_number(&row, "profit_dedt")?;
                }
                latest.insert(key, (visible, flag, fields));
            }
            Ok(())
        })?;
        for (key, (visible, _, fields)) in latest {
            let period = periods.entry(key).or_default();
            period.visible = period.visible.max(Some(visible));
            period.assets = period.assets.or(fields.assets);
            period.operating_cash = period.operating_cash.or(fields.operating_cash);
            if table == 1 {
                period.operating = fields.operating;
                period.revenue = fields.revenue;
            }
            if table == 5 {
                period.recurring = fields.recurring;
            }
        }
    }
    let mut by_code = BTreeMap::<_, Vec<_>>::new();
    for ((code, year_end), fields) in periods {
        let next = input
            .disclosure_calendar
            .partition_point(|day| *day <= fields.visible.unwrap());
        if let Some(&available) = input.disclosure_calendar.get(next) {
            by_code.entry(code).or_default().push(DatedAnnual {
                available,
                year_end,
                fields,
            });
        }
    }
    for values in by_code.values_mut() {
        values.sort_by_key(|row| (row.available, row.year_end));
        let mut latest = None;
        values.retain(|row| {
            latest = latest.max(Some(row.year_end));
            latest == Some(row.year_end)
        });
    }
    Ok(by_code)
}

#[derive(Clone)]
pub(super) struct Listed {
    pub symbol: String,
    pub industry: String,
    pub listed: [f64; 4],
    pub annual_available: NaiveDate,
    pub announced: NaiveDate,
    pub candidate: Option<f64>,
    pub parent: f64,
}

fn center(values: &mut [f64], groups: &BTreeMap<&str, Vec<usize>>) {
    for ids in groups.values() {
        let mean = ids.iter().map(|&i| values[i]).sum::<f64>() / ids.len() as f64;
        for &i in ids {
            values[i] -= mean;
        }
    }
}

fn standardize(values: &mut [f64]) {
    let average = values.iter().sum::<f64>() / values.len() as f64;
    let deviation = values
        .iter()
        .map(|value| (value - average).powi(2))
        .sum::<f64>()
        / (values.len() - 1) as f64;
    let scale = deviation.sqrt().max(1e-9);
    for value in values {
        *value = (*value - average) / scale;
    }
}

fn residual(controls: &[Vec<f64>; 4], scores: &[f64]) -> Result<Vec<f64>> {
    let dot = |a: &[f64], b: &[f64]| a.iter().zip(b).map(|(a, b)| a * b).sum::<f64>();
    let mut matrix = [[0.0; 5]; 4];
    for (i, control) in controls.iter().enumerate() {
        for (j, other) in controls.iter().enumerate() {
            matrix[i][j] = dot(control, other);
        }
        matrix[i][4] = dot(control, scores);
    }
    for col in 0..4 {
        let pivot = (col..4)
            .max_by(|&i, &j| matrix[i][col].abs().total_cmp(&matrix[j][col].abs()))
            .unwrap();
        matrix.swap(col, pivot);
        if matrix[col][col].abs() < 1e-8 {
            return Err(invalid("FIRE49 frozen risk matrix is rank deficient"));
        }
        let base = matrix[col][col];
        for value in &mut matrix[col][col..] {
            *value /= base;
        }
        let pivot = matrix[col];
        for (row, values) in matrix.iter_mut().enumerate().filter(|(row, _)| *row != col) {
            let scale = values[col];
            for j in col..5 {
                values[j] -= scale * pivot[j];
            }
        }
    }
    Ok(scores
        .iter()
        .enumerate()
        .map(|(i, &score)| {
            score
                - controls
                    .iter()
                    .zip(&matrix)
                    .map(|(column, row)| column[i] * row[4])
                    .sum::<f64>()
        })
        .collect())
}

pub(super) fn score_population(eligible: &[(&Listed, f64)]) -> Result<(Vec<f64>, [Vec<f64>; 4])> {
    let count = eligible.len();
    if count < 40 {
        return Err(invalid("FIRE49 insufficient financial source cohort"));
    }
    let mut industry = BTreeMap::<_, Vec<_>>::new();
    for (index, (row, _)) in eligible.iter().enumerate() {
        industry
            .entry(row.industry.as_str())
            .or_default()
            .push(index);
    }
    let mut ascending: Vec<_> = (0..count).collect();
    ascending.sort_by(|&a, &b| eligible[a].1.total_cmp(&eligible[b].1));
    let mut ranks = vec![0.0; count];
    let mut first = 0;
    while first < count {
        let mut end = first + 1;
        while end < count && eligible[ascending[first]].1 == eligible[ascending[end]].1 {
            end += 1;
        }
        let rank = (first + 1 + end) as f64 / (2.0 * count as f64) - 0.5;
        for &index in &ascending[first..end] {
            ranks[index] = rank;
        }
        first = end;
    }
    center(&mut ranks, &industry);
    let mut controls: [Vec<_>; 4] = std::array::from_fn(|i| {
        eligible
            .iter()
            .map(|(row, _)| {
                if i < 2 {
                    row.listed[i].ln()
                } else {
                    row.listed[i]
                }
            })
            .collect()
    });
    for values in &mut controls {
        standardize(values);
    }
    let matched = controls.clone();
    for values in &mut controls {
        center(values, &industry);
    }
    let scores = residual(&controls, &ranks)?;
    Ok((scores, matched))
}

pub(super) fn pick<'a>(
    rows: &'a [Listed],
    role: &str,
) -> Result<(Vec<(&'a Listed, f64)>, usize, f64, NaiveDate)> {
    let mut eligible: Vec<_> = rows
        .iter()
        .filter_map(|row| {
            (if role == "parent" {
                Some(row.parent)
            } else {
                row.candidate
            })
            .map(|value| (row, value))
        })
        .collect();
    let mut sizes = BTreeMap::<_, usize>::new();
    for (row, _) in &eligible {
        *sizes.entry(row.industry.as_str()).or_default() += 1;
    }
    eligible.retain(|(row, _)| sizes[row.industry.as_str()] >= 4);
    let count = eligible.len();
    let (scores, matched) = score_population(&eligible)?;
    let sign = if role == "reverse" { -1.0 } else { 1.0 };
    let mut ordered: Vec<_> = (0..count).collect();
    ordered.sort_unstable_by(|&a, &b| {
        (sign * scores[b])
            .total_cmp(&(sign * scores[a]))
            .then_with(|| eligible[a].0.symbol.cmp(&eligible[b].0.symbol))
    });
    let mut sizes = BTreeMap::<_, usize>::new();
    let mut chosen = Vec::new();
    for &index in &ordered {
        let sector = sizes
            .entry(eligible[index].0.industry.as_str())
            .or_default();
        if *sector < 2 {
            *sector += 1;
            chosen.push(index);
        }
        if chosen.len() == 10 {
            break;
        }
    }
    if chosen.len() != 10 {
        return Err(invalid("FIRE49 cannot satisfy the original industry cap"));
    }
    if role == "control" {
        let mut used: BTreeSet<_> = chosen.iter().copied().collect();
        for index in &mut chosen {
            let distance = |other: usize| {
                (0..3)
                    .map(|field| (matched[field][other] - matched[field][*index]).powi(2))
                    .sum::<f64>()
            };
            let mut closest: Option<(usize, f64)> = None;
            for &other in &ordered {
                if !used.contains(&other)
                    && eligible[other].0.industry == eligible[*index].0.industry
                {
                    let difference = distance(other);
                    if closest.is_none_or(|(_, best)| difference < best) {
                        closest = Some((other, difference));
                    }
                }
            }
            *index = closest
                .ok_or_else(|| invalid("FIRE49 independent matched control unavailable"))?
                .0;
            used.insert(*index);
        }
    }
    let avg = scores.iter().sum::<f64>() / count as f64;
    let deviation = (scores
        .iter()
        .map(|value| (value - avg).powi(2))
        .sum::<f64>()
        / (count - 1) as f64)
        .sqrt();
    let announced = eligible.iter().map(|(row, _)| row.announced).max().unwrap();
    Ok((
        chosen.into_iter().map(|index| eligible[index]).collect(),
        count,
        deviation,
        announced,
    ))
}

pub(super) fn formation_days(calendar: &[NaiveDate]) -> Result<BTreeSet<NaiveDate>> {
    if calendar.windows(2).any(|pair| pair[0] >= pair[1]) {
        return Err(invalid("FIRE formation calendar is not ordered"));
    }
    let anchor = calendar
        .binary_search(&parse_date("2022-01-04")?)
        .map_err(|_| invalid("FIRE49 cadence anchor missing"))?;
    let first = parse_date("2020-01-01")?;
    let last = parse_date("2026-09-30")?;
    let dates: BTreeSet<_> = calendar
        .iter()
        .enumerate()
        .filter(|(i, day)| i.abs_diff(anchor) % 60 == 0 && **day >= first && **day < last)
        .map(|(_, day)| *day)
        .collect();
    if dates.len() != 28 {
        return Err(invalid(
            "FIRE49 calendar must cover all 28 original formations",
        ));
    }
    Ok(dates)
}

pub fn form_fire49(input: Fire49Input<'_>) -> Result<Fire49Formation> {
    if input
        .disclosure_calendar
        .windows(2)
        .any(|pair| pair[0] >= pair[1])
    {
        return Err(invalid("FIRE financial disclosure calendar is not ordered"));
    }
    let dates = formation_days(input.formation_calendar)?;
    let annual = annual_data(&input)?;
    let mut groups = BTreeMap::<_, Vec<_>>::new();
    let mut seen = BTreeSet::new();
    read_rows(input.formation_features, |row| {
        let date = parquet_date(&row, "formation_date")?;
        if !dates.contains(&date) {
            return Ok(());
        }
        let symbol = text(&row, "ts_code")?;
        if !seen.insert((date, symbol.to_owned())) {
            return Err(invalid("FIRE49 duplicate symbol formation"));
        }
        let Some(industry) = source_text(&row, "industry")? else {
            return Ok(());
        };
        let (Some(size), Some(adv), Some(beta), Some(vol), Some(payout)) = (
            optional_number(&row, "circ_mv")?,
            optional_number(&row, "adv20")?,
            optional_number(&row, "beta120")?,
            optional_number(&row, "vol120")?,
            optional_number(&row, "payout")?,
        ) else {
            return Ok(());
        };
        if size <= 0.0 || adv <= 1e7 || payout <= 0.0 {
            return Ok(());
        }
        let Some(rows) = annual.get(symbol) else {
            return Ok(());
        };
        let Some(report) = rows
            .partition_point(|row| row.available <= date)
            .checked_sub(1)
            .map(|i| &rows[i])
        else {
            return Ok(());
        };
        if !(0..=550).contains(&(date - report.year_end).num_days()) {
            return Ok(());
        }
        let (Some(operating), Some(revenue)) = (
            report.fields.operating,
            report.fields.revenue.filter(|revenue| *revenue > 0.0),
        ) else {
            return Ok(());
        };
        let (parent, candidate) = (
            operating / revenue,
            report
                .fields
                .recurring
                .map(|recurring| operating.min(recurring) / revenue)
                .filter(|value| value.is_finite()),
        );
        if parent.is_finite() {
            groups.entry(date).or_default().push(Listed {
                symbol: symbol.to_owned(),
                industry: industry.to_owned(),
                listed: [size, adv, beta, vol],
                annual_available: report.available,
                announced: report.fields.visible.unwrap(),
                candidate,
                parent,
            });
        }
        Ok(())
    })?;
    let mut result = Fire49Formation::default();
    for date in dates {
        let rows = groups
            .get_mut(&date)
            .ok_or_else(|| invalid(format!("FIRE49 formation inputs missing on {date}")))?;
        rows.sort_unstable_by(|a, b| a.symbol.cmp(&b.symbol));
        for role in ["candidate", "control", "reverse", "parent"] {
            let (selected, qualified, residual_std, announced) = pick(rows, role)?;
            let mut targets = Vec::new();
            for (row, value) in selected {
                targets.push(Fire49Target {
                    formation_date: date.to_string(),
                    ts_code: row.symbol.clone(),
                    target_weight: 0.075,
                    available_at: row.annual_available.to_string(),
                    industry: row.industry.clone(),
                    feature: Some(value),
                    beta120: Some(row.listed[2]),
                    circ_mv: Some(row.listed[0]),
                    adv20: Some(row.listed[1]),
                });
            }
            for (symbol, weight) in [("511010.SH", 0.175), ("511260.SH", 0.075)] {
                targets.push(Fire49Target {
                    formation_date: date.to_string(),
                    ts_code: symbol.to_owned(),
                    target_weight: weight,
                    available_at: date.to_string(),
                    industry: "government_fund".to_owned(),
                    feature: None,
                    beta120: None,
                    circ_mv: None,
                    adv20: None,
                });
            }
            targets.sort_unstable_by(|left, right| left.ts_code.cmp(&right.ts_code));
            result.targets.entry(role).or_default().extend(targets);
            result
                .receipts
                .entry(role)
                .or_default()
                .push(Fire49Receipt {
                    formation_date: date.to_string(),
                    source_ann_max: announced.to_string(),
                    source_qualified: qualified,
                    selected: 10,
                    residual_std,
                    formation_gross: 1.0,
                    economic_policy: Some("formation60"),
                });
        }
    }
    Ok(result)
}
