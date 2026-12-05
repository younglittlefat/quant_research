//! Complete deployed-family-mix decision trace for the one frozen TREND62
//! contract. This is produced from the computed account state and signals;
//! it must never consume a saved decision or order as a replay input.
use super::*;
use serde_json::{json, Map, Value};

const IDS: [&str; 3] = ["macd_core", "supertrend_capture", "aroon_hybrid_sleeve"];
const LABELS: [&str; 3] = ["MACD core", "Supertrend capture", "Aroon hybrid sleeve"];
const STRATEGIES: [&str; 3] = ["macd_cross", "supertrend", "aroon_hybrid"];
const FACTORS: [f64; 3] = [0.56, 0.24, 0.20];
const FORCED: [&str; 9] = ["risk", "stop", "circuit", "force", "forced",
    "trend reversal", "strategy sell signal", "target_out", "exit"];

/// Last observed execution and adjusted closes in the 500-calendar-day
/// formation window, after the frozen CSV scalar conversion.
#[derive(Clone, Debug)]
pub struct Quote {
    pub day: NaiveDate,
    pub price: f64,
    pub adjusted_close: f64,
}

fn map(entries: impl IntoIterator<Item = (String, Value)>) -> Value {
    Value::Object(entries.into_iter().collect())
}

fn position(position: &Position, quote: &Quote) -> Value {
    json!({"shares":position.shares, "weight":position.weight, "price":position.price,
        "value":position.shares as f64 * position.price, "price_source":"raw_close",
        "execution_price":position.price, "execution_price_source":"raw_close",
        "price_date":quote.day.format("%Y%m%d").to_string(), "close":quote.adjusted_close,
        "raw_close":position.price, "adj_close":quote.adjusted_close})
}

fn order(order: &Order, quote: &Quote) -> Value {
    json!({"symbol":order.symbol, "action":if order.action == Action::Buy {"buy"} else {"sell"},
        "shares":order.shares, "reason":order.reason, "signal_strength":order.signal_strength,
        "momentum_score":order.momentum_score, "target_weight":order.target_weight,
        "current_price":order.price, "estimated_value":order.shares as f64 * order.price,
        "price_source":"raw_close", "execution_price":order.price, "execution_price_source":"raw_close",
        "price_date":quote.day.format("%Y%m%d").to_string(), "close":quote.adjusted_close,
        "raw_close":order.price, "adj_close":quote.adjusted_close})
}

fn add(value: &mut Value, key: &str, item: Value) {
    value.as_object_mut().expect("internal result is an object").insert(key.to_owned(), item);
}

// Python's sum(empty_generator) is the integer 0, while every non-empty
// estimated-notional or fee series is a floating point sum.
fn python_sum(values: &[f64]) -> Value {
    if values.is_empty() { json!(0) } else { json!(values.iter().copied().sum::<f64>()) }
}

fn forced(order: &Order) -> bool {
    let reason = order.reason.to_lowercase();
    order.action == Action::Sell && (reason == "sell" || FORCED.iter().any(|token| reason.contains(token)))
}

fn same_order(a: &Order, b: &Order) -> bool {
    a.symbol == b.symbol && a.action == b.action && a.shares == b.shares
        && a.price.to_bits() == b.price.to_bits() && a.reason == b.reason
        && a.signal_strength.to_bits() == b.signal_strength.to_bits()
        && a.momentum_score.to_bits() == b.momentum_score.to_bits()
        && a.target_weight.to_bits() == b.target_weight.to_bits()
}

/// Render every field of the frozen complete decision from native facts.
/// Empty execution-policy history is the original trend-account scope.
pub fn complete_result(assets: &[MarketAsset], account: &Account, quotes: &[Option<Quote>],
                       decision: &Decision) -> BaseResult<Value> {
    validate(assets, account)?;
    if quotes.len() != assets.len() || decision.components.len() != 3 {
        return Err("invalid_trend_base_detail_inputs");
    }
    let lookup: BTreeMap<_, _> = assets.iter().enumerate()
        .map(|(i, a)| (a.symbol.as_str(), i)).collect();
    for (i, asset) in assets.iter().enumerate() {
        match (observed_price(asset, account.as_of), &quotes[i]) {
            (None, None) => {}
            (Some(price), Some(quote)) if price.to_bits() == quote.price.to_bits()
                && quote.adjusted_close.is_finite() && quote.adjusted_close > 0.0
                && quote.day <= account.as_of
                && asset.bars.iter().rev().find(|b| b.day <= account.as_of).map(|b| b.day) == Some(quote.day) => {}
            _ => return Err("trend_base_detail_quote_differs"),
        }
    }
    let quote = |name: &str| -> BaseResult<&Quote> {
        let i = *lookup.get(name).ok_or("trend_base_detail_unknown_symbol")?;
        quotes[i].as_ref().ok_or("trend_base_detail_missing_quote")
    };
    let held: BTreeMap<_, _> = account.holdings.iter().map(|h| (h.symbol.as_str(), h)).collect();
    let target: BTreeMap<_, _> = decision.target_positions.iter()
        .map(|p| (p.symbol.as_str(), p)).collect();

    let mut components = Vec::new();
    for (component, facts) in decision.components.iter().enumerate() {
        let signals = map(assets.iter().zip(quotes).filter_map(|(asset, q)|
            q.as_ref().map(|_| (asset.symbol.clone(), json!(asset.events[component])))));
        let mut targets = Map::new();
        for p in &facts.target_positions {
            targets.insert(p.symbol.clone(), position(p, quote(&p.symbol)?));
        }
        let buys: Vec<_> = facts.to_buy.iter().map(|b| {
            let mut row = json!({"symbol":b.symbol, "shares":b.shares, "reason":b.reason});
            if let Some(w) = b.target_weight { add(&mut row, "target_weight", json!(w)); }
            row
        }).collect();
        let sells: Vec<_> = facts.to_sell.iter().map(|(s, reason)| json!({"symbol":s, "reason":reason})).collect();
        components.push(json!({"component_id":IDS[component], "label":LABELS[component],
            "strategy":STRATEGIES[component], "configured_weight":FACTORS[component],
            "effective_weight":FACTORS[component], "signals":signals,
            "target_portfolio":{"to_buy":buys,"to_sell":sells,"to_hold":facts.to_hold,
                                "target_positions":targets}}));
    }

    let mut scored: Vec<_> = assets.iter().filter(|a| a.rank.is_some()).collect();
    scored.sort_by_key(|a| a.rank.unwrap());
    let scores: Vec<_> = scored.into_iter().map(|a|
        json!({"symbol":a.symbol,"raw_score":a.score.unwrap(),"rank":a.rank.unwrap()})).collect();
    let risk = map(decision.risks.iter().map(|(s, state)| (s.clone(),
        json!({"stop_loss":state.stop,"time_stop":state.time_stop,"reason":state.reason}))));
    let mut buys = Vec::new();
    for (name, p) in &target {
        if !held.contains_key(name) {
            let index = *decision.origins.get(*name).ok_or("trend_base_detail_missing_origin")?;
            buys.push(json!({"symbol":name,"shares":p.shares,"target_weight":p.weight,
                             "reason":format!("family_mix:{}", IDS[index])}));
        }
    }
    let mut sells: Vec<(String, String)> = Vec::new();
    for name in held.keys().filter(|s| !target.contains_key(*s)) {
        let reason = if let Some(&index) = decision.origins.get(*name) {
            format!("family_mix:{}", IDS[index])
        } else {
            decision.risks.get(*name).map(|r| r.reason.as_str()).filter(|r| !r.is_empty())
                .unwrap_or("risk_exit").to_owned()
        };
        sells.push(((*name).to_owned(), reason));
    }
    for (name, state) in &decision.risks {
        if target.contains_key(name.as_str()) && (state.stop || state.time_stop)
            && !sells.iter().any(|(s, _)| s == name) {
            sells.push((name.clone(), if state.reason.is_empty() { "risk_exit".into() } else { state.reason.clone() }));
        }
    }
    let mut signals = Map::new();
    for (asset, q) in assets.iter().zip(quotes) {
        if q.is_some() {
            let signal = if sells.iter().any(|(s, _)| s == &asset.symbol) { -1 }
                else if target.contains_key(asset.symbol.as_str()) && !held.contains_key(asset.symbol.as_str()) { 1 }
                else { 0 };
            signals.insert(asset.symbol.clone(), json!(signal));
        }
    }
    let mut to_hold: Vec<String> = held.keys().filter(|s|
        target.contains_key(*s) && !sells.iter().any(|(name, _)| name == **s))
        .map(|s| (*s).to_owned()).collect();
    // trade_orders appends a same-day holding to to_hold when T+1 suppresses
    // its otherwise requested sale.
    for (name, holding) in &held {
        let wanted = target.get(name).map_or(0, |p| p.shares);
        if wanted < holding.shares && holding.entry_date >= account.as_of
            && !to_hold.iter().any(|s| s == *name) {
            to_hold.push((*name).to_owned());
        }
    }

    let day = account.as_of.to_string();
    let mut raw = Vec::new();
    let mut actionable = Vec::new();
    let mut deferred = Vec::new();
    let mut policy_decisions = Vec::new();
    let mut raw_values = Vec::new();
    let mut actionable_values = Vec::new();
    let mut deferred_values = Vec::new();
    let mut raw_fees = Vec::new();
    let mut actionable_fees = Vec::new();
    let mut deferred_fees = Vec::new();
    let mut kept_orders = Vec::new();
    let mut deferred_orders = Vec::new();
    let (mut exemptions, mut accumulations) = (0usize, 0usize);
    for (index, original) in decision.raw_orders.iter().enumerate() {
        let plain = order(original, quote(&original.symbol)?);
        let mut row = plain.clone();
        add(&mut row, "raw_index", json!(index));
        add(&mut row, "as_of_date", json!(day));
        let value = original.shares as f64 * original.price;
        let fee = if value > 0.0 { (value * 0.0003).max(5.0) } else { 0.0 };
        let exempt = forced(original);
        let defers = !exempt && value < 500.0;
        let action = if original.action == Action::Buy { "buy" } else { "sell" };
        let accumulation = if defers {
            accumulations += 1;
            json!({"symbol":original.symbol,"action":action,"prior_deferred_count":0,
                "prior_deferred_value":0,"current_value":value,"estimated_cumulative_value":value,
                "threshold_met":false,"lookback_days":5,"prior_dates":[]})
        } else { Value::Null };
        if exempt { exemptions += 1; }
        let reasons: Vec<&str> = if defers { vec!["below_min_notional"] } else { vec![] };
        policy_decisions.push(json!({"raw_index":index,"symbol":original.symbol,"action":action,
            "shares":original.shares,"estimated_value":value,"estimated_fee":fee,
            "decision":if defers {"defer"} else {"keep"},"reasons":reasons,
            "forced_exit_exempt":exempt,"history_match":null,"deferred_accumulation":accumulation}));
        raw_values.push(value);
        raw_fees.push(fee);
        raw.push(row.clone());
        if defers {
            add(&mut row, "execution_policy_decision", json!("defer"));
            add(&mut row, "defer_reason", json!("below_min_notional"));
            add(&mut row, "defer_reasons", json!(["below_min_notional"]));
            add(&mut row, "estimated_fee", json!(fee));
            add(&mut row, "history_match", Value::Null);
            add(&mut row, "deferred_accumulation", accumulation);
            deferred.push(row);
            deferred_values.push(value);
            deferred_fees.push(fee);
            deferred_orders.push(original);
        } else {
            actionable.push(plain);
            actionable_values.push(value);
            actionable_fees.push(fee);
            kept_orders.push(original);
        }
    }
    if kept_orders.len() != decision.orders.len() || deferred_orders.len() != decision.deferred_orders.len()
        || kept_orders.iter().zip(&decision.orders).any(|(a, b)| !same_order(a, b))
        || deferred_orders.iter().zip(&decision.deferred_orders).any(|(a, b)| !same_order(a, b)) {
        return Err("trend_base_detail_order_policy_differs");
    }
    let counts = if deferred.is_empty() { json!({}) } else { json!({"below_min_notional":deferred.len()}) };
    let policy = json!({"version":1,"enabled":true,"strategy_id":"trend_current_default_family_mix",
        "config":{"enabled":true,"min_notional":500.0,"reversal_lookback_days":3,"reversal_notional":2000.0,
            "deferred_accumulation_enabled":true,"deferred_accumulation_days":5,
            "commission_rate":0.0003,"min_fee":5.0,"forced_exit_reason_tokens":FORCED},
        "raw_order_count":raw.len(),"actionable_order_count":actionable.len(),
        "deferred_order_count":deferred.len(),"history_order_count":0,"risk_exit_exempt_count":exemptions,
        "estimated_raw_value":python_sum(&raw_values),"estimated_actionable_value":python_sum(&actionable_values),
        "estimated_deferred_value":python_sum(&deferred_values),"estimated_raw_fee":python_sum(&raw_fees),
        "estimated_actionable_fee":python_sum(&actionable_fees),"estimated_deferred_fee":python_sum(&deferred_fees),
        "deferred_accumulation_observation_count":accumulations,"deferred_accumulation_threshold_met_count":0,
        "defer_reason_counts":counts,"defer_all_reason_counts":counts});
    let kept: BTreeSet<_> = decision.orders.iter().map(|o| (o.symbol.as_str(), o.action == Action::Buy)).collect();
    buys.retain(|b| kept.contains(&(b["symbol"].as_str().unwrap(), true)));
    let retained_sells: Vec<_> = sells.iter().filter(|(name, _)|
        kept.contains(&(name.as_str(), false))).map(|(name, reason)| json!({"symbol":name,"reason":reason})).collect();
    let mut target_positions = Map::new();
    for p in &decision.target_positions { target_positions.insert(p.symbol.clone(), position(p, quote(&p.symbol)?)); }
    let metadata = json!({"as_of_date":day,"execution_mode":"family_mix",
        "mix_label":"macd_supertrend_aroon_hybrid_sleeve_20","mix_type":"risk_budgeted_family_mix",
        "component_count":3,"weighting_mode":"static",
        "num_buy_orders":decision.raw_orders.iter().filter(|o| o.action == Action::Buy).count(),
        "num_sell_orders":decision.raw_orders.iter().filter(|o| o.action == Action::Sell).count(),
        "execution_policy":policy,"num_raw_orders":raw.len(),"num_deferred_orders":deferred.len(),
        "num_actionable_orders":actionable.len()});
    Ok(json!({"scores":scores,"risk_status":risk,"component_runs":components,
        "target_portfolio":{"to_buy":buys,"to_sell":retained_sells,"to_hold":to_hold,
                            "target_positions":target_positions},
        "signals":signals,"effective_component_weights":{"macd_core":0.56,"supertrend_capture":0.24,
                                                         "aroon_hybrid_sleeve":0.20},
        "orders":actionable,"raw_orders":raw,"deferred_orders":deferred,
        "execution_policy_decisions":policy_decisions,"execution_policy":policy,"circuit_breaker":false,
        "max_total_exposure":0.95,
        "allocation_diagnostics":{"weighting_mode":"static","allocation_policy_present":false,
                                  "allocation_policy_applied":false},"metadata":metadata}))
}
