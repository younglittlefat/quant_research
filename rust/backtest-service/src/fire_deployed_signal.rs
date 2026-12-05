//! I9A3 deployed FIRE bank anchor, margin veto and daily carry from retained sources.
use super::*;
use crate::trend_signal_rolling::numpy_sum;
use chrono::{Datelike, Days};

const BANKS: [&str; 6] = [
    "601939.SH",
    "601288.SH",
    "601398.SH",
    "601077.SH",
    "601988.SH",
    "601229.SH",
];
const FUNDS: [&str; 4] = ["511010.SH", "511260.SH", "518880.SH", "511270.SH"];
const LEGACY: [usize; 5] = [0, 1, 2, 4, 5];
type BankValues = [f64; 6];
type PricePanel<const N: usize> = BTreeMap<NaiveDate, [Option<f64>; N]>;

#[derive(Clone, Serialize)]
pub struct FireBaseTarget {
    pub formation_date: String,
    pub ts_code: String,
    pub target_weight: f64,
}

#[derive(Serialize)]
pub struct FireBaseDay {
    pub formation_date: String,
    pub source_qualified: usize,
    pub target_gross: f64,
    pub economic_policy: &'static str,
}

#[derive(Serialize)]
pub struct FireBaseDecision {
    pub formation_date: String,
    pub margin_pressure: f64,
    pub margin_veto: bool,
    pub target_gross: f64,
}

#[derive(Serialize)]
pub struct FireBaseFormation {
    pub targets: Vec<FireBaseTarget>,
    pub receipts: Vec<FireBaseDay>,
    pub monthly: Vec<FireBaseDecision>,
}

#[derive(Clone, Copy)]
struct Dividend {
    bank: usize,
    published: Option<NaiveDate>,
    ex: Option<NaiveDate>,
    cash: f64,
}

fn source_day(row: &Row, name: &str) -> Result<Option<NaiveDate>> {
    match column(row, name)? {
        Field::Null => Ok(None),
        Field::Str(value) => Ok(NaiveDate::parse_from_str(value, "%Y%m%d").ok()),
        _ => Err(invalid(format!("I9A3 source {name} is not a date string"))),
    }
}

fn numeric(row: &Row, name: &str) -> Result<Option<f64>> {
    let value = match column(row, name)? {
        Field::Null => return Ok(None),
        Field::Double(value) => *value,
        Field::Long(value) => *value as f64,
        Field::Decimal(value) => {
            let bytes = value.data();
            if bytes.is_empty() || bytes.len() > 16 {
                return Err(invalid("I9A3 decimal exceeds supported precision"));
            }
            let mut extended = [if bytes[0] & 0x80 == 0 { 0 } else { 0xff }; 16];
            extended[16 - bytes.len()..].copy_from_slice(bytes);
            // Parsing the scaled base-ten literal rounds once, as Decimal-to-float does.
            format!("{}e{}", i128::from_be_bytes(extended), -value.scale())
                .parse()
                .map_err(|_| invalid("I9A3 decimal conversion failed"))?
        }
        _ => return Err(invalid(format!("I9A3 source {name} is not numeric"))),
    };
    Ok(value.is_finite().then_some(value))
}

fn symbol<const N: usize>(row: &Row, codes: [&str; N]) -> Result<usize> {
    let code = text(row, "ts_code")?;
    codes
        .iter()
        .position(|known| *known == code)
        .ok_or_else(|| invalid(format!("I9A3 unexpected instrument {code}")))
}

fn prices<const N: usize>(
    bytes: &[u8],
    codes: [&str; N],
    start: NaiveDate,
    end: NaiveDate,
) -> Result<PricePanel<N>> {
    let mut count = [0; N];
    let mut output = PricePanel::new();
    read_rows(bytes, |row| {
        let Some(day) = source_day(&row, "trade_date")?.filter(|date| (start..=end).contains(date))
        else {
            return Ok(());
        };
        let instrument = symbol(&row, codes)?;
        if let Some(close) = numeric(&row, "close_price")? {
            output.entry(day).or_insert([None; N])[instrument] = Some(close);
            count[instrument] += 1;
        }
        Ok(())
    })?;
    if count.contains(&0) {
        return Err(invalid("I9A3 raw closing-price universe is incomplete"));
    }
    Ok(output)
}

fn dividends(bytes: &[u8]) -> Result<Vec<Dividend>> {
    let mut output = Vec::new();
    read_rows(bytes, |row| {
        if text(&row, "div_proc")?.trim() == "实施" {
            if let Some(cash) = numeric(&row, "cash_div_tax")?.filter(|cash| positive(*cash)) {
                output.push(Dividend {
                    bank: symbol(&row, BANKS)?,
                    published: source_day(&row, "ann_date")?,
                    ex: source_day(&row, "ex_date")?,
                    cash,
                });
            }
        }
        Ok(())
    })?;
    Ok(output)
}

fn total_bank_returns(
    prices: &PricePanel<6>,
    events: &[Dividend],
) -> BTreeMap<NaiveDate, BankValues> {
    let mut prior = [None; 6];
    let mut previous_raw = [None; 6];
    let mut output = BTreeMap::new();
    let mut applied = BTreeSet::new();
    let mut events: Vec<_> = events.iter().filter(|row| row.ex.is_some()).collect();
    events.sort_by_key(|row| (row.bank, row.ex, row.published.is_none(), row.published));
    let mut by_day = BTreeMap::<_, Vec<_>>::new();
    for row in events {
        if applied.insert((row.bank, row.ex, row.cash.to_bits())) {
            by_day.entry(row.ex.unwrap()).or_default().push(row);
        }
    }
    for (&day, raw) in prices {
        let carried = std::array::from_fn(|i| raw[i].or(prior[i]));
        let mut returns = std::array::from_fn(|i| {
            carried[i]
                .zip(prior[i])
                .map_or(0.0, |(close, prior)| close / prior - 1.0)
        });
        for event in by_day.get(&day).into_iter().flatten() {
            if let Some(close) = previous_raw[event.bank].filter(|close| positive(*close)) {
                returns[event.bank] += event.cash / close;
            }
        }
        output.insert(day, returns);
        prior = carried;
        previous_raw = *raw;
    }
    output
}

fn fields_by_bank<const N: usize>(
    bytes: &[u8],
    date: &str,
    fields: [&str; N],
    selected: impl Fn(NaiveDate) -> bool,
) -> Result<[BTreeMap<NaiveDate, [Option<f64>; N]>; 6]> {
    let mut output = std::array::from_fn(|_| BTreeMap::new());
    read_rows(bytes, |row| {
        let Some(day) = source_day(&row, date)?.filter(|day| selected(*day)) else {
            return Ok(());
        };
        let mut record = [None; N];
        for (value, field) in record.iter_mut().zip(fields) {
            *value = numeric(&row, field)?;
        }
        output[symbol(&row, BANKS)?].insert(day, record);
        Ok(())
    })?;
    Ok(output)
}

fn margin_pressure(bytes: &[u8], calendar: &[NaiveDate], aggregate: bool) -> Result<Vec<f64>> {
    let mut recorded = BTreeMap::new();
    read_rows(bytes, |row| {
        let (Some(day), Some(value)) = (source_day(&row, "trade_date")?, numeric(&row, "rzrqye")?)
        else {
            return Ok(());
        };
        if aggregate {
            *recorded.entry(day).or_insert(0.0) += value;
        } else if recorded.insert(day, value).is_some() {
            return Err(invalid("duplicate I9A3 market margin observation"));
        }
        Ok(())
    })?;
    let mut last = None;
    let balances: Vec<_> = calendar
        .iter()
        .map(|day| {
            last = recorded.get(day).copied().or(last);
            last
        })
        .collect();
    let growth: Vec<_> = balances
        .iter()
        .enumerate()
        .map(|(index, margin)| {
            index
                .checked_sub(63)
                .and_then(|lag| margin.zip(balances[lag]))
                .map(|(current, previous)| current / previous - 1.0)
                .filter(|v| v.is_finite())
        })
        .collect();
    Ok(growth
        .iter()
        .enumerate()
        .map(|(index, value)| {
            let Some(value) = value else {
                return 0.0;
            };
            let history: Vec<_> = growth[index.saturating_sub(252)..index]
                .iter()
                .flatten()
                .copied()
                .collect();
            if history.len() < 60 {
                return 0.0;
            }
            let (mean, sd) = moments(&history, 0);
            if positive(sd) {
                (value - mean) / sd
            } else {
                0.0
            }
        })
        .collect())
}

fn moments(values: &[f64], dof: usize) -> (f64, f64) {
    let mean = numpy_sum(values) / values.len() as f64;
    let centered: Vec<_> = values.iter().map(|value| (value - mean).powi(2)).collect();
    (
        mean,
        (numpy_sum(&centered) / (values.len() - dof) as f64).sqrt(),
    )
}

fn z(values: BankValues) -> BankValues {
    let finite: Vec<_> = values.into_iter().filter(|v| v.is_finite()).collect();
    let (mean, sd) = moments(&finite, 0);
    if !sd.is_finite() || sd <= 1e-12 {
        return [0.0; 6];
    }
    values.map(|v| if v.is_finite() { (v - mean) / sd } else { 0.0 })
}

fn risk(history: &[BankValues], index: usize) -> [BankValues; 3] {
    fn drawdown(history: &[BankValues], bank: usize) -> f64 {
        let (mut nav, mut peak, mut trough) = (1.0, 0.0_f64, 0.0_f64);
        for row in history {
            nav *= 1.0 + row[bank];
            peak = peak.max(nav);
            trough = trough.min(nav / peak - 1.0);
        }
        trough.abs()
    }
    let short = &history[(index + 1).saturating_sub(126)..=index];
    let long = &history[(index + 1).saturating_sub(252)..=index];
    let vol: BankValues = std::array::from_fn(|bank| {
        if short.len() < 40 {
            f64::NAN
        } else {
            let values: Vec<_> = short.iter().map(|row| row[bank]).collect();
            moments(&values, 1).1 * 252.0_f64.sqrt()
        }
    });
    let average = numpy_sum(&vol) / 6.0;
    [
        std::array::from_fn(|bank| {
            if short.len() >= 40 {
                drawdown(short, bank)
            } else {
                f64::NAN
            }
        }),
        std::array::from_fn(|bank| {
            if long.len() >= 80 {
                drawdown(long, bank)
            } else {
                f64::NAN
            }
        }),
        vol.map(|value| value / average),
    ]
}

fn anchor(score: BankValues, previous: BankValues) -> BankValues {
    let maximum = LEGACY
        .iter()
        .map(|&i| score[i])
        .fold(f64::NEG_INFINITY, f64::max);
    let mut raw = LEGACY.map(|i| (score[i].clamp(-3.0, 3.0) - maximum).exp());
    if numpy_sum(&raw) <= 0.0 {
        raw = [1.0; 5];
    }
    let total = numpy_sum(&raw);
    for value in &mut raw {
        *value /= total;
    }
    let mut weights = [0.0; 6];
    let mut original = [true; 5];
    let mut left = 1.0;
    while original.iter().any(|remaining| *remaining) {
        let value: Vec<_> = raw
            .iter()
            .zip(original)
            .filter_map(|(&value, remaining)| remaining.then_some(value))
            .collect();
        let total = numpy_sum(&value);
        let mut clipped = false;
        for (i, &bank) in LEGACY.iter().enumerate() {
            if !original[i] {
                continue;
            }
            let share = if total <= 0.0 {
                left / value.len() as f64
            } else {
                raw[i] / total * left
            };
            if share > 0.35 {
                weights[bank] = 0.35;
                original[i] = false;
                clipped = true;
            } else {
                weights[bank] = share;
            }
        }
        if !clipped {
            break;
        }
        left = 1.0 - 0.35 * original.iter().filter(|value| !**value).count() as f64;
    }
    normalize(&mut weights);
    let delta = std::array::from_fn::<_, 6, _>(|i| weights[i] - previous[i]);
    let gain = numpy_sum(&std::array::from_fn::<_, 6, _>(|i| {
        delta[i].max(0.0) * score[i]
    }));
    let turn = numpy_sum(&delta.map(f64::abs));
    if gain > 0.12 && turn > 0.08 {
        weights
    } else {
        previous
    }
}

fn normalize(weights: &mut BankValues) {
    let total = numpy_sum(weights);
    if total <= 0.0 {
        *weights = [1.0 / 6.0; 6];
    } else {
        for value in weights {
            *value /= total;
        }
    }
}

fn allocations(veto: bool) -> [f64; 7] {
    let mut weights = [0.15, 0.175, 0.075, 0.20, 0.40, 0.0, 0.0];
    if veto {
        weights[4] = (weights[4] - 0.03_f64).max(0.35);
        weights[0] = weights[0].max(0.12);
        weights[1] += 0.02;
        weights[3] += 0.01;
    }
    for _ in 0..if veto { 3 } else { 2 } {
        let total: f64 = weights.iter().sum();
        for value in &mut weights {
            *value /= total;
        }
    }
    weights
}

fn kahan(values: impl Iterator<Item = f64>) -> f64 {
    let (mut sum, mut correction) = (0.0, 0.0);
    for value in values {
        let value = value - correction;
        let next = sum + value;
        correction = (next - sum) - value;
        sum = next;
    }
    sum
}

pub fn form_deployed_fire(
    manifest: &[u8],
    end: NaiveDate,
    mut load: impl FnMut(&Value) -> Result<Vec<u8>>,
) -> Result<FireBaseFormation> {
    let manifest = json(manifest)?;
    let start = parse_date("2015-01-01")?;
    if manifest["schema"] != "fire_i9a3_sources_v1"
        || manifest["source_start"] != "20150101"
        || manifest["source_end"]
            .as_str()
            .and_then(|value| NaiveDate::parse_from_str(value, "%Y%m%d").ok())
            .is_none_or(|day| end > day)
    {
        return Err(invalid("I9A3 source manifest or available cutoff differs"));
    }
    let entries = &manifest["tables"];
    fields(
        entries,
        &[
            "bank_margin",
            "bank_prices",
            "basics",
            "dividends",
            "etf_prices",
            "finance",
            "listed",
            "market_margin",
        ],
    )?;
    let mut read = |name: &str| {
        let reference = &entries[name]["ref"];
        let raw = load(reference)?;
        hash_ref(reference, &raw, name)?;
        Ok::<_, MarketError>(raw)
    };
    let events = dividends(&read("dividends")?)?;
    let bank_prices = prices(&read("bank_prices")?, BANKS, start, end)?;
    let fund_prices = prices(&read("etf_prices")?, FUNDS, start, end)?;
    let returns = total_bank_returns(&bank_prices, &events);
    let calendar: Vec<_> = fund_prices
        .iter()
        .filter(|(day, prices)| returns.contains_key(day) && prices.iter().all(Option::is_some))
        .map(|(&day, _)| day)
        .collect();
    if calendar.last() != Some(&end) {
        return Err(invalid(
            "I9A3 completed price intersection does not reach its admitted endpoint",
        ));
    }
    let history: Vec<_> = calendar.iter().map(|day| returns[day]).collect();
    let form_days: BTreeSet<_> = calendar
        .iter()
        .enumerate()
        .filter(|(i, day)| *i == 0 || calendar[*i - 1].month() != day.month())
        .map(|(_, day)| *day)
        .collect();
    let basics = fields_by_bank(
        &read("basics")?,
        "trade_date",
        ["total_mv", "pb", "dv_ttm"],
        |day| form_days.contains(&day),
    )?;
    let finance = fields_by_bank(
        &read("finance")?,
        "ann_date",
        ["roe_yearly", "roa", "netprofit_yoy", "debt_to_assets"],
        |day| day <= end,
    )?;
    let mut listings = [None; 6];
    let mut listed = BTreeSet::new();
    read_rows(&read("listed")?, |row| {
        let i = symbol(&row, BANKS)?;
        if !listed.insert(i) {
            return Err(invalid("duplicate I9A3 listing history"));
        }
        listings[i] = source_day(&row, "list_date")?;
        Ok(())
    })?;
    let market = margin_pressure(&read("market_margin")?, &calendar, false)?;
    let banks = margin_pressure(&read("bank_margin")?, &calendar, true)?;
    let mut previous = [1.0 / 6.0; 6];
    let mut output = FireBaseFormation {
        targets: Vec::new(),
        receipts: Vec::new(),
        monthly: Vec::new(),
    };
    let mut book = BTreeMap::new();
    for (index, &day) in calendar.iter().enumerate() {
        if form_days.contains(&day) {
            let snapshots = |j| {
                std::array::from_fn(|bank| {
                    basics[bank]
                        .range(..=day)
                        .next_back()
                        .and_then(|(_, row)| row[j])
                        .unwrap_or(f64::NAN)
                })
            };
            let reports = |j| {
                std::array::from_fn(|bank| {
                    finance[bank]
                        .range(..=day)
                        .next_back()
                        .and_then(|(_, row)| row[j])
                        .unwrap_or(f64::NAN)
                })
            };
            let [size, pb, dv] = [
                z(snapshots(0).map(f64::ln)),
                z(snapshots(1)),
                z(snapshots(2)),
            ];
            let [roe, cash, profit, debt] =
                [z(reports(0)), z(reports(1)), z(reports(2)), z(reports(3))];
            let capital = z(reports(3).map(|debt| -debt));
            let [dd126, dd252, capture] = risk(&history, index).map(z);
            let score = std::array::from_fn(|i| {
                if listings[i].is_some_and(|listed| (day - listed).num_days() < 1260) {
                    return -999.0;
                }
                let quality = 0.35 * roe[i] + 0.20 * cash[i] + 0.15 * profit[i] + 0.10 * capital[i]
                    - 0.20 * debt[i];
                let downside = -0.35 * dd126[i] - 0.25 * dd252[i] - 0.40 * capture[i];
                0.20 * size[i] + 0.25 * -pb[i] + 0.25 * dv[i] + 0.20 * quality + 0.10 * downside
            });
            previous = anchor(score, previous);
            let pressure = market[index] + banks[index];
            let veto = pressure < -1.0;
            let mut weights = previous;
            if !veto {
                let recent = day.checked_sub_days(Days::new(5)).unwrap();
                for event in &events {
                    if event.published.is_some_and(|published| published <= day)
                        && event.ex.is_some_and(|ex| ex >= recent && ex < day)
                    {
                        weights[event.bank] = 0.0;
                    }
                }
                normalize(&mut weights);
                normalize(&mut weights);
            }
            normalize(&mut weights);
            let allocation = allocations(veto);
            let expanded: Vec<_> = BANKS
                .into_iter()
                .zip(weights.map(|weight| allocation[4] * weight))
                .chain(FUNDS.into_iter().zip([
                    allocation[1],
                    allocation[2],
                    allocation[3],
                    allocation[5],
                ]))
                .filter(|(_, weight)| *weight > 1e-10)
                .collect();
            let gross = expanded.iter().map(|(_, weight)| weight).sum::<f64>();
            book = expanded
                .into_iter()
                .map(|(code, weight)| (code, format!("{weight:.10}").parse::<f64>().unwrap()))
                .collect();
            output.monthly.push(FireBaseDecision {
                formation_date: day.to_string(),
                margin_pressure: pressure,
                margin_veto: veto,
                target_gross: gross,
            });
        }
        let date = day.to_string();
        let before = output.targets.len();
        for (&code, &weight) in &book {
            if weight > 1e-10 {
                output.targets.push(FireBaseTarget {
                    formation_date: date.clone(),
                    ts_code: code.to_owned(),
                    target_weight: weight,
                });
            }
        }
        let rows = &output.targets[before..];
        output.receipts.push(FireBaseDay {
            formation_date: date,
            source_qualified: rows.len(),
            target_gross: kahan(rows.iter().map(|row| row.target_weight)),
            economic_policy: "deployed_daily_carry",
        });
    }
    Ok(output)
}
