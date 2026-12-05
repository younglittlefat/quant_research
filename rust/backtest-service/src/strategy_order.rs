//! Common strategy request submitted for a funded opening session.
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Deserialize, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct StrategyOrder {
    pub trade_date: String,
    pub ts_code: String,
    pub side: OrderSide,
    pub quantity: i64,
    pub price: OrderPrice,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum OrderSide {
    Buy,
    Sell,
}

/// An opening limit constrains the modeled execution price, including slippage.
#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Serialize)]
#[serde(deny_unknown_fields, tag = "rule", rename_all = "snake_case")]
pub enum OrderPrice {
    MarketOpen {},
    OpenLimit { limit_price: f64 },
}

impl OrderPrice {
    pub(crate) fn rule(self) -> &'static str {
        match self {
            Self::MarketOpen {} => "market_open",
            Self::OpenLimit { .. } => "open_limit",
        }
    }

    pub(crate) fn limit(self) -> Option<f64> {
        match self {
            Self::MarketOpen {} => None,
            Self::OpenLimit { limit_price } => Some(limit_price),
        }
    }
}
