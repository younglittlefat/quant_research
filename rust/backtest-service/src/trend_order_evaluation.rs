//! Original trend-round comparisons and descriptive attribution from independently audited order books.
use crate::{error::{Error, Result}, metrics, trend_base_evaluation::{gap, instrument_pnl, pair, risk, stress_concentration, window, GroupSum},
    trend_replay::ObservedOrders, strategy_order::StrategyOrder};
use serde::Deserialize;
use serde_json::{json, Map, Value};
use std::collections::{BTreeMap, BTreeSet};

fn bad() -> Error { Error::bad("trend_order_evaluation_differs") }
fn text<'a>(v: &'a Value, key: &str) -> Result<&'a str> { v[key].as_str().ok_or_else(bad) }
fn num(v: &Value, key: &str) -> Result<f64> { v[key].as_f64().filter(|x| x.is_finite()).ok_or_else(bad) }
fn rows<'a>(v: &'a Value, key: &str) -> Result<&'a Vec<Value>> { v[key].as_array().ok_or_else(bad) }
fn strings(v: &Value) -> Result<BTreeSet<String>> {
    serde_json::from_value::<Vec<String>>(v.clone()).map(|v| v.into_iter().collect()).map_err(|_| bad())
}

const REGIMES: [&str; 4] = ["up", "down", "mixed", "unknown"];
type Sums = [GroupSum; 4];
fn totals(sums: &Sums) -> Value {
    Value::Object(REGIMES.iter().zip(sums).map(|(name, sum)| (name.to_string(), json!(sum.sum))).collect())
}

#[derive(Deserialize)]
struct Episode {
    ts_code: String, episode_id: String, regime: String, episode_start: String, episode_end: String, ongoing: bool,
}
#[derive(Default)]
struct Observed { values: Vec<f64>, held: usize, start: String, end: String }

pub(crate) struct Round {
    definition: Value, inputs: Value, registry: Value, cohort: String,
    episodes: BTreeMap<String, Vec<Episode>>, calendar: Vec<String>,
    returns: BTreeMap<(String, String), Vec<f64>>, activity: Map<String, Value>, attribution: Map<String, Value>,
    stress: Map<String,Value>,
}

impl Round {
    pub(crate) fn new(definition: Value, market: Value, inputs: &Value, cohort: &str) -> Result<Self> {
        let roles = definition["roles"].as_object().ok_or_else(bad)?;
        let assets = inputs["assets"].as_object().ok_or_else(bad)?;
        if roles.keys().ne(assets.keys()) || roles.is_empty() { return Err(bad()); }
        let mut episodes = BTreeMap::<String, Vec<Episode>>::new();
        if inputs.get("attribution_unavailable").is_none() {
            for row in rows(inputs, "episodes")? {
                let e: Episode = serde_json::from_value(row.clone()).map_err(|_| bad())?;
                if !REGIMES.contains(&e.regime.as_str()) || e.episode_start > e.episode_end ||
                    e.episode_id != format!("{}:{}:{}", e.ts_code, e.regime, e.episode_start) { return Err(bad()); }
                let entries = episodes.entry(e.ts_code.clone()).or_default();
                if entries.last().is_some_and(|prior| prior.episode_end >= e.episode_start) { return Err(bad()); }
                entries.push(e);
            }
            if episodes.is_empty() || !market["trend_attribution"]["registry_ref"].is_object() { return Err(bad()); }
        }
        Ok(Self {definition, inputs:inputs.clone(), registry:market["trend_attribution"]["registry_ref"].clone(),
            cohort:cohort.to_owned(), episodes, calendar:vec![], returns:BTreeMap::new(),
            activity:Map::new(), attribution:Map::new(), stress:Map::new()})
    }

    fn attribution(&self, book: &Value, role: &str, dates: &[String], returns: &[f64]) -> Result<Value> {
        if let Some(reason) = self.inputs.get("attribution_unavailable") {
            return Ok(json!({"schema":"trend_attribution_v1","status":"unavailable","reason":reason.as_str().ok_or_else(bad)?}));
        }
        let mut overall = Sums::default();
        let mut yearly = BTreeMap::<String, Sums>::new();
        let mut instruments = BTreeMap::<String, Sums>::new();
        let mut indices = BTreeMap::new();
        let mut observations: Vec<(&Episode, Observed)> = Vec::new();
        let (mut known, mut held) = (0usize, 0usize);
        let symbols = instrument_pnl(book, dates, returns, strings(&self.inputs["assets"][role])?, |day, symbol, pnl, owned| {
            let list = self.episodes.get(symbol).ok_or_else(bad)?;
            let idx = list.partition_point(|e| e.episode_end.as_str() < day);
            let episode = list.get(idx).filter(|e| e.episode_start.as_str() <= day).ok_or_else(bad)?;
            let regime = REGIMES.iter().position(|r| *r == episode.regime).ok_or_else(bad)?;
            overall[regime].add(pnl);
            yearly.entry(day.get(..4).ok_or_else(bad)?.to_owned()).or_default()[regime].add(pnl);
            instruments.entry(symbol.to_owned()).or_default()[regime].add(pnl);
            let i = *indices.entry(&episode.episode_id).or_insert_with(|| {
                let index = observations.len();
                observations.push((episode, Observed {start:day.to_owned(), ..Default::default()}));
                index
            });
            let group = &mut observations[i].1;
            group.values.push(pnl);
            group.end = day.to_owned();
            group.held += usize::from(owned);
            held += usize::from(owned);
            known += usize::from(episode.regime != "unknown");
            Ok(())
        })?;
        let accounts = rows(book, "daily_account")?;
        let nav = num(accounts.last().ok_or_else(bad)?, "reported_nav")?;
        let initial = num(rows(book, "execution_contract")?.first().ok_or_else(bad)?, "initial_cash")?;
        if (overall.iter().map(|v| v.sum).sum::<f64>() - (nav - initial)).abs() > 1e-5 { return Err(bad()); }
        let groups = |m: BTreeMap<String, Sums>| Value::Object(m.into_iter().map(|(key, v)| (key, totals(&v))).collect());
        let episodes: Vec<_> = observations.iter().map(|(e, o)| json!({"ts_code":e.ts_code,"episode_id":e.episode_id,
            "regime":e.regime,"start":e.episode_start,"end":e.episode_end,"ongoing":e.ongoing,"observation_start":o.start,
            "observation_end":o.end,"pnl_cny":metrics::numpy_sum(&o.values,|x| x),"held_sessions":o.held})).collect();
        let count = symbols.len() * dates.len();
        Ok(json!({"schema":"trend_attribution_v1","status":"available","scope":"own_ETF_adjusted_close_trend_descriptive",
            "initial_cash_cny":initial,"final_nav_cny":nav,"pnl_by_regime_cny":totals(&overall),"trend_income_cny":overall[0].sum,
            "trend_income_over_initial_cash":overall[0].sum / initial,"year":groups(yearly),"instrument":groups(instruments),
            "episodes":episodes,"coverage":{"account_sessions":dates.len(),"instrument_sessions":count,
            "opportunity_pool_scope":"declared_account_assets_plus_native_pnl","opportunity_symbols":symbols,
            "known_instrument_sessions":known,"unknown_instrument_sessions":count-known,
            "known_instrument_session_fraction":(count > 0).then(|| known as f64 / count as f64),"held_instrument_sessions":held,
            "cash_only_sessions":accounts.iter().filter(|row|row["position_count"].as_u64()==Some(0)).count()}}))
    }

    pub(crate) fn observe(&mut self, row: &Value, book: &Value, input: &ObservedOrders) -> Result<()> {
        let role = text(row, "role")?;
        let scenario = text(row, "scenario")?;
        if row["cohort"] != self.cohort || self.definition["roles"].get(role).is_none() { return Err(bad()); }
        let equity = rows(book, "daily_equity")?;
        let dates = equity.iter().map(|r| text(r, "trade_date").map(str::to_owned)).collect::<Result<Vec<_>>>()?;
        let returns = equity.iter().map(|r| num(r, "daily_return")).collect::<Result<Vec<_>>>()?;
        if self.calendar.is_empty() { self.calendar = dates.clone(); }
        metrics::session_returns(&dates, &self.calendar, &returns).map_err(|_| bad())?;
        let key = format!("{role}/{scenario}");
        let fills = rows(book, "fills")?;
        let mut reasons = BTreeMap::<String, usize>::new();
        let mut filled = 0;
        for fill in fills {
            filled += usize::from(num(fill, "fill_quantity")? != 0.0);
            *reasons.entry(text(fill, "reason")?.to_owned()).or_default() += 1;
        }
        let last = num(rows(book, "daily_account")?.last().ok_or_else(bad)?, "reported_nav")?;
        self.activity.insert(key.clone(), json!({"orders":fills.len(),"filled_orders":filled,"opening_reasons":reasons,"last_nav":last}));
        self.attribution.insert(key, self.attribution(book, role, &dates, &returns)?);
        if scenario == "normal" {
            let normal = metrics::stress_risk(&dates,&returns).map_err(|_|bad())?;
            let execution = if self.cohort=="cash_start_2026" {
                execution_samples(input, &self.inputs["execution_samples"][role], fills, &self.cohort, &dates, normal)?
            } else { json!({"status":"unavailable","reason":"trend execution faults sampled on cash_start_2026"}) };
            self.stress.insert(role.to_owned(), json!({"cohort":self.cohort,"normal":risk(normal),
                "worst_realized_20_sessions":window(metrics::adverse_window(&dates,&returns).map_err(|_|bad())?),
                "sector_concentration":{"status":"unavailable","reason":"no frozen industry mapping for this account"},
                "concentration":stress_concentration(book,&dates,&returns)?,"execution_cohort":self.cohort,"execution":execution}));
        }
        if self.returns.insert((role.to_owned(), scenario.to_owned()), returns).is_some() { return Err(bad()); }
        Ok(())
    }

    pub(crate) fn reference_account(&mut self, row: &Value, evaluation: &Value, equity: Vec<u8>) -> Result<()> {
        let role = text(row, "role")?;
        let scenario = text(row, "scenario")?;
        let (dates, returns) = crate::trend_base_readback::daily_returns(equity)?;
        metrics::session_returns(&dates, &self.calendar, &returns).map_err(|_|bad())?;
        if row["cohort"] != self.cohort || self.definition["roles"].get(role).is_none()
            || self.returns.insert((role.to_owned(), scenario.to_owned()), returns).is_some() { return Err(bad()); }
        let key = format!("{role}/{scenario}");
        let copy = |section: &Value, name: &str| section.get(name).filter(|v|v.is_object()).cloned().ok_or_else(bad);
        self.activity.insert(key.clone(), copy(&evaluation["activity"], &key)?);
        self.attribution.insert(key.clone(), copy(&evaluation["trend_attribution"], &key)?);
        if scenario == "normal" {
            self.stress.insert(role.to_owned(), copy(&evaluation["stress_reference"]["roles"], role)?);
        }
        Ok(())
    }

    pub(crate) fn finish(mut self, evaluation: &mut Value) -> Result<()> {
        let candidates = self.definition["candidates"].as_object().ok_or_else(bad)?;
        let controls = self.definition["controls"].as_object().ok_or_else(bad)?;
        let roles = self.definition["roles"].as_object().ok_or_else(bad)?;
        if candidates.is_empty() || candidates.keys().ne(controls.keys()) || self.returns.len()!=roles.len()*3 { return Err(bad()); }
        let mut common: BTreeSet<_> = roles.keys().cloned().collect();
        for value in candidates.values() { if !common.remove(value.as_str().ok_or_else(bad)?) { return Err(bad()); } }
        for value in controls.values() { for role in strings(value)? { common.remove(&role); } }
        if common.is_empty() { return Err(bad()); }
        for (role, item) in &mut self.stress {
            let measured = |scenario: &str| metrics::stress_risk(&self.calendar,
                self.returns.get(&(role.clone(),scenario.to_owned())).ok_or_else(bad)?).map_err(|_|bad());
            let normal = measured("normal")?;
            for scenario in ["cost","delay"] {
                let other = measured(scenario)?;
                item["verified_scenarios"][scenario] = json!({"metrics":risk(other),"delta":gap(metrics::stress_gaps(&other,&normal))});
            }
        }
        let mut comparisons = Map::new();
        for (item, role) in candidates {
            let candidate = role.as_str().ok_or_else(bad)?;
            let mut pairs = Map::new();
            for peer in common.union(&strings(&controls[item])?) {
                for scenario in ["normal", "cost", "delay"] {
                    let daily = |r: &str| self.returns.get(&(r.to_owned(),scenario.to_owned())).ok_or_else(bad);
                    let result = metrics::paired_metrics(&self.calendar, daily(candidate)?, &self.calendar, daily(peer)?).map_err(|_|bad())?;
                    pairs.insert(format!("{peer}/{scenario}"), pair(result));
                }
            }
            comparisons.insert(item.clone(), Value::Object(pairs));
        }
        let fields = json!({"scope":"trend_following_round","candidate":self.definition["candidate_id"],"candidates":candidates,
            "controls":controls,"cohort":self.cohort,"period":{"start":self.calendar.first().ok_or_else(bad)?,
            "end":self.calendar.last().ok_or_else(bad)?,"sessions":self.calendar.len(),"initial_cash_cny":100000,"annualization_sessions":252},
            "comparisons":comparisons,"activity":self.activity,"trend_attribution_registry_ref":self.registry,
            "trend_attribution":self.attribution,"opening_policy":self.inputs["opening_policy"]});
        evaluation.as_object_mut().ok_or_else(bad)?.extend(fields.as_object().ok_or_else(bad)?.clone());
        evaluation["stress_reference"]=json!({"schema":"qr-advisory-stress-v1","purpose":"research_reference_only",
            "approved_accounts":self.returns.len(),"roles":self.stress,"attribution_unit":"traded_instrument_no_fund_lookthrough",
            "risk_basis":"all recorded sessions; 252 sessions/year; signed drawdown; native funding-adjusted returns",
            "sample_basis":"latest independent year if present; first/middle/last fill days; one buy per day; most frequent buy instrument",
            "concentration_basis":"account currency; yearly top positive net instrument PnL / sum of positive net instrument PnLs"});
        Ok(())
    }
}

fn execution_samples(input: &ObservedOrders, samples: &Value, fills: &[Value], cohort: &str, calendar: &[String], normal: metrics::StressRisk) -> Result<Value> {
    type Intent = (String,String,bool);
    let mut filled = BTreeSet::<Intent>::new();
    let mut buys = BTreeMap::<String,usize>::new();
    for fill in fills {
        let q = num(fill,"fill_quantity")?;
        if q==0.0 { continue; }
        let code=text(fill,"ts_code")?;
        filled.insert((text(fill,"trade_date")?.to_owned(),code.to_owned(),q>0.0));
        if q>0.0 { *buys.entry(code.to_owned()).or_default()+=1; }
    }
    let samples = samples.as_array().ok_or_else(bad)?;
    let spread = |values: Vec<Value>| -> Vec<Value> {
        let last=values.len()-1;
        BTreeSet::from([0,last/2,last]).into_iter().map(|i| values[i].clone()).collect()
    };
    let mut expected = vec![];
    if !filled.is_empty() {
        let dates: BTreeSet<_>=filled.iter().map(|(d,_,_)|d).collect();
        expected.push(("miss_rebalances",spread(dates.iter().map(|d| json!(d)).collect())));
        if let Some((code,_))=buys.iter().min_by_key(|(code,count)|(std::cmp::Reverse(*count),*code)) {
            let mut daily=BTreeMap::new();
            for (d,c,b) in &filled { if *b {daily.entry(d).or_insert(c);} }
            expected.push(("miss_buys",spread(daily.into_iter().map(|(d,c)|json!([d,c])).collect())));
            expected.push(("omit_instrument",vec![json!(code)]));
        }
    }
    if expected.len()!=samples.len() { return Err(bad()); }
    let mut checked=Vec::new();
    for ((case,selection),sample) in expected.into_iter().zip(samples) {
        if sample["case"]!=case || sample["selection"]!=json!(selection) { return Err(bad()); }
        let omit=|d:&str,c:&str,b:bool| match case {
            "miss_rebalances"=>selection.iter().any(|v|v==d),
            "miss_buys"=>b && selection.iter().any(|v|v[0]==d && v[1]==c),
            _=>b && selection.iter().any(|v|v==c),
        };
        let suppressed: BTreeSet<Intent>=serde_json::from_value(sample["suppressed"].clone()).map_err(|_|bad())?;
        if suppressed.iter().any(|(d,c,b)|!omit(d,c,*b) || calendar.binary_search(d).is_err()) {return Err(bad());}
        let orders: Vec<StrategyOrder>=serde_json::from_value(sample["orders"].clone()).map_err(|_|bad())?;
        if orders.iter().any(|o|omit(&o.trade_date,&o.ts_code,o.side==crate::strategy_order::OrderSide::Buy)) {return Err(bad());}
        let replay=input.replay_orders_checked(&orders,None,Some(&sample["close_state_sha256"]))?;
        input.audit_orders(&orders,&replay,cohort,None)?;
        let daily=rows(&replay,"daily_equity")?;
        let dates=daily.iter().map(|r|text(r,"trade_date").map(str::to_owned)).collect::<Result<Vec<_>>>()?;
        let returns=daily.iter().map(|r|num(r,"daily_return")).collect::<Result<Vec<_>>>()?;
        if dates!=calendar {return Err(bad());}
        let measured=metrics::stress_risk(&dates,&returns).map_err(|_|bad())?;
        checked.push(json!({"case":case,"selection":selection,"status":"available","metrics":risk(measured),
            "delta":gap(metrics::stress_gaps(&measured,&normal)),"suppressed_intents":suppressed.len(),
            "baseline_fills_with_suppressed_intent":suppressed.intersection(&filled).count()}));
    }
    Ok(json!({"status":if filled.is_empty() {"no_fills"} else {"available"},"normal":risk(normal),"samples":checked}))
}
