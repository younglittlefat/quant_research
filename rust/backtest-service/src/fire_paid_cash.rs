//! FIRE cash history uses separate payment, economic ex-date, and share-listing clocks.
use super::*;
use chrono::{Datelike, Days, Months};

struct CashEvent {
    record: Option<NaiveDate>,
    ex: Option<NaiveDate>,
    paid: Option<NaiveDate>,
    listed: Option<NaiveDate>,
    cash: Option<f64>,
    shares: Option<f64>,
}

pub(super) struct FirePaidCash {
    events: BTreeMap<String, Vec<CashEvent>>,
}

pub(super) struct AnnualCash {
    pub min: f64,
    pub mean: f64,
    pub min_unpriced: f64,
    pub seasonal: f64,
}

pub(super) struct PaymentProfile {
    pub three_year_cash: f64,
    pub recent_cash: f64,
    pub preceding_cash: f64,
    pub monthly_yield: [f64; 12],
}

fn optional_date(row: &Row, name: &str) -> Result<Option<NaiveDate>> {
    if matches!(column(row, name)?, Field::Null) {
        Ok(None)
    } else {
        parquet_date(row, name).map(Some)
    }
}

fn divisor(shares: impl Iterator<Item = Option<f64>>) -> Option<f64> {
    let factor = shares.into_iter().try_fold(1.0, |value, shares| {
        let shares = shares.filter(|amount| *amount > -1.0)?;
        Some(value * (1.0 + shares))
    })?;
    positive(factor).then_some(factor)
}

impl FirePaidCash {
    pub(super) fn excludes_daily_return(&self, symbol: &str, day: NaiveDate) -> bool {
        self.events.get(symbol).is_some_and(|events| {
            events.iter().any(|event| {
                event.ex == Some(day)
                    && (event.cash.is_some_and(positive) || event.shares != Some(0.0))
            })
        })
    }
    pub(super) fn split_adjusted_peak_drawdown(
        &self,
        symbol: &str,
        dates: &[NaiveDate],
        mut prices: Vec<f64>,
        day: NaiveDate,
    ) -> Option<f64> {
        let first = *dates.first()?;
        if let Some(events) = self.events.get(symbol) {
            for action in events.iter().filter(|action| {
                action.shares != Some(0.0) && action.ex.is_some_and(|ex| ex > first && ex <= day)
            }) {
                let split = action.shares.filter(|split| *split > -1.0)?;
                action.listed.filter(|listed| *listed <= day)?;
                let ex = action.ex?;
                for price in prices
                    .iter_mut()
                    .take(dates.partition_point(|date| *date < ex))
                {
                    *price /= 1.0 + split;
                }
            }
        }
        if !prices.iter().all(|value| positive(*value)) {
            return None;
        }
        let mut peak = 0.0_f64;
        let mut drawdown = 0.0_f64;
        for price in prices {
            peak = peak.max(price);
            drawdown = drawdown.min(price / peak - 1.0);
        }
        Some(drawdown)
    }
    pub(super) fn last_paid_month(&self, symbol: &str, day: NaiveDate) -> Option<u32> {
        let recent = day.checked_sub_days(Days::new(365))?;
        self.events
            .get(symbol)?
            .iter()
            .filter_map(|event| {
                event.cash.filter(|cash| positive(*cash))?;
                event.paid.filter(|paid| *paid >= recent && *paid < day)
            })
            .max()
            .map(|paid| paid.month())
    }
    pub(super) fn from_parquet(raw: &[u8]) -> Result<Self> {
        let mut events = BTreeMap::<_, Vec<_>>::new();
        let mut ids = BTreeSet::new();
        read_rows(raw, |row| {
            let id = text(&row, "event_id")?.to_owned();
            if !ids.insert(id) {
                return Err(invalid("duplicate FIRE paid-cash source action"));
            }
            events
                .entry(text(&row, "ts_code")?.to_owned())
                .or_default()
                .push(CashEvent {
                    record: optional_date(&row, "record_date")?,
                    ex: optional_date(&row, "ex_date")?,
                    paid: optional_date(&row, "pay_date")?,
                    listed: optional_date(&row, "share_available_date")?,
                    cash: optional_number(&row, "cash_per_share")?,
                    shares: optional_number(&row, "share_ratio")?,
                });
            Ok(())
        })?;
        Ok(Self { events })
    }

    pub(super) fn eligible_share_units(&self, symbol: &str, day: NaiveDate) -> bool {
        self.events.get(symbol).is_none_or(|events| {
            events.iter().all(|event| {
                event.shares == Some(0.0)
                    || (event.ex != Some(day)
                        && !(event.ex.is_none()
                            && (event.record.is_some_and(|record| record < day)
                                || event.paid.is_some_and(|paid| paid < day)
                                || event.listed.is_some_and(|listed| listed <= day))))
            })
        })
    }

    /// Settled cash paid in the last 365 days, restated on the economic ex-date share clock.
    pub(super) fn economic_cash(&self, symbol: &str, day: NaiveDate) -> Option<f64> {
        let events = self.events.get(symbol)?;
        let recent = day.checked_sub_days(Days::new(365))?;
        let issued: Vec<_> = events
            .iter()
            .filter(|event| event.shares != Some(0.0) && event.ex.is_some_and(|ex| ex < day))
            .collect();
        if issued
            .iter()
            .any(|event| event.shares.is_some_and(|ratio| ratio <= -1.0))
        {
            return None;
        }
        let mut total = None;
        for event in events.iter().filter(|event| {
            event.paid.is_some_and(|paid| paid >= recent && paid < day)
                && event.cash.is_some_and(positive)
        }) {
            let record = event.record?;
            event.ex?;
            let units = divisor(
                issued
                    .iter()
                    .filter(|event| event.ex.unwrap() > record)
                    .filter_map(|event| event.shares.map(Some)),
            )?;
            total = Some(total.unwrap_or(0.0) + event.cash? / units);
        }
        total
    }

    pub(super) fn available_profile(
        &self,
        symbol: &str,
        day: NaiveDate,
        price: f64,
    ) -> Option<PaymentProfile> {
        let events = self.events.get(symbol)?;
        let start = day.checked_sub_months(Months::new(36))?;
        let recent = day.checked_sub_days(Days::new(365))?;
        let preceding = day.checked_sub_days(Days::new(730))?;
        let issued: Vec<_> = events
            .iter()
            .filter(|event| {
                event.shares != Some(0.0) && event.listed.is_some_and(|listed| listed < day)
            })
            .collect();
        if issued
            .iter()
            .any(|event| event.shares.is_none_or(|ratio| ratio <= -1.0))
        {
            return None;
        }
        let mut output = None;
        for event in events.iter().filter(|event| {
            event.paid.is_some_and(|paid| paid >= start && paid < day)
                && event.cash.is_some_and(positive)
        }) {
            let record = event.record?;
            let paid = event.paid?;
            let factor = divisor(
                issued
                    .iter()
                    .filter(|event| event.listed.unwrap() > record)
                    .map(|event| event.shares),
            )?;
            let cash = event.cash? / factor;
            let totals = output.get_or_insert(PaymentProfile {
                three_year_cash: 0.0,
                recent_cash: 0.0,
                preceding_cash: 0.0,
                monthly_yield: [0.0; 12],
            });
            totals.three_year_cash += cash;
            if paid >= recent {
                totals.recent_cash += cash;
                if positive(price) {
                    totals.monthly_yield[paid.month0() as usize] += cash / price;
                }
            } else if paid >= preceding {
                totals.preceding_cash += cash;
            }
        }
        output
    }

    pub(super) fn completed_annual(
        &self,
        symbol: &str,
        day: NaiveDate,
        price: f64,
    ) -> Option<AnnualCash> {
        let events = self.events.get(symbol)?;
        let first_year = day.year() - 3;
        let mut totals = [0.0; 3];
        let mut season = 0.0;
        for event in events {
            let (Some(record), Some(ex), Some(paid), Some(cash)) =
                (event.record, event.ex, event.paid, event.cash)
            else {
                continue;
            };
            if !positive(cash)
                || record > ex
                || ex > paid
                || ex >= day
                || paid.year() < first_year
                || paid.year() >= day.year()
            {
                continue;
            }
            let later = events.iter().filter(|action| {
                action.shares != Some(0.0)
                    && action.ex.is_some_and(|date| date > record && date < day)
            });
            let factor = divisor(later.map(|action| {
                action.listed.filter(|listed| *listed <= day)?;
                action.shares
            }))?;
            let current = cash / factor;
            totals[(paid.year() - first_year) as usize] += current;
            let anniversary = next_payment_anniversary(paid, day)?;
            if anniversary <= day.checked_add_days(Days::new(90))? {
                season += current;
            }
        }
        if totals.iter().any(|total| !positive(*total)) || !positive(price) {
            return None;
        }
        let minimum = totals.into_iter().fold(f64::INFINITY, f64::min);
        Some(AnnualCash {
            min: minimum / price,
            mean: (totals.into_iter().sum::<f64>() / 3.0) / price,
            min_unpriced: minimum,
            seasonal: season / (3.0 * price),
        })
    }
}

fn next_payment_anniversary(paid: NaiveDate, day: NaiveDate) -> Option<NaiveDate> {
    fn in_year(paid: NaiveDate, year: i32) -> Option<NaiveDate> {
        NaiveDate::from_ymd_opt(year, paid.month(), paid.day())
            .or_else(|| NaiveDate::from_ymd_opt(year, 2, 28))
    }
    let this_year = in_year(paid, day.year())?;
    if this_year <= day {
        in_year(paid, day.year() + 1)
    } else {
        Some(this_year)
    }
}
