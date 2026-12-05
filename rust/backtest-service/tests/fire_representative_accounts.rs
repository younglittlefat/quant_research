//! Representative historical engineering comparisons against authenticated originals.
#![cfg(windows)]

#[path = "../src/dividend_definition.rs"]
mod dividend_definition;
#[path = "../src/parquet_output.rs"]
mod parquet_output;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"]
mod stock_cash_account;
#[path = "../src/stock_cash_ledger_audit.rs"]
mod stock_cash_ledger_audit;
#[path = "../src/stock_cash_market.rs"]
mod stock_cash_market;
#[path = "../src/stock_cash_tables.rs"]
mod stock_cash_tables;
#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;

use chrono::NaiveDate;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs,
    path::{Path, PathBuf},
    time::Instant,
};
use stock_cash_ledger_audit::TableRef;

fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn check(reference: &Value) -> Vec<u8> {
    let bytes = fs::read(reference["path"].as_str().unwrap()).unwrap();
    assert_eq!(reference["bytes"], bytes.len());
    assert_eq!(reference["sha256"], digest(&bytes));
    bytes
}

fn data(reference: &Value) -> Value {
    serde_json::from_slice(&check(reference)).unwrap()
}

fn path_env(name: &str) -> PathBuf {
    PathBuf::from(std::env::var_os(name).unwrap())
}

use stock_cash_account::Input;
use stock_cash_market::{
    Fire49Input, FireAmountInputs, FireNative197FormationInput as Source, FireSpecialComparison,
};

struct References<'a> {
    manifest: &'a [u8],
    market: &'a [u8],
    quotes: &'a [u8],
    lookup: &'a Value,
}

impl References<'_> {
    fn read(&self, reference: &Value) -> Result<Vec<u8>, stock_cash_market::MarketError> {
        Ok(check(&self.lookup[reference["sha256"].as_str().unwrap()]))
    }
}

fn prepare(case: &Value, refs: &References<'_>, shared: &Value) -> Input {
    let plan = data(&case["service_plan"]);
    let requested = &case["account"];
    let role = requested["role"].as_str().unwrap();
    let scenario = requested["scenario"].as_str().unwrap();
    let basis = case["basis"].as_str().unwrap();
    if matches!(
        basis,
        "rust_original_daily_inverse_risk" | "signed_target_witness"
    ) {
        let signed = check(&case["old_evidence"]["frozen_targets.parquet"]);
        let native = (basis == "rust_original_daily_inverse_risk").then(|| {
            let formation = &shared["daily"];
            let end = formation["end"].as_str().unwrap();
            let base = stock_cash_market::form_deployed_fire(
                &check(&formation["base"]),
                NaiveDate::parse_from_str(end, "%Y-%m-%d").unwrap(),
                |reference| Ok(check(reference)),
            )
            .unwrap();
            stock_cash_market::form_fire_inverse_risk(
                &base,
                refs.manifest,
                refs.market,
                refs.quotes,
                formation["source_identity"].as_str().unwrap(),
                formation["start"].as_str().unwrap(),
                end,
                2,
            )
            .unwrap()
        });
        return stock_cash_market::load_fire_special_comparison(
            &plan,
            FireSpecialComparison {
                campaign: &check(&case["campaign"]),
                market_manifest: refs.manifest,
                market: refs.market,
                quotes: refs.quotes,
                account_manifest: &check(&case["old_evidence"]["manifest.json"]),
            },
            &signed,
            native,
            |reference| refs.read(reference),
        )
        .unwrap();
    }
    let market = stock_cash_market::load_fire_native197_market(
        &plan,
        refs.manifest,
        refs.market,
        refs.quotes,
        |reference| refs.read(reference),
    )
    .unwrap();
    assert_eq!(case["item"], market.item());
    let spec = data(&case["formation"]);
    let calendar = |v: &Value| -> Vec<NaiveDate> {
        v.as_array()
            .unwrap()
            .iter()
            .map(|day| NaiveDate::parse_from_str(day.as_str().unwrap(), "%Y-%m-%d").unwrap())
            .collect()
    };
    let events = check(&spec["events"]);
    match basis {
        "rust_original_monthly_cash" => {
            let tables = [
                "balance_detail",
                "income_detail",
                "income",
                "cashflow",
                "indicator",
                "eps_supplement",
            ]
            .map(|name| check(&spec["source"]["projected"][name]));
            market
                .form_account(
                    role,
                    scenario,
                    Source::MonthlyCash {
                        annual: Fire49Input {
                            formation_calendar: &calendar(&data(&spec["calendar"])["calendar"]),
                            disclosure_calendar: &calendar(&data(&spec["disclosure_calendar"])),
                            financial: std::array::from_fn(|i| tables[i].as_slice()),
                            formation_features: &check(
                                &spec["source"]["projected"]["formation_features"],
                            ),
                        },
                        actions: &events,
                    },
                )
                .unwrap()
        }
        "rust_original_complete_annual_cash" => market
            .form_account(
                role,
                scenario,
                Source::CompleteAnnualCash {
                    features: &check(&spec["features"]),
                    actions: &events,
                },
            )
            .unwrap(),
        "rust_original_seasonal_budget" => market
            .form_account(
                role,
                scenario,
                Source::SeasonalBudget {
                    features: &check(&spec["features"]),
                    actions: &events,
                    prices: &check(&spec["prices"]),
                    calendar: &calendar(&data(&spec["market_calendar"])),
                },
            )
            .unwrap(),
        "rust_original_turnover" => {
            let data = FireAmountInputs::new(
                &check(&spec["features"]),
                &events,
                &check(&spec["prices"]),
                calendar(&data(&spec["market_calendar"])),
            )
            .unwrap();
            market
                .form_account(role, scenario, Source::Turnover(&data))
                .unwrap()
        }
        _ => panic!("unknown test formation source basis"),
    }
}

fn specification() -> (String, Value) {
    let raw = fs::read(path_env("QR_FIRE_REPRESENTATIVE_SPEC")).unwrap();
    let spec_sha = digest(&raw);
    assert_eq!(
        spec_sha,
        std::env::var("QR_FIRE_REPRESENTATIVE_SPEC_SHA").unwrap()
    );
    let specification: Value = serde_json::from_slice(&raw).unwrap();
    assert_eq!(
        specification["schema"],
        "qr-fire-representative-accounts-freeze-v1"
    );
    (spec_sha, specification)
}

fn prepare_matrix(specification: &Value, cases: &[&Value]) -> Vec<Input> {
    let shared = &specification["shared"];
    let refs = References {
        manifest: &check(&shared["market_manifest"]),
        market: &check(&shared["market"]),
        quotes: &check(&shared["quotes"]),
        lookup: &shared["by_sha"],
    };
    let mut inputs = Vec::with_capacity(cases.len());
    for case in cases {
        let start = Instant::now();
        let input = prepare(case, &refs, shared);
        println!(
            "{} {} targets={} prepared_seconds={:.3}",
            case["item"],
            case["basis"],
            input.targets.len(),
            start.elapsed().as_secs_f64()
        );
        inputs.push(input);
    }
    inputs
}

#[test]
#[ignore = "requires frozen real inputs, forms targets only and does not fund"]
fn prepares_seven_representative_fire_inputs() {
    let (_, spec) = specification();
    let only = std::env::var("QR_FIRE_REPRESENTATIVE_PREPARE_ONLY").ok();
    let cases: Vec<_> = spec["cases"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|case| only.as_deref().is_none_or(|item| case["item"] == item))
        .collect();
    assert_eq!(cases.len(), if only.is_some() { 1 } else { 7 });
    let inputs = prepare_matrix(&spec, &cases);
    for (case, input) in cases.into_iter().zip(&inputs) {
        assert_eq!(
            input.targets.len(),
            case["expected_target_rows"].as_u64().unwrap() as usize
        );
    }
}

#[test]
#[ignore = "funds seven separately frozen historical representative accounts; coordinate one execution"]
fn funds_seven_representative_fire_accounts() {
    let clock = Instant::now();
    let archive_scope = Path::new(
        r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205",
    )
    .canonicalize()
    .unwrap();
    let out = path_env("QR_FIRE_REPRESENTATIVE_OUTPUT")
        .canonicalize()
        .unwrap();
    assert_eq!(out.parent(), Some(archive_scope.as_path()));
    assert_eq!(out.read_dir().unwrap().count(), 0);
    let (spec_sha, spec) = specification();
    let cases: Vec<_> = spec["cases"].as_array().unwrap().iter().collect();
    let inputs = prepare_matrix(&spec, &cases);
    let mut audit_statuses = BTreeMap::new();
    for (case, input) in cases.into_iter().zip(inputs) {
        let item = case["item"].as_str().unwrap();
        assert!(item
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'-'));
        let destination = out.join(item);
        fs::create_dir(&destination).unwrap();
        let run = Instant::now();
        let book =
            stock_cash_account::replay(&input).unwrap_or_else(|error| panic!("{item}: {error}"));
        let replay_seconds = run.elapsed().as_secs_f64();
        let write = Instant::now();
        let tables = stock_cash_tables::encode_book(&book, false).unwrap();
        let mut refs = BTreeMap::new();
        for (name, bytes) in tables {
            fs::write(destination.join(format!("{name}.parquet")), &bytes).unwrap();
            refs.insert(
                name.to_owned(),
                TableRef {
                    sha256: digest(&bytes),
                    bytes: bytes.len() as u64,
                },
            );
        }
        let write_seconds = write.elapsed().as_secs_f64();
        let audit_clock = Instant::now();
        let audit = stock_cash_ledger_audit::audit(&input, &destination, &refs);
        let passed = audit.is_ok();
        let receipt = json!({
            "spec_sha256":spec_sha,"original_run_id":case["original_run_id"],"original_artifact":case["original_artifact"],
            "basis":case["basis"],"account":case["account"],"tables":refs,"formation_rows":input.targets.len(),
            "replay_seconds":replay_seconds,"write_seconds":write_seconds,"audit_seconds":audit_clock.elapsed().as_secs_f64(),
            "audit":match audit {Ok(value)=>json!(value),Err(error)=>json!({"status":"failed","code":error.code,"error":error.detail})}
        });
        fs::write(
            destination.join("receipt.json"),
            serde_json::to_vec_pretty(&receipt).unwrap(),
        )
        .unwrap();
        audit_statuses.insert(item, passed);
        println!(
            "{item} written; independent audit passed={passed}; replay_seconds={replay_seconds:.3}"
        );
    }
    fs::write(out.join("matrix.json"),serde_json::to_vec_pretty(&json!({
        "spec_sha256":spec_sha,"wall_seconds":clock.elapsed().as_secs_f64(),"audits":audit_statuses
    })).unwrap()).unwrap();
    assert!(audit_statuses.values().all(|passed| *passed));
}

mod fire66_order_input {
    use super::*;
    use bytes::Bytes;
    use parquet::{file::reader::{FileReader, SerializedFileReader}, record::Row};
    use stock_cash_account::{Exchange, ExecutionUnits, Policy, StrategyOrder};
    use stock_cash_ledger_audit::Cells;
    use std::{collections::BTreeSet, fs::OpenOptions, io::Write};

    fn intent(input: &Input, raw_orders: &[u8]) -> (Vec<Value>, Vec<Value>) {
        let mut groups = BTreeMap::<_, BTreeMap<_, _>>::new();
        for target in &input.targets {
            groups
                .entry(target.formation_date.as_str())
                .or_default()
                .insert(target.ts_code.as_str(), target.target_weight);
        }
        let reader = SerializedFileReader::new(Bytes::copy_from_slice(raw_orders)).unwrap();
        let mut orders = Vec::new();
        let mut provenance = Vec::new();
        let mut previous = None;
        let mut seen = BTreeSet::new();
        for (source_row, row) in reader.get_row_iter(None).unwrap().enumerate() {
            let row = row.unwrap();
            let trade = row.day("trade_date").unwrap();
            let formation = row.day("formation").unwrap();
            let symbol = row.text("ts_code").unwrap();
            let requested = row.maybe_int("requested_quantity").unwrap();
            let trade_date = trade.to_string();
            let formation_date = formation.to_string();
            let session = input.sessions.binary_search(&trade_date).unwrap();
            assert!((input.start.as_str()..=input.end.as_str()).contains(&trade_date.as_str()));
            assert_eq!(input.sessions[session.checked_sub(input.delay).unwrap()], formation_date);
            assert_eq!(row.text("target_id").unwrap(), format!("{}:{symbol}", trade.format("%Y%m%d")));
            assert!(previous.is_none_or(|day| day <= trade));
            assert!(seen.insert((trade, symbol.to_owned())));
            previous = Some(trade);
            let weight = groups[formation_date.as_str()].get(symbol).copied();
            let mut order_index = None;
            let mut full_exit = false;
            if let Some(quantity) = requested.filter(|quantity| *quantity != 0) {
                order_index = Some(orders.len());
                full_exit = quantity < 0 && weight.unwrap_or(0.0) == 0.0;
                orders.push(json!({
                    "trade_date": trade_date, "ts_code": symbol,
                    "side": if quantity > 0 { "buy" } else { "sell" },
                    "quantity": quantity.checked_abs().unwrap(),
                    "price": {"rule":"market_open"}
                }));
            }
            provenance.push(json!({
                "source_row": source_row, "order_index": order_index,
                "target_id": row.text("target_id").unwrap(), "ts_code": symbol,
                "trade_date": trade_date, "formation_date": formation_date,
                "requested_quantity": requested, "formation_weight": weight,
                "full_exit": full_exit
            }));
        }
        (orders, provenance)
    }

    fn market(input: &Input, provenance: &[Value]) -> Value {
        let ExecutionUnits::AShareBoardV1 = input.execution_units;
        let exchange = match input.share_exchange.unwrap() {
            Exchange::Fire601989Floor => "fire_601989_floor",
            _ => panic!("FIRE66 exchange contract differs"),
        };
        assert!(input.policy == Policy::Formation);
        assert!(!input.withdrawal && !input.dividend_income && input.trailing_yields.is_none());
        let mut symbols = BTreeSet::from(["601989.SH", "600150.SH"]);
        symbols.extend(input.targets.iter().map(|row| row.ts_code.as_str()));
        symbols.extend(provenance.iter().map(|row| row["ts_code"].as_str().unwrap()));
        let index: Vec<_> = input.codes.iter().enumerate().filter_map(|(index, symbol)| {
            symbols.contains(symbol.as_str()).then_some(index)
        }).collect();
        assert_eq!(index.len(), symbols.len());
        let active = |symbol: &str| symbols.contains(symbol);
        let quotes: Vec<Vec<_>> = input.quotes.iter().map(|row| index.iter().map(|&index| {
            let q = row[index];
            json!({"open":q.open, "close":q.close, "pre_close":q.pre_close, "volume":q.volume,
                   "adv20":q.adv20, "up_limit":q.up_limit, "down_limit":q.down_limit})
        }).collect()).collect();
        let actions: Vec<_> = input.actions.iter().filter(|row| active(&row.ts_code)).map(|a| json!({
            "event_id":a.event_id, "ts_code":a.ts_code, "record_date":a.record_date,
            "ex_date":a.ex_date, "pay_date":a.pay_date, "pay_session":a.pay_session,
            "share_available_date":a.share_available_date, "cash_per_share":a.cash_per_share,
            "share_ratio":a.share_ratio, "taxable_bonus_per_share":a.taxable_bonus_per_share,
            "source_ref":a.source_ref, "distribution_type":a.distribution_type, "action_type":a.action_type,
            "conversion_ratio":a.conversion_ratio, "conversion_rounding":a.conversion_rounding,
            "source_sha256":a.source_sha256, "conversion_confirmation_sha256":a.conversion_confirmation_sha256
        })).collect();
        let issues: Vec<_> = input.action_issues.iter().filter(|row| active(&row.ts_code)).map(|a| json!({
            "event_id":a.event_id, "ts_code":a.ts_code, "record_date":a.record_date,
            "ex_date":a.ex_date, "pay_date":a.pay_date, "error":a.error,
            "source_ref":a.source_ref, "exposure_basis":a.exposure_basis
        })).collect();
        // An unfunded, untargeted symbol has no account state. Keep both legs
        // of the verified exchange even when neither received a direct order.
        json!({
            "sessions":input.sessions, "codes":index.iter().map(|&i| &input.codes[i]).collect::<Vec<_>>(),
            "stocks":input.stocks.iter().filter(|s| active(s)).collect::<Vec<_>>(),
            "quotes":quotes, "actions":actions, "action_issues":issues,
            "suspensions":input.suspensions.iter().filter(|(_, s)| active(s)).collect::<Vec<_>>(),
            "delisted":input.delisted.iter().filter(|(s,_)| active(s)).collect::<BTreeMap<_,_>>(),
            "pauses":input.pauses.iter().filter(|(s,_)| active(s)).collect::<BTreeMap<_,_>>(),
            "targets":[], "policy":"formation", "start":input.start, "end":input.end,
            "execution_units":"a_share_board_v1", "initial_cash":input.initial_cash,
            "cost_multiple":input.cost_multiple, "delay":0, "dividend_income":input.dividend_income,
            "withdrawal":input.withdrawal, "slippage_bps":input.slippage_bps,
            "statutory_fixed":input.statutory_fixed, "slot_limit":null,
            "share_exchange":exchange, "trailing_yields":null
        })
    }

    fn original_rows(reference: &Value) -> Vec<Row> {
        let reader = SerializedFileReader::new(Bytes::from(check(reference))).unwrap();
        reader.get_row_iter(None).unwrap().map(Result::unwrap).collect()
    }

    fn verify_projection(case: &Value, explicit: &Input, raw_orders: &[u8]) -> Value {
        let symbols: BTreeSet<_> = explicit.codes.iter().map(String::as_str).collect();
        let old = &case["old_evidence"];
        let original_orders = SerializedFileReader::new(Bytes::copy_from_slice(raw_orders)).unwrap();
        let occupied_slot_blocks = original_orders.get_row_iter(None).unwrap()
            .filter(|row| row.as_ref().unwrap().text("status").unwrap() == "occupied_position_slots")
            .count();
        assert_eq!(occupied_slot_blocks, 0);
        let mut verified_rows = BTreeMap::new();
        for table in ["positions.parquet", "corporate_actions.parquet", "tax_ledger.parquet"] {
            let rows = original_rows(&old[table]);
            assert!(rows.iter().all(|row| symbols.contains(row.text("ts_code").unwrap())), "{table}");
            verified_rows.insert(table, rows.len());
        }
        let exchange = &old["share_exchange_ledger.parquet"];
        let exchange = SerializedFileReader::new(Bytes::from(check(exchange))).unwrap();
        assert_eq!(exchange.metadata().file_metadata().num_rows(), 0);
        let maximum_closed_positions = original_rows(&old["daily_equity.parquet"]).iter()
            .map(|row| row.int("positions").unwrap()).max().unwrap();
        json!({"occupied_slot_blocks":occupied_slot_blocks,
               "max_signed_close_positions":maximum_closed_positions,
               "source_rows_with_symbols_preserved":verified_rows, "exchange_postings":0,
               "scope":"original ledger inventory and branch counts; no new account equivalence"})
    }

    pub(super) fn save(root: &Path, name: &str, raw: &[u8]) -> Value {
        let path = root.join(name);
        let mut file = OpenOptions::new().write(true).create_new(true).open(&path).unwrap();
        file.write_all(raw).unwrap();
        assert_eq!(digest(&fs::read(&path).unwrap()), digest(raw));
        json!({"path":path, "bytes":raw.len(), "sha256":digest(raw)})
    }

    #[test]
    fn fire66_intent_preserves_parquet_order_and_formation() {
        let input: Input = serde_json::from_value(json!({
            "sessions":["2024-01-02","2024-01-03"], "codes":["A","B","C"], "stocks":[],
            "quotes":[], "actions":[], "action_issues":[], "suspensions":[], "delisted":{}, "pauses":{},
            "targets":[{"formation_date":"2024-01-02","ts_code":"A","target_weight":0.2}],
            "policy":"formation", "start":"2024-01-03", "end":"2024-01-03",
            "execution_units":"a_share_board_v1", "initial_cash":1000, "cost_multiple":1,
            "delay":1, "dividend_income":false, "withdrawal":false
        })).unwrap();
        use stock_cash_tables::Kind::{Date, Float, Integer, Text};
        let rows: Vec<_> = [("B", Some(-200), -150), ("A", Some(100), 0), ("C", None, 0)]
            .into_iter().map(|(symbol, requested, fill)| json!({
                "target_id":format!("20240103:{symbol}"), "trade_date":"2024-01-03",
                "formation":"2024-01-02", "ts_code":symbol, "requested_quantity":requested,
                "fill_quantity":fill, "status":"deliberately_unused"
            })).collect();
        let raw = stock_cash_tables::encode_table("orders", &rows, &[
            ("target_id",Text), ("trade_date",Date), ("formation",Date), ("ts_code",Text),
            ("requested_quantity",Float), ("fill_quantity",Integer), ("status",Text),
        ]).unwrap();
        let (orders, provenance) = intent(&input, &raw);
        assert_eq!(orders[0]["ts_code"], "B");
        assert_eq!(orders[0]["quantity"], 200);
        assert_eq!(orders[1]["ts_code"], "A");
        assert_eq!(orders[1]["quantity"], 100);
        assert_eq!(provenance[0]["full_exit"], true);
        assert_eq!(provenance[1]["full_exit"], false);
        assert!(provenance[2]["order_index"].is_null());
    }

    #[test]
    #[ignore = "prepares frozen FIRE66 input only; no funded account"]
    fn freezes_fire66_standard_order_input() {
        let (spec_sha, spec) = specification();
        let case = spec["cases"].as_array().unwrap().iter()
            .find(|case| case["item"] == "FIRE66-01").unwrap();
        let shared = &spec["shared"];
        let refs = References {
            manifest: &check(&shared["market_manifest"]),
            market: &check(&shared["market"]),
            quotes: &check(&shared["quotes"]),
            lookup: &shared["by_sha"],
        };
        let frozen = check(&case["old_evidence"]["frozen_targets.parquet"]);
        let raw_orders = check(&case["old_evidence"]["orders.parquet"]);
        let plan = data(&case["service_plan"]);
        let original = data(&case["old_evidence"]["manifest.json"]);
        for file in ["frozen_targets.parquet", "orders.parquet"] {
            let table = file.trim_end_matches(".parquet");
            assert_eq!(case["old_evidence"][file]["sha256"], original["tables"][table]["sha256"]);
        }
        assert_eq!(case["account"], json!({"cohort":"continuous", "role":"candidate", "scenario":"normal"}));
        let original_market = stock_cash_market::load_fire_native197_market(
            &plan, refs.manifest, refs.market, refs.quotes, |r| refs.read(r)
        ).unwrap();
        assert_eq!(original_market.item(), "FIRE66-01");
        let account = original_market.historical_audit_input("candidate", "normal", &frozen).unwrap();
        assert_eq!(account.targets.len(), 336);
        let (orders, provenance) = intent(&account, &raw_orders);
        assert_eq!(provenance.len(), 595);
        assert_eq!(orders.len(), 579);
        let projected_market = market(&account, &provenance);
        let orders_json = serde_json::to_vec(&orders).unwrap();
        let market_json = serde_json::to_vec(&projected_market).unwrap();
        let explicit: Input = serde_json::from_slice(&market_json).unwrap();
        let parsed: Vec<StrategyOrder> = serde_json::from_slice(&orders_json).unwrap();
        stock_cash_account::validate_orders(&explicit, &parsed).unwrap();
        let projection = verify_projection(case, &explicit, &raw_orders);
        let out = path_env("QR_FIRE66_ORDERS_OUTPUT").canonicalize().unwrap();
        let cleanup = Path::new(r"D:\cleanup").canonicalize().unwrap();
        assert!(out.starts_with(&cleanup) && out != cleanup && out.read_dir().unwrap().count() == 0);
        let mut files = BTreeMap::new();
        files.insert("market.json", save(&out, "market.json", &market_json));
        files.insert("orders.json", save(&out, "orders.json", &orders_json));
        files.insert("intent_provenance.json", save(
            &out, "intent_provenance.json", &serde_json::to_vec(&provenance).unwrap(),
        ));
        files.insert("original_orders.parquet", save(&out, "original_orders.parquet", &raw_orders));
        files.insert("frozen_targets.parquet", save(&out, "frozen_targets.parquet", &frozen));
        let descriptor = json!({
            "schema":"qr-fire66-formed-orders-fixture-v1", "status":"prepared",
            "original_run_id":case["original_run_id"], "original_artifact":case["original_artifact"],
            "source_spec":{"path":path_env("QR_FIRE_REPRESENTATIVE_SPEC"), "sha256":spec_sha,
                           "bytes":fs::metadata(path_env("QR_FIRE_REPRESENTATIVE_SPEC")).unwrap().len()},
            "original_account":case["account"], "original_tables":case["old_evidence"],
            "attestation":case["attestation"], "signed_plan":case["service_plan"],
            "market_sources":{"manifest":shared["market_manifest"],"market":shared["market"],"quotes":shared["quotes"]},
            "original_terms":{"formation_delay":account.delay,"slot_limit":account.slot_limit,
                              "initial_cash":account.initial_cash,"cost_multiple":account.cost_multiple,
                              "slippage_bps":account.slippage_bps,"withdrawal":account.withdrawal},
            "files":files, "source_rows":provenance.len(), "orders":orders.len(),
            "frozen_formation_rows":account.targets.len(), "symbols":explicit.codes.len(),
            "projection_check":projection,
            "candidate_full_exit_orders":provenance.iter().filter(|row| row["full_exit"]==true).count(),
            "scope":"requested quantities at the original execution session; no account run"
        });
        println!("{}", save(&out, "evidence.json", &serde_json::to_vec_pretty(&descriptor).unwrap()));
    }

    #[test]
    #[ignore = "prepares selected frozen FIRE order inputs only; no funded account"]
    fn freezes_selected_standard_order_inputs() {
        let (spec_sha, spec) = specification();
        let requested = std::env::var("QR_FIRE_STANDARD_ITEMS").unwrap();
        let selected: BTreeSet<_> = requested.split(',').collect();
        assert!(!selected.is_empty() && selected.len() == requested.split(',').count());
        let cases: Vec<_> = spec["cases"].as_array().unwrap().iter()
            .filter(|case| selected.contains(case["item"].as_str().unwrap())).collect();
        assert_eq!(cases.len(), selected.len());
        let shared = &spec["shared"];
        let refs = References {
            manifest: &check(&shared["market_manifest"]),
            market: &check(&shared["market"]),
            quotes: &check(&shared["quotes"]),
            lookup: &shared["by_sha"],
        };
        let root = path_env("QR_FIRE_STANDARD_OUTPUT").canonicalize().unwrap();
        let cleanup = Path::new(r"D:\cleanup").canonicalize().unwrap();
        assert!(root.starts_with(&cleanup) && root != cleanup && root.read_dir().unwrap().count() == 0);
        for case in cases {
            let item = case["item"].as_str().unwrap();
            assert!(item.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'-'));
            let frozen = check(&case["old_evidence"]["frozen_targets.parquet"]);
            let raw_orders = check(&case["old_evidence"]["orders.parquet"]);
            let plan = data(&case["service_plan"]);
            let original = data(&case["old_evidence"]["manifest.json"]);
            for file in ["frozen_targets.parquet", "orders.parquet"] {
                assert_eq!(case["old_evidence"][file]["sha256"],original["tables"][file.trim_end_matches(".parquet")]["sha256"]);
            }
            assert_eq!(case["account"],json!({"cohort":"continuous","role":"candidate","scenario":"normal"}));
            let original_market = stock_cash_market::load_fire_native197_market(
                &plan,refs.manifest,refs.market,refs.quotes,|r| refs.read(r)
            ).unwrap();
            assert_eq!(original_market.item(),item);
            let account = original_market.historical_audit_input("candidate","normal",&frozen).unwrap();
            assert_eq!(account.targets.len(),case["expected_target_rows"].as_u64().unwrap() as usize);
            let (orders,provenance) = intent(&account,&raw_orders);
            let projected = market(&account,&provenance);
            let rules = json!({"schema":"qr-legacy-formation-v1","source_sha256":digest(&frozen),
                "formation_delay":account.delay,"targets":account.targets.iter().map(|t|
                    json!({"formation_date":t.formation_date,"ts_code":t.ts_code,"target_weight":t.target_weight})
                ).collect::<Vec<_>>()});
            let explicit: Input = serde_json::from_value(projected.clone()).unwrap();
            let parsed: Vec<StrategyOrder> = serde_json::from_value(json!(orders)).unwrap();
            let parsed_rules = serde_json::from_value(rules.clone()).unwrap();
            stock_cash_account::validate_orders_with_formation(&explicit,&parsed,&parsed_rules).unwrap();
            let projection = verify_projection(case,&explicit,&raw_orders);
            let out = root.join(item);
            fs::create_dir(&out).unwrap();
            let mut files = BTreeMap::new();
            files.insert("market.json",save(&out,"market.json",&serde_json::to_vec(&projected).unwrap()));
            files.insert("orders.json",save(&out,"orders.json",&serde_json::to_vec(&orders).unwrap()));
            files.insert("legacy-formation.json",save(&out,"legacy-formation.json",&serde_json::to_vec(&rules).unwrap()));
            files.insert("intent_provenance.json",save(&out,"intent_provenance.json",&serde_json::to_vec(&provenance).unwrap()));
            files.insert("original_orders.parquet",save(&out,"original_orders.parquet",&raw_orders));
            files.insert("frozen_targets.parquet",save(&out,"frozen_targets.parquet",&frozen));
            let descriptor = json!({"schema":"qr-fire-formed-orders-fixture-v1","status":"prepared","item":item,
                "original_run_id":case["original_run_id"],"original_artifact":case["original_artifact"],
                "source_spec":{"path":path_env("QR_FIRE_REPRESENTATIVE_SPEC"),"sha256":spec_sha,
                    "bytes":fs::metadata(path_env("QR_FIRE_REPRESENTATIVE_SPEC")).unwrap().len()},
                "original_account":case["account"],"original_tables":case["old_evidence"],
                "attestation":case["attestation"],"signed_plan":case["service_plan"],
                "market_sources":{"manifest":shared["market_manifest"],"market":shared["market"],"quotes":shared["quotes"]},
                "original_terms":{"formation_delay":account.delay,"slot_limit":account.slot_limit,
                    "initial_cash":account.initial_cash,"cost_multiple":account.cost_multiple,"slippage_bps":account.slippage_bps,
                    "withdrawal":account.withdrawal},
                "files":files,"source_rows":provenance.len(),"orders":orders.len(),
                "frozen_formation_rows":account.targets.len(),"symbols":explicit.codes.len(),"projection_check":projection,
                "scope":"requested quantities at the original execution session; no account run"});
            println!("{item}: {}",save(&out,"evidence.json",&serde_json::to_vec_pretty(&descriptor).unwrap()));
        }
    }
}

#[test]
#[ignore = "funds one frozen FIRE66 candidate; requires an isolated output and Root reservation"]
fn replay_frozen_fire66_formation_orders() {
    use bytes::Bytes;
    use parquet::file::reader::{FileReader, SerializedFileReader};
    use stock_cash_account::{FormationOrderRules, StrategyOrder};
    use stock_cash_ledger_audit::Cells;

    assert_eq!(std::env::var("QR_FIRE66_REPLAY_SCOPE").unwrap(), "one_fire66_candidate_normal");
    let evidence = json!({
        "path":path_env("QR_FIRE66_ORDER_EVIDENCE"),
        "bytes":fs::metadata(path_env("QR_FIRE66_ORDER_EVIDENCE")).unwrap().len(),
        "sha256":std::env::var("QR_FIRE66_ORDER_EVIDENCE_SHA").unwrap()
    });
    let rules_ref = json!({
        "path":path_env("QR_FIRE66_FORMATION"),
        "bytes":fs::metadata(path_env("QR_FIRE66_FORMATION")).unwrap().len(),
        "sha256":std::env::var("QR_FIRE66_FORMATION_SHA").unwrap()
    });
    let frozen = data(&evidence);
    assert_eq!(frozen["schema"], "qr-fire66-formed-orders-fixture-v1");
    assert_eq!(frozen["original_account"], json!({"cohort":"continuous","role":"candidate","scenario":"normal"}));
    // The service parses JSON into arbitrary-precision Values before decoding
    // the account. Match that path here so frozen floating quotes retain the
    // same IEEE values as the submitted service input.
    let market: Value = serde_json::from_slice(&check(&frozen["files"]["market.json"])).unwrap();
    let input: Input = serde_json::from_value(market).unwrap();
    let orders: Vec<StrategyOrder> = serde_json::from_slice(&check(&frozen["files"]["orders.json"])).unwrap();
    let rules: FormationOrderRules = serde_json::from_slice(&check(&rules_ref)).unwrap();
    assert_eq!(orders.len(), 579);
    assert_eq!(rules.formation_delay, 1);
    let target_ref = &frozen["files"]["frozen_targets.parquet"];
    assert_eq!(target_ref["sha256"], frozen["original_tables"]["frozen_targets.parquet"]["sha256"]);
    assert_eq!(target_ref["sha256"], rules.source_sha256);
    let reader = SerializedFileReader::new(Bytes::from(check(target_ref))).unwrap();
    let source = reader.get_row_iter(None).unwrap().collect::<Result<Vec<_>, _>>().unwrap();
    assert_eq!(source.len(), 336);
    assert_eq!(source.len(), rules.targets.len());
    for (row, rules_row) in source.iter().zip(&rules.targets) {
        assert_eq!(row.day("formation_date").unwrap().to_string(), rules_row.formation_date);
        assert_eq!(row.text("ts_code").unwrap(), rules_row.ts_code);
        assert_eq!(row.num("target_weight").unwrap().to_bits(), rules_row.target_weight.to_bits());
        assert!(rules_row.priority.is_none());
    }
    let out = path_env("QR_FIRE66_REPLAY_OUTPUT").canonicalize().unwrap();
    let cleanup = Path::new(r"D:\cleanup").canonicalize().unwrap();
    assert!(out.starts_with(&cleanup) && out != cleanup && out.read_dir().unwrap().count() == 0);
    let start = Instant::now();
    let book = stock_cash_account::replay_orders_with_formation(&input, &orders, &rules).unwrap();
    let replay_seconds = start.elapsed().as_secs_f64();
    let files = stock_cash_tables::encode_book(&book, false).unwrap();
    let mut references = BTreeMap::new();
    for (name, raw) in files {
        fire66_order_input::save(&out, &format!("{name}.parquet"), &raw);
        references.insert(name.to_owned(), TableRef { sha256:digest(&raw), bytes:raw.len() as u64 });
    }
    let start = Instant::now();
    let audit = stock_cash_ledger_audit::audit_orders_with_formation(
        &input, &orders, &rules, &out, &references,
    );
    let passed = audit.is_ok();
    let receipt = json!({
        "schema":"qr-fire66-formed-orders-account-v1",
        "original_run_id":frozen["original_run_id"], "input_evidence":evidence, "formation_rules":rules_ref,
        "tables":references, "original_tables":frozen["original_tables"],
        "replay_seconds":replay_seconds, "audit_seconds":start.elapsed().as_secs_f64(),
        "audit":match audit { Ok(report) => json!(report), Err(error) => json!({"status":"failed","error":error.to_string()}) }
    });
    fire66_order_input::save(&out, "receipt.json", &serde_json::to_vec_pretty(&receipt).unwrap());
    assert!(passed, "{receipt}");
}
