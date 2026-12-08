//! Local, line-delimited adapter for explicit orders formed from account state.
use crate::{
    error::{Error, Result},
    stock_cash_account::{self, Book, Input, OpeningState, ReplayError},
    wire,
};
use serde::Serialize;
use std::{
    fs,
    io::{self, BufRead, BufWriter, Write},
    path::Path,
};

#[derive(Serialize)]
#[serde(tag = "type", rename_all = "snake_case")]
enum Event<'a> {
    Opening {
        state: &'a OpeningState<'a>,
    },
    Completed {
        input_sha256: &'a str,
        book: &'a Book<'a>,
    },
}

fn send(output: &mut impl Write, event: Event<'_>) -> std::result::Result<(), ReplayError> {
    serde_json::to_writer(&mut *output, &event)
        .map_err(|error| stock_cash_account::invalid(format!("Writing order output: {error}")))?;
    output
        .write_all(b"\n")
        .and_then(|()| output.flush())
        .map_err(|error| stock_cash_account::invalid(format!("Flushing order output: {error}")))
}

fn exchange(
    input: &Input,
    digest: &str,
    mut responses: impl BufRead,
    mut output: impl Write,
) -> std::result::Result<(), ReplayError> {
    let mut line = String::new();
    let book = stock_cash_account::replay_order_days(input, |state| {
        send(&mut output, Event::Opening { state })?;
        line.clear();
        if responses.read_line(&mut line).map_err(|error| {
            stock_cash_account::invalid(format!("Reading order response: {error}"))
        })? == 0
        {
            return Err(stock_cash_account::invalid(
                "Order stream ended before the account completed",
            ));
        }
        let value = wire::parse(line.as_bytes()).map_err(|error| {
            stock_cash_account::invalid(format!("Invalid order response: {error}"))
        })?;
        serde_json::from_value(value)
            .map_err(|error| stock_cash_account::invalid(format!("Invalid order batch: {error}")))
    })?;
    send(
        &mut output,
        Event::Completed {
            input_sha256: digest,
            book: &book,
        },
    )
}

fn decode_input(raw: &[u8]) -> Result<Input> {
    let canonical = wire::canonical(&wire::parse(raw)?)?;
    serde_json::from_value(wire::parse(canonical.as_bytes())?)
        .map_err(|_| Error::bad("invalid_order_days_input"))
}

pub(crate) fn run(input: &Path, digest: &str) -> Result<()> {
    let raw = fs::read(input).map_err(|_| Error::bad("order_days_input_unavailable"))?;
    if wire::sha256(&raw) != digest {
        return Err(Error::bad("order_days_input_sha256_differs"));
    }
    let value = wire::parse(&raw)?;
    if value.get("schema").is_some() {
        let normalized = wire::parse(wire::canonical(&value)?.as_bytes())?;
        if let crate::worker_orders::OrderInput::Etf(input, false) = crate::worker_orders::decode_input(&normalized)? {
            return exchange_etf(&input, digest, io::stdin().lock(), BufWriter::new(io::stdout().lock()));
        }
        return Err(Error::bad("invalid_order_days_input"));
    }
    let input = decode_input(&raw)?;
    exchange(
        &input,
        digest,
        io::stdin().lock(),
        BufWriter::new(io::stdout().lock()),
    )
    .map_err(|error| {
        eprintln!("{error}");
        Error::bad("order_days_replay_failed")
    })
}

fn exchange_etf(input: &crate::etf_account::Input, digest: &str, mut responses: impl BufRead, mut output: impl Write) -> Result<()> {
    fn send(output: &mut impl Write, frame: &impl Serialize) -> Result<()> {
        serde_json::to_writer(&mut *output, frame).map_err(|_| Error::bad("order_days_output_failed"))?;
        output.write_all(b"\n").and_then(|()| output.flush()).map_err(|_| Error::bad("order_days_output_failed"))
    }
    let mut line = String::new();
    let book = crate::etf_account::replay_order_days(input, &mut |state| {
        use crate::etf_account::invalid;
        send(&mut output, &serde_json::json!({"type":"opening","state":state}))
            .map_err(|error| invalid(error.to_string()))?;
        line.clear();
        if responses.read_line(&mut line).map_err(|error| invalid(error.to_string()))? == 0 {
            return Err(invalid("Order stream ended before the ETF account completed"));
        }
        let value = wire::parse(line.as_bytes()).map_err(|error| invalid(error.to_string()))?;
        serde_json::from_value(value).map_err(|error| invalid(error.to_string()))
    }).map_err(|error| {
        eprintln!("{error}");
        Error::bad("order_days_replay_failed")
    })?;
    send(&mut output, &serde_json::json!({"type":"completed","input_sha256":digest,"book":book}))
}

pub(crate) fn run_trend(input: &Path, digest: &str) -> Result<()> {
    let raw = fs::read(input).map_err(|_| Error::bad("trend_replay_input_unavailable"))?;
    let mut responses = io::stdin().lock();
    let mut output = BufWriter::new(io::stdout().lock());
    let input = crate::trend_replay::decode_observed(&raw, digest)?;
    exchange_trend(&input, digest, &mut responses, &mut output, false)
}

pub(crate) fn run_trend_batch(directory: &Path) -> Result<()> {
    let mut responses = io::stdin().lock();
    let mut output = BufWriter::new(io::stdout().lock());
    let mut markets = crate::trend_replay::MarketCache::default();
    let mut grid_cache = None;
    let mut line = String::new();
    loop {
        line.clear();
        if responses.read_line(&mut line).map_err(|_| Error::bad("trend_day_input_failed"))? == 0 { return Ok(()); }
        let job = wire::parse(line.as_bytes())?;
        let name = wire::text(&job, "file");
        let digest = wire::text(&job, "sha256");
        let grid = job.get("grid");
        let fields_ok = if grid.is_some() {wire::fields(&job, &["file", "sha256", "grid"])}
            else {wire::fields(&job, &["file", "sha256"])};
        if !fields_ok || !wire::token(name) || !wire::digest(digest) {
            return Err(Error::bad("invalid_trend_batch_binding"));
        }
        let raw = fs::read(directory.join(name)).map_err(|_| Error::bad("trend_replay_input_unavailable"))?;
        if wire::sha256(&raw) != digest { return Err(Error::bad("trend_replay_input_digest_differs")); }
        let binding = wire::parse(&raw)?;
        let account = markets.bind(&binding, |r| fs::read(directory.join(wire::text(r, "sha256")))
            .map_err(|_| Error::bad("trend_replay_market_unavailable")))?;
        if let Some(grid) = grid {
            let key = grid.as_str().filter(|s| wire::digest(s)).ok_or_else(|| Error::bad("invalid_trend_grid"))?;
            if grid_cache.as_ref().is_none_or(|(previous, _)| previous != key) {
                let bytes = fs::read(directory.join(key)).map_err(|_| Error::bad("trend_grid_unavailable"))?;
                if wire::sha256(&bytes) != key { return Err(Error::bad("trend_grid_digest_differs")); }
                grid_cache = Some((key.to_owned(),serde_json::from_slice(&bytes).map_err(|_| Error::bad("invalid_trend_grid"))?));
            }
            let mut frame = account.form_grid(&grid_cache.as_ref().unwrap().1)?;
            frame["input_sha256"] = serde_json::json!(digest);
            frame["grid"] = serde_json::json!(key);
            serde_json::to_writer(&mut output,&frame).map_err(|_| Error::bad("trend_day_output_failed"))?;
            writeln!(output).and_then(|_|output.flush()).map_err(|_| Error::bad("trend_day_output_failed"))?;
        } else {
            exchange_trend(&account, digest, &mut responses, &mut output, true)?;
        }
    }
}

fn exchange_trend(input: &crate::trend_replay::ObservedOrders, digest: &str, responses: &mut impl BufRead,
    output: &mut impl Write, fills_only: bool) -> Result<()> {
    let mut send = |frame: serde_json::Value| -> Result<()> {
        let bytes = wire::canonical(&frame)?;
        writeln!(output, "{bytes}").and_then(|()| output.flush())
            .map_err(|_| Error::bad("trend_day_output_failed"))
    };
    let mut line = String::new();
    let mut decide = |portfolio: &serde_json::Value| {
        send(serde_json::json!({"type":"close","portfolio":portfolio}))?;
        line.clear();
        if responses.read_line(&mut line).map_err(|_| Error::bad("trend_day_input_failed"))? == 0 {
            return Err(Error::bad("trend_day_missing_decision"));
        }
        let response = wire::parse(line.as_bytes())?;
        if !wire::fields(&response, &["decision", "target_order"]) {
            return Err(Error::bad("trend_day_invalid_decision"));
        }
        Ok(response)
    };
    let book = if fills_only { input.observe_fills(&mut decide)? } else { input.observe(&mut decide)? };
    send(serde_json::json!({"type":"completed","input_sha256":digest,"book":book}))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        stock_cash_account::StrategyOrder,
        stock_cash_ledger_audit::{self, TableRef},
        stock_cash_tables, worker_fixture,
    };
    use serde_json::{json, Value};
    use std::{collections::BTreeMap, io::Cursor};

    fn input() -> Value {
        wire::parse(include_bytes!("../examples/order-input.json")).unwrap()
    }

    fn order(date: &str, side: &str, quantity: i64) -> Value {
        json!({
            "trade_date": date,
            "ts_code": "600000.SH",
            "side": side,
            "quantity": quantity,
            "price": {"rule":"market_open"}
        })
    }

    fn messages(
        market: Value,
        batches: &[Value],
    ) -> (std::result::Result<(), ReplayError>, Vec<Value>) {
        let account: Input = serde_json::from_value(market).unwrap();
        let responses = batches
            .iter()
            .map(|batch| format!("{batch}\n"))
            .collect::<String>();
        let mut output = Vec::new();
        let result = exchange(
            &account,
            &"a".repeat(64),
            Cursor::new(responses),
            &mut output,
        );
        let frames = output
            .split(|&byte| byte == b'\n')
            .filter(|line| !line.is_empty())
            .map(|line| wire::parse(line).unwrap())
            .collect();
        (result, frames)
    }

    fn audit_book(market: Value, order: Value, actual: &Value) {
        let account: Input = serde_json::from_value(market).unwrap();
        let orders: Vec<StrategyOrder> = serde_json::from_value(json!([order])).unwrap();
        let book = stock_cash_account::replay_orders(&account, &orders).unwrap();
        assert_eq!(*actual, serde_json::to_value(&book).unwrap());
        let root = worker_fixture::create("order-days-corporate-action");
        let tables = stock_cash_tables::encode_book(&book, false).unwrap();
        let refs = tables
            .iter()
            .map(|(name, bytes)| {
                fs::write(root.join(format!("{name}.parquet")), bytes).unwrap();
                (
                    name.to_string(),
                    TableRef {
                        sha256: wire::sha256(bytes),
                        bytes: bytes.len() as u64,
                    },
                )
            })
            .collect::<BTreeMap<_, _>>();
        let audit = stock_cash_ledger_audit::audit_orders(&account, &orders, &root, &refs);
        worker_fixture::cleanup(&root, "order-days-corporate-action");
        audit.unwrap();
    }

    #[test]
    fn local_input_uses_the_same_decimal_as_the_service() {
        let raw = include_str!("../examples/order-input.json").replace(
            "\"actions\": []",
            r#""actions":[{"event_id":"test","ts_code":"600000.SH","record_date":"2024-01-02",
                "ex_date":"2024-01-03","pay_date":"2024-01-04","pay_session":"2024-01-04",
                "cash_per_share":0.100049999999999999,"share_ratio":0,"taxable_bonus_per_share":0}]"#,
        );
        let local = decode_input(raw.as_bytes()).unwrap();
        let forwarded = raw.replace("0.100049999999999999", "0.10005");
        let service: Input =
            serde_json::from_value(wire::parse(forwarded.as_bytes()).unwrap()).unwrap();
        assert_eq!(local.actions[0].cash_per_share.to_string(), "0.10005");
        assert_eq!(
            local.actions[0].cash_per_share,
            service.actions[0].cash_per_share
        );
    }

    #[test]
    fn exchange_opening_shows_locked_rights_before_reading_the_close() {
        let mut market = input();
        market["sessions"] = json!(["2025-09-04", "2025-09-05", "2025-09-08", "2025-09-16"]);
        market["start"] = json!("2025-09-04");
        market["end"] = json!("2025-09-16");
        market["codes"] = json!(["601989.SH", "600150.SH"]);
        market["stocks"] = market["codes"].clone();
        market["share_exchange"] = json!("fire_601989_floor");
        let quote = market["quotes"][0][0].clone();
        market["quotes"] = json!(vec![vec![quote.clone(), quote]; 4]);
        market["quotes"][3][1]["close"] = json!(10.5);
        let mut buy = order("2025-09-04", "buy", 100);
        buy["ts_code"] = json!("601989.SH");
        let batches = [json!([buy]), json!([]), json!([]), json!([])];
        let (result, frames) = messages(market.clone(), &batches);
        result.unwrap();
        let rights =
            json!([{"ts_code":"RIGHTS:601989_20250904","quantity":13,"sellable_quantity":0}]);
        assert_eq!(frames[1]["state"]["holdings"], rights);
        assert_eq!(frames[2]["state"]["holdings"], rights);
        assert_eq!(
            frames[3]["state"]["holdings"],
            json!([{
                "ts_code":"600150.SH","quantity":13,"sellable_quantity":13
            }])
        );
        let book = &frames[4]["book"];
        let positions = book["positions"].as_array().unwrap();
        for (day, symbol, transfer) in [
            ("2025-09-05", "601989.SH", -130.0),
            ("2025-09-05", "RIGHTS:601989_20250904", 130.0),
            ("2025-09-16", "RIGHTS:601989_20250904", -136.5),
            ("2025-09-16", "600150.SH", 136.5),
        ] {
            let row = positions
                .iter()
                .find(|row| row["trade_date"] == day && row["ts_code"] == symbol)
                .unwrap();
            assert_eq!(row["noncash_transfer_cny"], transfer);
        }
        audit_book(market.clone(), buy, book);

        market["quotes"][1][1]["close"] = Value::Null;
        let (result, incomplete) = messages(market, &batches);
        assert!(result
            .unwrap_err()
            .to_string()
            .contains("Missing raw successor exchange close"));
        assert_eq!(incomplete, frames[..2]);
    }

    #[test]
    fn unaudited_exchange_is_rejected_before_explicit_orders() {
        for declaration in [
            "fire_002013_floor",
            "fire_002013_ceil",
            "stock_601989_floor",
            "stock_601989_ceil",
        ] {
            let mut market = input();
            market["share_exchange"] = json!(declaration);
            let account: Input = serde_json::from_value(market.clone()).unwrap();
            let error = stock_cash_account::validate_orders(&account, &[]).unwrap_err();
            assert!(error
                .to_string()
                .contains("independently audited exchange contract"));
            let (result, frames) = messages(market, &[]);
            assert_eq!(result.unwrap_err().to_string(), error.to_string());
            assert!(frames.is_empty());
        }
    }

    #[test]
    fn exchange_securities_must_both_be_classified_as_stocks() {
        let mut market = input();
        market["codes"] = json!(["601989.SH", "600150.SH"]);
        market["stocks"] = json!(["601989.SH"]);
        market["share_exchange"] = json!("fire_601989_floor");
        let quote = market["quotes"][0][0].clone();
        market["quotes"] = json!(vec![vec![quote.clone(), quote]; 3]);
        let account: Input = serde_json::from_value(market.clone()).unwrap();
        let error = stock_cash_account::validate_orders(&account, &[]).unwrap_err();
        assert!(error
            .to_string()
            .contains("both exchange securities to be classified as stocks"));
        let (result, frames) = messages(market, &[]);
        assert_eq!(result.unwrap_err().to_string(), error.to_string());
        assert!(frames.is_empty());
    }

    #[test]
    fn exchange_rights_cannot_appear_in_tradable_symbols() {
        let mut market = input();
        market["codes"] = json!(["601989.SH", "600150.SH", "RIGHTS:601989_20250904"]);
        market["stocks"] = json!(["601989.SH", "600150.SH"]);
        market["share_exchange"] = json!("fire_601989_floor");
        let quote = market["quotes"][0][0].clone();
        market["quotes"] = json!(vec![vec![quote; 3]; 3]);
        let account: Input = serde_json::from_value(market.clone()).unwrap();
        let error = stock_cash_account::validate_orders(&account, &[]).unwrap_err();
        assert!(error
            .to_string()
            .contains("rights cannot also be declared as a tradable security"));
        let (result, frames) = messages(market, &[]);
        assert_eq!(result.unwrap_err().to_string(), error.to_string());
        assert!(frames.is_empty());
    }

    #[test]
    fn exchange_capture_on_last_session_records_unknown_availability() {
        let mut market = input();
        market["sessions"] = json!(["2025-09-04"]);
        market["start"] = json!("2025-09-04");
        market["end"] = json!("2025-09-04");
        market["codes"] = json!(["601989.SH", "600150.SH"]);
        market["stocks"] = market["codes"].clone();
        market["share_exchange"] = json!("fire_601989_floor");
        let quote = market["quotes"][0][0].clone();
        market["quotes"] = json!([[quote, quote]]);
        let mut buy = order("2025-09-04", "buy", 100);
        buy["ts_code"] = json!("601989.SH");
        let (result, frames) = messages(market.clone(), &[json!([buy])]);
        result.unwrap();
        let book = &frames[1]["book"];
        let capture = &book["share_exchange_ledger"][0];
        assert_eq!(capture["phase"], "capture");
        assert_eq!(capture["original_available"], Value::Null);
        assert_eq!(capture["released_available"], "2025-09-16");
        audit_book(market, buy, book);
    }

    #[test]
    fn reverse_split_opening_shows_new_quantity_before_validating_the_close() {
        let mut market = input();
        market["codes"] = json!(["510880.SH"]);
        market["stocks"] = json!([]);
        market["dividend_income"] = json!(true);
        market["quotes"][1][0]["close"] = json!(20.0);
        market["actions"] = json!([{
            "event_id":"synthetic-reverse-split",
            "ts_code":"510880.SH",
            "record_date":"2024-01-02",
            "ex_date":"2024-01-03",
            "cash_per_share":0,
            "share_ratio":0,
            "taxable_bonus_per_share":0,
            "source_ref":"https://example.invalid/synthetic-split",
            "action_type":"etf_reverse_split",
            "conversion_ratio":"0.5",
            "conversion_rounding":"ceil_funded_by_manager",
            "source_sha256":"a".repeat(64),
            "conversion_confirmation_sha256":"b".repeat(64)
        }]);
        let mut buy = order("2024-01-02", "buy", 100);
        buy["ts_code"] = json!("510880.SH");
        let batches = [json!([buy]), json!([]), json!([])];
        let (result, frames) = messages(market.clone(), &batches);
        result.unwrap();
        assert_eq!(
            frames[1]["state"]["holdings"],
            json!([{
                "ts_code":"510880.SH","quantity":50,"sellable_quantity":50
            }])
        );
        audit_book(market.clone(), buy, &frames[3]["book"]);

        market["quotes"][1][0]["close"] = Value::Null;
        let (result, incomplete) = messages(market, &batches);
        assert!(result
            .unwrap_err()
            .to_string()
            .contains("requires a raw effect-session close"));
        assert_eq!(incomplete, frames[..2]);
    }

    #[test]
    fn daily_orders_match_frozen_book_and_show_opening_inventory() {
        let mut market = input();
        market["actions"] = json!([{
            "event_id":"synthetic-split-and-dividend",
            "ts_code":"600000.SH",
            "record_date":"2024-01-02",
            "ex_date":"2024-01-03",
            "pay_date":"2024-01-04",
            "pay_session":"2024-01-04",
            "share_available_date":"2024-01-04",
            "cash_per_share":1,
            "share_ratio":1.0,
            "taxable_bonus_per_share":0
        }]);
        let input: Input = serde_json::from_value(market).unwrap();
        let batches = [
            vec![
                order("2024-01-02", "buy", 100),
                order("2024-01-02", "sell", 100),
            ],
            vec![order("2024-01-03", "sell", 100)],
            vec![],
        ];
        let frozen: Vec<stock_cash_account::StrategyOrder> =
            serde_json::from_value(json!(batches.iter().flatten().collect::<Vec<_>>())).unwrap();
        let expected =
            serde_json::to_value(stock_cash_account::replay_orders(&input, &frozen).unwrap())
                .unwrap();
        let responses = batches
            .iter()
            .map(|batch| format!("{}\n", json!(batch)))
            .collect::<String>();
        let digest = "a".repeat(64);
        let mut output = Vec::new();
        exchange(&input, &digest, Cursor::new(responses), &mut output).unwrap();
        let frames = output
            .split(|&byte| byte == b'\n')
            .filter(|line| !line.is_empty())
            .map(|line| wire::parse(line).unwrap())
            .collect::<Vec<_>>();
        assert_eq!(frames.len(), 4);
        assert_eq!(
            frames[0],
            json!({"type":"opening","state":{
                "trade_date":"2024-01-02","cash_cny":10000.0,"available_cash_cny":10000.0,
                "receivable_cny":0.0,"dividend_tax_payable_cny":0.0,"holdings":[],
                "prior_close_equity":null,"prior_orders":[]
            }})
        );
        let ex_open = &frames[1]["state"];
        assert_eq!(ex_open["trade_date"], "2024-01-03");
        assert_eq!(
            ex_open["holdings"],
            json!([{
                "ts_code":"600000.SH","quantity":200,"sellable_quantity":100
            }])
        );
        assert_eq!(ex_open["prior_orders"][0]["fill_quantity"], 100);
        assert_eq!(ex_open["prior_orders"][1]["fill_quantity"], 0);
        assert_eq!(ex_open["prior_orders"][1]["status"], "lot_cash_or_t1");
        assert_eq!(ex_open["prior_close_equity"], expected["daily_equity"][0]);
        assert_eq!(ex_open["cash_cny"], expected["daily_equity"][0]["cash_cny"]);
        assert_eq!(ex_open["available_cash_cny"], ex_open["cash_cny"]);
        assert_eq!(ex_open["receivable_cny"], 100.0);
        let listing_open = &frames[2]["state"];
        assert_eq!(listing_open["trade_date"], "2024-01-04");
        assert_eq!(
            listing_open["holdings"],
            json!([{
                "ts_code":"600000.SH","quantity":100,"sellable_quantity":100
            }])
        );
        assert_eq!(listing_open["receivable_cny"], 100.0);
        assert_eq!(
            frames[3],
            json!({"type":"completed","input_sha256":digest,"book":expected})
        );
        assert_eq!(frames[3]["book"]["daily_equity"][2]["receivable_cny"], 0.0);
    }

    #[test]
    fn wrong_session_and_early_eof_cannot_complete_the_stream() {
        let input: Input = serde_json::from_value(input()).unwrap();
        let wrong_day = json!([order("2024-01-03", "buy", 100)]).to_string();
        for (responses, expected) in [
            (wrong_day.as_str(), "Expected orders for 2024-01-02"),
            ("[]\n", "Order stream ended before the account completed"),
        ] {
            let mut output = Vec::new();
            let error =
                exchange(&input, &"a".repeat(64), Cursor::new(responses), &mut output).unwrap_err();
            assert!(error.to_string().contains(expected), "{error}");
            assert!(!String::from_utf8(output).unwrap().contains("\"completed\""));
        }
    }
}
