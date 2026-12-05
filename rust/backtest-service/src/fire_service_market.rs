//! Historical DailyCarry formation and account input for the approved bank-risk mechanism.
use super::*;
use serde_json::json;

pub(crate) struct FireDailyStream {
    pub targets: Vec<Value>,
    pub receipts: Vec<Value>,
    pub is_base: bool,
}

impl FireDailyStream {
    fn targets(&self) -> Result<Vec<Target>> {
        self.targets
            .iter()
            .map(|row| {
                Ok(Target {
                    formation_date: as_text(&row["formation_date"])?.to_owned(),
                    ts_code: as_text(&row["ts_code"])?.to_owned(),
                    target_weight: row["target_weight"]
                        .as_f64()
                        .ok_or_else(|| invalid("FIRE native formation weight is absent"))?,
                    priority: None,
                })
            })
            .collect()
    }
}

pub(crate) struct FireServiceMarket {
    pub input: Input,
    pub streams: BTreeMap<&'static str, FireDailyStream>,
}

impl FireServiceMarket {
    pub(crate) fn configure(
        &mut self,
        sleeve: &str,
        cost: f64,
        delay: usize,
        withdrawal: bool,
    ) -> Result<()> {
        self.input.targets = self
            .streams
            .get(sleeve)
            .ok_or_else(|| invalid("FIRE role has no computed daily sleeve"))?
            .targets()?;
        self.input.cost_multiple = cost;
        self.input.delay = delay;
        self.input.withdrawal = withdrawal;
        Ok(())
    }
}

pub(crate) fn form_daily_service_market(
    campaign: &Value,
    market_manifest: &[u8],
    base_manifest: &[u8],
    read: &mut impl FnMut(&Value) -> Result<Vec<u8>>,
) -> Result<FireServiceMarket> {
    let binding = &campaign["delivery_contract"];
    let provider = &binding["base_provider"];
    let config = &provider["config"];
    if config["source_identity"] != FIRE_SOURCE || config["strategy_id"] != FIRE_STRATEGY {
        return Err(invalid("FIRE market source differs from campaign"));
    }
    let manifest = fire_manifest(market_manifest, as_text(&config["source_identity"])?)?;
    let mut member = |name: &str| -> Result<Vec<u8>> {
        let reference = &manifest["entries"][name];
        let raw = read(reference)?;
        hash_ref(reference, &raw, name)?;
        Ok(raw)
    };
    let market = fire_market(&member("market.json")?, &member("quotes.npz")?)?;
    let calendar = array(&binding["sessions"])?;
    let start = day(calendar
        .first()
        .ok_or_else(|| invalid("FIRE campaign has no sessions"))?)?
    .to_string();
    let end = day(calendar.last().unwrap())?.to_string();
    let first = market
        .sessions
        .binary_search(&start)
        .map_err(|_| invalid("FIRE opening session is absent"))?;
    let last = market
        .sessions
        .binary_search(&end)
        .map_err(|_| invalid("FIRE closing session is absent"))?;
    if first < 2
        || first >= last
        || market.sessions[first..=last]
            .iter()
            .map(String::as_str)
            .ne(calendar.iter().map(|row| row.as_str().unwrap_or("")))
    {
        return Err(invalid("FIRE funded market calendar differs"));
    }
    let lower = &market.sessions[first - 2];
    let prior = &market.sessions[first - 1];
    let exchange = fire_native197::exchange(config, read, Exchange::Fire601989Floor)?;
    let base = form_deployed_fire(base_manifest, parse_date(&end)?, &mut *read)?;
    let inverse = fire_inverse_risk::form_inverse_risk_on_market(&base, &market, &start, &end, 2)?;
    let accepted = |rows: Vec<Value>| {
        rows.into_iter()
            .filter(|row| {
                row["formation_date"]
                    .as_str()
                    .is_some_and(|day| day >= lower.as_str() && day < end.as_str())
            })
            .collect::<Vec<_>>()
    };
    let values = |raw: std::result::Result<Value, serde_json::Error>| -> Result<Vec<Value>> {
        match raw.map_err(|error| invalid(error.to_string()))? {
            Value::Array(rows) => Ok(accepted(rows)),
            _ => Err(invalid("FIRE formation cannot be projected as rows")),
        }
    };
    let mut streams = BTreeMap::from([(
        "deployed",
        FireDailyStream {
            targets: values(serde_json::to_value(base.targets))?,
            receipts: values(serde_json::to_value(base.receipts))?,
            is_base: true,
        },
    )]);
    for role in ["candidate", "control", "reverse"] {
        streams.insert(
            role,
            FireDailyStream {
                targets: values(serde_json::to_value(&inverse.targets[role]))?,
                receipts: values(serde_json::to_value(&inverse.receipts[role]))?,
                is_base: false,
            },
        );
    }
    let dates = |stream: &FireDailyStream| -> Result<BTreeSet<String>> {
        stream
            .receipts
            .iter()
            .map(|row| day(&row["formation_date"]).map(|value| value.to_string()))
            .collect()
    };
    let expected = dates(&streams["deployed"])?;
    if !expected.contains(lower) || !expected.contains(prior) {
        return Err(invalid(
            "FIRE initial carry or two-session prefix is absent",
        ));
    }
    for stream in streams.values() {
        let actual = dates(stream)?;
        let target_dates = stream
            .targets
            .iter()
            .map(|row| day(&row["formation_date"]).map(|value| value.to_string()))
            .collect::<Result<BTreeSet<_>>>()?;
        if actual != expected || target_dates != actual {
            return Err(invalid(
                "FIRE native signal receipt and dated targets differ",
            ));
        }
    }
    let input = market.account(
        streams["candidate"].targets()?,
        AccountTerms {
            start,
            end,
            capital: 1_000_000.0,
            cost: 1.0,
            delay: 1,
            policy: Policy::DailyCarry,
            withdrawal: false,
            mixed: false,
            exchange: Some(exchange),
            live_cost: false,
        },
    )?;
    Ok(FireServiceMarket { input, streams })
}
