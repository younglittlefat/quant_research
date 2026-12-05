//! Yearly instrument concentration on separately verified native ledger data.

use super::numpy_sum;
use chrono::{Datelike, NaiveDate};
use serde::Serialize;
use std::collections::BTreeMap;

const DAILY_PNL_TOLERANCE: f64 = 1e-5;

#[derive(Clone, Copy, Debug)]
pub struct SessionPnl {
    pub trade_date: NaiveDate,
    pub ending_nav: f64,
    pub paid_withdrawal: f64,
    pub daily_return: f64,
}

#[derive(Clone, Copy, Debug)]
pub struct InstrumentPnl<'a> {
    pub trade_date: NaiveDate,
    pub instrument: Option<&'a str>,
    pub amount: f64,
}

#[derive(Debug, PartialEq, Eq)]
pub enum ConcentrationError {
    InvalidStressCalendar,
    InvalidInstrumentAttribution,
    UnreconciledPnl(NaiveDate),
}

#[derive(Debug, PartialEq, Serialize)]
pub struct AnnualConcentration<'a> {
    pub top_profitable_instrument: Option<&'a str>,
    pub share_of_positive_pnl: Option<f64>,
    pub positive_pnl: f64,
    pub net_pnl: f64,
    pub largest_absolute_share: Option<f64>,
}

#[derive(Debug, PartialEq, Serialize)]
pub struct Concentration<'a> {
    status: &'static str,
    pub years: BTreeMap<i32, AnnualConcentration<'a>>,
}

/// Pandas float64 group sums use a running compensation per group.
#[derive(Clone, Copy, Default)]
struct GroupSum {
    sum: f64,
    compensation: f64,
}

impl GroupSum {
    fn add(&mut self, value: f64) {
        let corrected = value - self.compensation;
        let next = self.sum + corrected;
        self.compensation = (next - self.sum) - corrected;
        self.sum = next;
    }
}

/// Port of `stress_native.concentration`. Inputs are in account currency, and
/// missing instrument rows contribute zero for reconciliation. Any nonzero
/// daily PnL still has to reconcile, including days with funded withdrawals.
/// Each ETF is one instrument. Optional sector grouping belongs to the caller.
pub fn concentration<'a>(
    sessions: &[SessionPnl],
    attribution: &[InstrumentPnl<'a>],
) -> Result<Concentration<'a>, ConcentrationError> {
    if sessions.is_empty()
        || sessions
            .windows(2)
            .any(|pair| pair[0].trade_date >= pair[1].trade_date)
    {
        return Err(ConcentrationError::InvalidStressCalendar);
    }

    let mut daily = sessions
        .iter()
        .map(|row| (row.trade_date, GroupSum::default()))
        .collect::<BTreeMap<_, _>>();
    let mut annual = sessions
        .iter()
        .map(|row| (row.trade_date.year(), BTreeMap::<&str, GroupSum>::new()))
        .collect::<BTreeMap<_, _>>();
    for row in attribution {
        let instrument = row
            .instrument
            .filter(|_| row.amount.is_finite())
            .ok_or(ConcentrationError::InvalidInstrumentAttribution)?;
        daily
            .get_mut(&row.trade_date)
            .ok_or(ConcentrationError::InvalidInstrumentAttribution)?
            .add(row.amount);
        annual
            .entry(row.trade_date.year())
            .or_default()
            .entry(instrument)
            .or_default()
            .add(row.amount);
    }

    for row in sessions {
        let expected =
            (row.ending_nav + row.paid_withdrawal) / (1.0 + row.daily_return) * row.daily_return;
        let difference = (daily[&row.trade_date].sum - expected).abs();
        if !difference.is_finite() || difference > DAILY_PNL_TOLERANCE {
            return Err(ConcentrationError::UnreconciledPnl(row.trade_date));
        }
    }

    let mut years = BTreeMap::new();
    for (year, instruments) in annual {
        let amounts: Vec<_> = instruments.values().map(|group| group.sum).collect();
        let absolute_pnl = numpy_sum(&amounts, f64::abs);
        let net_pnl = numpy_sum(&amounts, |amount| amount);
        let largest_absolute = amounts
            .iter()
            .map(|amount| amount.abs())
            .fold(0.0, f64::max);

        // Group keys are already in sorted instrument order. Stable descending
        // value order preserves the old alphabetic tie-break and sum order.
        let mut profitable: Vec<_> = instruments
            .into_iter()
            .filter_map(|(instrument, group)| (group.sum > 0.0).then_some((instrument, group.sum)))
            .collect();
        profitable.sort_by(|left, right| right.1.total_cmp(&left.1));
        let positive: Vec<_> = profitable.iter().map(|entry| entry.1).collect();
        let positive_pnl = numpy_sum(&positive, |amount| amount);
        if ![absolute_pnl, net_pnl, positive_pnl]
            .into_iter()
            .all(f64::is_finite)
        {
            return Err(ConcentrationError::InvalidInstrumentAttribution);
        }
        let leader = profitable.first();
        years.insert(
            year,
            AnnualConcentration {
                top_profitable_instrument: leader.map(|entry| entry.0),
                share_of_positive_pnl: leader.map(|entry| entry.1 / positive_pnl),
                positive_pnl,
                net_pnl,
                largest_absolute_share: (absolute_pnl != 0.0)
                    .then(|| largest_absolute / absolute_pnl),
            },
        );
    }
    Ok(Concentration {
        status: "available",
        years,
    })
}
