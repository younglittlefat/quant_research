//! Source85 formation adapter for the fixed TREND62 pool.
//!
//! This is a pure numerical bridge, not provider admission or a signed result.
//! The caller must verify the frozen source bytes, authorization, configuration
//! and account model before passing observed bars. Unknown pools are rejected.

use chrono::{Duration, NaiveDate};
use crate::{trend_base, trend_signal, trend_signal_cluster, trend_signal_components,
            trend_signal_csv, trend_signal_momentum, trend_signal_volatility};

pub const SYMBOLS: [&str; 20] = [
    "159870.SZ", "159851.SZ", "159807.SZ", "159994.SZ", "159819.SZ",
    "159901.SZ", "159998.SZ", "159842.SZ", "159747.SZ", "159735.SZ",
    "159996.SZ", "159852.SZ", "159869.SZ", "159845.SZ", "159740.SZ",
    "159866.SZ", "159841.SZ", "159993.SZ", "159741.SZ", "159742.SZ",
];

#[derive(Clone, Debug)]
pub struct ObservedBar {
    pub day: NaiveDate,
    pub open: f64,
    pub high: f64,
    pub low: f64,
    pub close: f64,
    /// The source's `observed_vol` unit is multiplied by 100 exactly once.
    pub volume: f64,
    pub adj_factor: f64,
}

#[derive(Clone, Debug)]
pub struct ObservedSeries { pub symbol: String, pub bars: Vec<ObservedBar> }

#[derive(Clone, Debug)]
pub struct FormationDay {
    pub as_of: NaiveDate,
    pub assets: Vec<trend_signal::Asset>,
    pub base_events: Vec<[i8; 3]>,
    base_sigma: Vec<Option<f64>>,
    raw_bars: Vec<Vec<trend_base::Bar>>,
    base_quotes: Vec<Option<trend_base::DetailQuote>>,
}

impl FormationDay {
    pub fn candidate(&self, role: trend_signal::Role) -> Result<trend_signal::Formation, &'static str> {
        trend_signal::form(&self.assets, role)
    }

    /// Drop only raw bars that every account-dependent Base operation already
    /// excludes by the frozen 500-calendar-day window. Candidate facts,
    /// adjusted prices, ranks and component events have already been formed.
    /// The resulting value contains no holdings, fills or account state.
    pub(crate) fn compact_for_accounts(mut self) -> Result<Self, &'static str> {
        let start = self.as_of.checked_sub_signed(Duration::days(500)).ok_or("invalid_trend_formation_date")?;
        for bars in &mut self.raw_bars {
            bars.retain(|bar| bar.day >= start && bar.day <= self.as_of);
            bars.shrink_to_fit();
        }
        Ok(self)
    }

    pub(crate) fn cached_raw_bar_count(&self) -> usize {
        self.raw_bars.iter().map(Vec::len).sum()
    }

    /// The account snapshot is supplied by that account's execution loop
    /// after its own actions, fills and end-of-day marks. Score ties are
    /// explicitly rejected until pandas' original ordering is reproducible.
    fn base_market(&self, account: &trend_base::Account) -> Result<Vec<trend_base::MarketAsset>, &'static str> {
        if account.as_of != self.as_of { return Err("trend_base_snapshot_date_differs"); }
        if self.assets.iter().all(|a| a.cluster.is_none()) {
            return Err("trend_base_no_mature_cluster_inputs");
        }
        let scores: Vec<_> = self.assets.iter().map(|a| a.score).collect();
        let ranks = trend_signal_momentum::rank_values(&scores)?;
        Ok((0..self.assets.len()).map(|i| trend_base::MarketAsset {
            symbol: self.assets[i].symbol.clone(), score: self.assets[i].score, rank: ranks[i],
            cluster: self.assets[i].cluster, sigma: self.base_sigma[i],
            events: self.base_events[i], bars: self.raw_bars[i].clone(),
        }).collect())
    }

    pub fn deployed_base(&self, account: &trend_base::Account) -> Result<trend_base::Decision, &'static str> {
        let market = self.base_market(account)?;
        trend_base::decide(&market, account)
    }

    /// Full diagnostic receipt for the original native Base decision. The
    /// service still requires independent audit, evaluation and admission.
    pub fn deployed_base_complete(&self, account: &trend_base::Account)
        -> Result<(trend_base::Decision, serde_json::Value), &'static str> {
        let market = self.base_market(account)?;
        let decision = trend_base::decide(&market, account)?;
        let result = trend_base::complete_result(&market, account, &self.base_quotes, &decision)?;
        Ok((decision, result))
    }
}

pub fn prepare_day(input: &[ObservedSeries], as_of: NaiveDate) -> Result<FormationDay, &'static str> {
    if input.len() != SYMBOLS.len() || input.iter().zip(SYMBOLS).any(|(a, name)| a.symbol != name) {
        return Err("trend62_frozen_pool_differs");
    }
    let start = as_of.checked_sub_signed(Duration::days(500)).ok_or("invalid_trend_formation_date")?;
    let components = [trend_signal_components::Component::Macd,
                      trend_signal_components::Component::Supertrend,
                      trend_signal_components::Component::Aroon];
    let mut assets = Vec::with_capacity(input.len());
    let mut all_events = Vec::with_capacity(input.len());
    let mut all_raw = Vec::with_capacity(input.len());
    let mut all_quotes = Vec::with_capacity(input.len());
    let mut base_sigma = Vec::with_capacity(input.len());
    let mut cluster_input = Vec::with_capacity(input.len());
    for series in input {
        // Ignore future bars before validation as well as calculation. Source
        // integrity checks remain the responsibility of the outer input gate.
        let past: Vec<_> = series.bars.iter().filter(|b| b.day <= as_of).collect();
        if !past.windows(2).all(|w| w[0].day < w[1].day) {
            return Err("invalid_trend_observed_bar_order");
        }
        let mut adjusted = Vec::with_capacity(past.len());
        let mut raw = Vec::with_capacity(past.len());
        for b in past {
            if [b.open, b.high, b.low, b.close, b.adj_factor].iter().any(|x| !x.is_finite() || *x <= 0.0)
                || !b.volume.is_finite() || b.volume < 0.0
            {
                return Err("unsupported_trend_observed_bar");
            }
            let adjusted_open = trend_signal_csv::roundtrip(b.open*b.adj_factor)?;
            let mut high = trend_signal_csv::roundtrip(b.high*b.adj_factor)?;
            let mut low = trend_signal_csv::roundtrip(b.low*b.adj_factor)?;
            let close = trend_signal_csv::roundtrip(b.close*b.adj_factor)?;
            let volume = trend_signal_csv::roundtrip(b.volume*100.0)?;
            if adjusted_open <= 0.0 || high <= 0.0 || low <= 0.0 || close <= 0.0 {
                return Err("unsupported_trend_adjusted_bar");
            }
            if high < low { std::mem::swap(&mut high, &mut low); }
            adjusted.push(trend_signal_components::SignalBar { day: b.day, high, low, close, volume });
            raw.push(trend_base::Bar { day: b.day, high: trend_signal_csv::roundtrip(b.high)?,
                                      low: trend_signal_csv::roundtrip(b.low)?,
                                      close: trend_signal_csv::roundtrip(b.close)? });
        }
        let visible: Vec<_> = adjusted.iter().filter(|b| b.day >= start).collect();
        let close: Vec<_> = visible.iter().map(|b| b.close).collect();
        let mut intent = [None; 3];
        let mut events = [0; 3];
        if let Some(last) = visible.last() {
            for c in 0..3 {
                intent[c] = trend_signal_components::component_state(&adjusted, last.day, components[c])?
                    .intended_position;
                events[c] = trend_signal_components::scan_event(&adjusted, as_of, components[c])?;
            }
        }
        let candidate_sigma = trend_signal_volatility::volatility(&close,
            trend_signal_volatility::VolatilityPolicy::Trend62Candidate)?;
        base_sigma.push(trend_signal_volatility::volatility(&close,
            trend_signal_volatility::VolatilityPolicy::DeployedBase)?);
        let score = trend_signal_momentum::score(&close)?;
        cluster_input.push(trend_signal_cluster::CloseSeries { symbol: series.symbol.clone(),
            bars: adjusted.iter().map(|b| trend_signal_cluster::CloseBar { day: b.day, close: b.close }).collect() });
        assets.push(trend_signal::Asset { symbol: series.symbol.clone(), score, cluster: None,
                                         sigma: candidate_sigma, intent });
        all_events.push(events);
        let quote = visible.last().map(|last| {
            let raw_close = raw.iter().rev().find(|bar| bar.day == last.day)
                .expect("adjusted and raw observations share a calendar").close;
            trend_base::DetailQuote { day:last.day, price:raw_close, adjusted_close:last.close }
        });
        all_quotes.push(quote);
        all_raw.push(raw);
    }
    let groups = trend_signal_cluster::clusters(&cluster_input, as_of)?;
    for (asset, group) in assets.iter_mut().zip(groups) { asset.cluster = group.map(|x| x as i32); }
    Ok(FormationDay { as_of, assets, base_events: all_events, base_sigma, raw_bars: all_raw,
                      base_quotes: all_quotes })
}
