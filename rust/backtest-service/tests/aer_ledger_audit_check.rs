//! Independent audit of existing engineering Parquet; no account is run here.
#![cfg(windows)]

#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_selector.rs"] mod aer_selector;
#[path = "../src/aer_formation.rs"] mod aer_formation;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/etf_account.rs"] mod etf_account;
#[path = "../src/etf_account_tables.rs"] mod etf_account_tables;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/stock_cash_tables.rs"] mod stock_cash_tables;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/aer_market.rs"] mod aer_market;
#[path = "../src/aer_core_signal.rs"] mod aer_core_signal;
#[path = "../src/aer_core_market.rs"] mod aer_core_market;
#[path = "../src/aer_historical_witness.rs"] mod aer_historical_witness;
#[path = "../src/aer_ledger_audit.rs"] mod aer_ledger_audit;

use serde_json::{json, Value};
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

#[test]
fn declared_etf_orders_preserve_submission_sequence_and_cash() {
    let days = ["2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"];
    let quote = |open: Option<f64>, volume| json!({"open":open,"close":10.0,"pre_close":10.0,"volume":volume});
    let market = quote(Some(10.0),10000.0);
    let input: etf_account::Input = serde_json::from_value(json!({
        "sessions":days,"codes":["A","B","C"],
        "quotes":[[market,market,quote(None,0.0)],[market,market,market],
            [quote(Some(10.0),0.0),quote(Some(11.0),10000.0),market],[market,market,market]],
        "dividends":[{"event_id":"D","ts_code":"A","record_date":days[1],"ex_date":days[2],
            "pay_date":"2024-01-07","cash_per_share":0.2,"status":"confirmed","action_type":"cash_dividend"}],
        "cost_bps":5,"item_id":"fixture","initial_cash":2500.0,"execution_policy":{"enabled":true}
    })).unwrap();
    let orders = [
        (0,"A",100,None,100,"filled"),
        (0,"A",300,None,100,"partial_cash_or_lot_constraint"),
        (0,"B",100,None,0,"cash_or_lot_constraint"),
        (0,"A",-300,None,0,"insufficient_position"),
        (0,"C",100,None,0,"missing_open_or_zero_volume"),
        (1,"A",-100,None,0,"policy_adjacent_reversal_cooldown"),
        (1,"A",-200,None,-200,"filled"),
        (1,"A",100,None,100,"filled"),
        (1,"B",100,Some(9.99),0,"limit_price_not_met"),
        (2,"A",-100,None,0,"missing_open_or_zero_volume"),
        (2,"B",100,None,0,"limit_up_proxy_block"),
        (3,"A",200,None,100,"partial_cash_or_lot_constraint"),
    ];
    let requests: Vec<_> = orders.iter().map(|&(day,ts_code,quantity,limit_price,_,_)| etf_account::OrderRequest {
        trade_date:days[day],ts_code,quantity,limit_price,
    }).collect();
    etf_account::validate_orders(&input,&requests).unwrap();
    let book = serde_json::to_value(etf_account::replay_orders(&input,&requests).unwrap()).unwrap();
    let actual = book["order_ledger"].as_array().unwrap();
    assert_eq!(actual.len(),orders.len());
    for (actual, &(day,code,quantity,_,fill,reason)) in actual.iter().zip(&orders) {
        assert_eq!(actual["trade_date"],days[day]);
        assert_eq!(actual["ts_code"],code);
        assert_eq!(actual["requested_shares"],quantity);
        assert_eq!(actual["filled_shares"],fill);
        assert_eq!(actual["reason"],reason);
        assert_eq!(actual["signal_date"],Value::Null);
    }
    let daily = book["daily_equity"].as_array().unwrap();
    assert_eq!(actual[4]["execution_price"],Value::Null);
    assert!((daily[3]["cash_available_at_open_cny"].as_f64().unwrap()-1499.0).abs()<1e-9);
    assert!((daily[3]["cash_cny"].as_f64().unwrap()-493.8).abs()<1e-9);
    let audit = |rows:&[Value]| aer_ledger_audit::audit_order_rows(&input,&requests,daily,rows,
        book["holding_ledger"].as_array().unwrap(),book["corporate_action_ledger"].as_array().unwrap(),
        book["dividend_entitlements"].as_array().unwrap());
    assert_eq!(audit(actual).unwrap()["submitted_orders"],orders.len());
    let mut altered = actual.clone();
    altered.swap(0,1);
    assert!(audit(&altered).is_err());
    let mut altered = actual.clone();
    altered[5]["reason"] = json!("cash_or_lot_constraint");
    assert_eq!(audit(&altered).unwrap_err(),"aer_audit_order_execution");
    assert!(audit(&actual[..actual.len()-1]).is_err());
}

#[test]
fn declared_etf_orders_match_the_historical_target_book() {
    let days = ["2024-01-03", "2024-01-04", "2024-01-05"];
    let quote = json!({"open":10.0,"close":10.0,"pre_close":10.0,"volume":10000.0});
    let input: etf_account::Input = serde_json::from_value(json!({
        "sessions":days,"codes":["A","B"],"quotes":[[quote,quote],[quote,quote],[quote,quote]],
        "targets":[[0.34,0.66],[1.0,0.0],[1.0,0.0]],"target_event_dates":[days[0],days[1]],
        "dividends":[],"cost_bps":5,"item_id":"fixture","initial_cash":3000.0,"execution_lag":1,
        "execution_policy":{"enabled":true}
    })).unwrap();
    let orders = [(1,"B",100),(1,"A",100),(2,"B",-100),(2,"A",100)]
        .map(|(day,ts_code,quantity)| etf_account::OrderRequest { trade_date:days[day],ts_code,quantity,limit_price:None });
    let legacy = serde_json::to_value(etf_account::replay(&input).unwrap()).unwrap();
    let explicit = serde_json::to_value(etf_account::replay_orders(&input,&orders).unwrap()).unwrap();
    assert_eq!(explicit,legacy);
}

#[test]
fn declared_etf_orders_fill_small_orders_by_default() {
    let day = "2024-01-03";
    let fixture = json!({
        "sessions":[day],"codes":["A"],"quotes":[[{"open":1.0,"close":1.0,"pre_close":1.0,"volume":1000.0}]],
        "dividends":[],"cost_bps":7,"item_id":"fixture","initial_cash":200.0
    });
    let input: etf_account::Input = serde_json::from_value(fixture).unwrap();
    let orders = [etf_account::OrderRequest { trade_date:day,ts_code:"A",quantity:100,limit_price:None }];
    let book = serde_json::to_value(etf_account::replay_orders(&input,&orders).unwrap()).unwrap();
    assert_eq!(book["order_ledger"][0]["filled_shares"], 100);
    assert_eq!(book["order_ledger"][0]["reason"], "filled");
    assert_eq!(book["order_ledger"][0]["window_id"], "declared_cost");
    assert_eq!(book["order_ledger"][0]["commission_cny"], 5.04);
    assert_eq!(book["execution_policy"]["enabled"], false);
    assert!(aer_ledger_audit::audit_order_rows(&input,&orders,book["daily_equity"].as_array().unwrap(),
        book["order_ledger"].as_array().unwrap(),book["holding_ledger"].as_array().unwrap(),&[],&[]).is_ok());
    let mut legacy_input = input;
    legacy_input.targets = vec![vec![1.0]];
    legacy_input.target_event_dates.push(day.to_owned());
    assert!(etf_account::replay(&legacy_input).is_err());
    legacy_input.cost_bps = 5;
    for policy in [None, Some(serde_json::from_value(json!({"min_notional":500.0})).unwrap())] {
        legacy_input.execution_policy = policy;
        let historical = serde_json::to_value(etf_account::replay(&legacy_input).unwrap()).unwrap();
        assert_eq!(historical["execution_policy"]["enabled"], true);
        assert_eq!(historical["order_ledger"][0]["reason"], "policy_below_min_notional");
        let explicit = serde_json::to_value(etf_account::replay_orders(&legacy_input,&orders).unwrap()).unwrap();
        assert_eq!(explicit["execution_policy"]["enabled"], false);
        assert_eq!(explicit["order_ledger"][0]["filled_shares"], 100);
    }
}

#[test]
fn declared_etf_orders_require_the_correct_empty_parquet_schema() {
    let input: etf_account::Input = serde_json::from_value(json!({
        "sessions":["2024-01-03"],"codes":["A"],
        "quotes":[[{"open":1.0,"close":1.0,"pre_close":1.0,"volume":1000.0}]],
        "dividends":[],"cost_bps":5,"item_id":"fixture","initial_cash":200.0
    })).unwrap();
    let book = etf_account::replay_orders(&input,&[]).unwrap();
    let tables = etf_account_tables::encode_order_book(&book).unwrap();
    let directory = std::env::temp_dir().join(format!("qr-etf-orders-schema-{}",uuid::Uuid::new_v4()));
    fs::create_dir(&directory).unwrap();
    let mut refs = json!({});
    for (name, bytes) in &tables {
        refs[*name] = json!({"bytes":bytes.len(),"sha256":wire::sha256(bytes)});
        fs::write(directory.join(format!("{name}.parquet")),bytes).unwrap();
    }
    assert!(aer_ledger_audit::audit_orders(&input,&[],&directory,&refs).is_ok());
    let name = "dividend_entitlements";
    let replaced = "corporate_action_ledger";
    fs::write(directory.join(format!("{replaced}.parquet")),&tables[name]).unwrap();
    refs[replaced] = refs[name].clone();
    assert_eq!(aer_ledger_audit::audit_orders(&input,&[],&directory,&refs).unwrap_err(),"aer_audit_schema");
    for name in tables.keys() {
        fs::remove_file(directory.join(format!("{name}.parquet"))).unwrap();
    }
    fs::remove_dir(directory).unwrap();
}

#[test]
fn etf_partial_sales_consume_only_settled_board_lots() {
    let days = ["2024-01-03", "2024-01-04", "2024-01-05"];
    let quote = json!({"open":4.0,"close":4.0,"pre_close":4.0,"volume":10000});
    let input = serde_json::from_value(json!({"sessions":days,"codes":["510300.SH"],
        "quotes":[[quote],[quote],[quote]],"dividends":[],"cost_bps":5,"item_id":"fixture",
        "initial_cash":10000})).unwrap();
    let requests = [(0,500),(0,-100),(1,-1),(1,-150),(1,200),(1,-600),(1,-100),(2,-200)]
        .map(|(day,quantity)| etf_account::OrderRequest { trade_date:days[day],ts_code:"510300.SH",quantity,limit_price:None });
    let book = serde_json::to_value(etf_account::replay_orders(&input,&requests).unwrap()).unwrap();
    let rows = book["order_ledger"].as_array().unwrap();
    for (row,expected) in rows.iter().zip([500,0,0,-100,200,-400,0,-200]) {
        assert_eq!(row["filled_shares"],expected);
        if expected == 0 { assert_eq!(row["commission_cny"],0.0); }
    }
    assert_eq!(rows[1]["reason"],"t_plus_one_block");
    assert_eq!(rows[2]["reason"],"cash_or_lot_constraint");
    assert_eq!(book["daily_equity"][2]["position_count"],0);
    assert!(audit_split_book(&input,Some(&requests),&book).is_ok());
}

#[test]
fn declared_etf_brokerage_and_minimum_drive_fills_and_audit() {
    let days = ["2024-01-03", "2024-01-04"];
    let quote = json!({"open":10.0,"close":10.0,"pre_close":10.0,"volume":1000.0});
    let mut input: etf_account::Input = serde_json::from_value(json!({
        "sessions":days,"codes":["A"],"quotes":[[quote],[quote]],
        "dividends":[],"cost_bps":8,"item_id":"fixture","initial_cash":2010.0,
        "execution_policy":{"commission_rate":0.0004,"min_fee":10.0}
    })).unwrap();
    let orders = [(days[0],200),(days[1],-100)].map(|(day,quantity)| etf_account::OrderRequest {
        trade_date:day,ts_code:"A",quantity,limit_price:None,
    });
    etf_account::validate_orders(&input,&orders).unwrap();
    let book = serde_json::to_value(etf_account::replay_orders(&input,&orders).unwrap()).unwrap();
    assert_eq!(book["order_ledger"][0]["filled_shares"],100);
    assert_eq!(book["order_ledger"][1]["filled_shares"],-100);
    assert_eq!(book["order_ledger"][0]["commission_cny"],10.4);
    assert_eq!(book["order_ledger"][1]["commission_cny"],10.4);
    assert!((book["daily_equity"][1]["cash_cny"].as_f64().unwrap()-1989.2).abs()<1e-9);
    assert!(audit_split_book(&input, Some(&orders), &book).is_ok());
    let mut tampered = book;
    tampered["order_ledger"][0]["commission_cny"] = json!(10.8);
    assert!(audit_split_book(&input, Some(&orders), &tampered).is_err());
    let policy = input.execution_policy.as_mut().unwrap();
    policy.commission_rate = 0.00081;
    assert!(etf_account::validate_orders(&input,&orders).unwrap_err().to_string().contains("total cost_bps"));
}

#[test]
fn declared_etf_orders_allow_zero_and_low_total_costs() {
    let day = "2024-01-03";
    let orders = [etf_account::OrderRequest {
        trade_date:day,ts_code:"A",quantity:100,limit_price:None,
    }];
    for bps in 0..=2 {
        let mut input: etf_account::Input = serde_json::from_value(json!({
            "sessions":[day],"codes":["A"],"quotes":[[{"open":10.0,"close":10.0,"pre_close":10.0,"volume":1000.0}]],
            "dividends":[],"cost_bps":bps,"item_id":"fixture","initial_cash":if bps == 0 {1000.0} else {1001.0},
            "execution_policy":{"commission_rate":0.0,"min_fee":0.0}
        })).unwrap();
        etf_account::validate_orders(&input,&orders).unwrap();
        let book = serde_json::to_value(etf_account::replay_orders(&input,&orders).unwrap()).unwrap();
        assert_eq!(book["order_ledger"][0]["filled_shares"],100);
        assert_eq!(book["order_ledger"][0]["commission_cny"],f64::from(bps)/10.0);
        assert!(audit_split_book(&input,Some(&orders),&book).is_ok());
        input.execution_policy = None;
        assert!(etf_account::validate_orders(&input,&orders).unwrap_err().to_string().contains("total cost_bps"));
    }
}

const SPLIT_DAYS: [&str; 2] = ["2024-01-03", "2024-01-04"];

fn split_fixture(ratio: &str, rounding: &str) -> etf_account::Input {
    let quote = json!({"open":10.0,"close":10.0,"pre_close":10.0,"volume":10000.0});
    serde_json::from_value(json!({
        "sessions":SPLIT_DAYS,"codes":["A"],"quotes":[[quote],[quote]],
        "split_events":[{"event_id":"S","ts_code":"A","record_date":SPLIT_DAYS[0],
            "effective_date":SPLIT_DAYS[1],"known_date":SPLIT_DAYS[0],"status":"confirmed",
            "source_uri":"fixture:split","source_sha256":"a".repeat(64),"ratio":ratio,"rounding":rounding}],
        "dividends":[],"cost_bps":5,"item_id":"fixture","initial_cash":3000.0
    })).unwrap()
}

fn audit_split_book(input: &etf_account::Input, requests: Option<&[etf_account::OrderRequest<'_>]>,
    book: &Value) -> Result<Value, &'static str> {
    let table = |name| book[name].as_array().unwrap();
    let (equity, orders, holdings, actions, entitlements) = (table("daily_equity"), table("order_ledger"),
        table("holding_ledger"), table("corporate_action_ledger"), table("dividend_entitlements"));
    match requests {
        Some(requests) => aer_ledger_audit::audit_order_rows(input, requests, equity, orders, holdings, actions, entitlements),
        None => aer_ledger_audit::audit_rows(input, equity, orders, holdings, actions, entitlements),
    }
}

#[test]
fn declared_etf_split_audits_decimal_context_and_source_fields() {
    let orders = [etf_account::OrderRequest { trade_date:SPLIT_DAYS[0], ts_code:"A", quantity:100, limit_price:None }];
    for (ratio, rounding, expected) in [
        ("1.5e0", "floor_integer", 150),
        (".5", "floor_integer", 50),
        ("+1.5", "ceiling_integer_after_decimal_multiplication", 150),
        (" 1.5 ", "floor_integer", 150),
        ("9.9999999999999999999999999995e-1", "floor_integer", 100),
        ("1.000000000000000000000000000001", "ceiling_integer_after_decimal_multiplication", 100),
    ] {
        let input = split_fixture(ratio,rounding);
        let book = serde_json::to_value(etf_account::replay_orders(&input,&orders).unwrap()).unwrap();
        assert_eq!(book["corporate_action_ledger"][0]["shares_after"], expected);
        assert!(audit_split_book(&input,Some(&orders),&book).is_ok(), "{ratio}");
        for (field, value) in [("split_ratio",json!("2.0")), ("cash_per_share",json!(0.01)), ("entitlement_cny",json!(1.0))] {
            let mut tampered = book.clone();
            tampered["corporate_action_ledger"][0][field] = value;
            assert!(audit_split_book(&input,Some(&orders),&tampered).is_err(), "{field}");
        }
    }
}

#[test]
fn odd_lot_partial_sale_is_blocked_but_a_full_sale_after_a_split_is_allowed() {
    let input = split_fixture("1.5","floor_integer");
    let requests = [(0,100),(1,-1),(1,-150)].map(|(i,quantity)| etf_account::OrderRequest {
        trade_date:SPLIT_DAYS[i],ts_code:"A",quantity,limit_price:None,
    });
    let book = serde_json::to_value(etf_account::replay_orders(&input,&requests).unwrap()).unwrap();
    let rows = &book["order_ledger"];
    assert_eq!(rows[1]["filled_shares"],0);
    assert_eq!(rows[1]["commission_cny"],0.0);
    assert_eq!(rows[2]["filled_shares"],-150);
    assert_eq!(book["daily_equity"][1]["position_count"],0);
    assert!(audit_split_book(&input,Some(&requests),&book).is_ok());
}

#[test]
fn unaffordable_formed_etf_odd_lot_cannot_become_a_sale() {
    let days = ["2024-01-02", "2024-01-03", "2024-01-04"];
    let quote = json!({"open":100,"close":100,"pre_close":100,"volume":10000});
    let mut input = split_fixture("1.01","floor_integer");
    input.sessions = days.map(str::to_owned).to_vec();
    input.quotes = serde_json::from_value(json!([[quote],[quote],[quote]])).unwrap();
    input.initial_cash = 20207.0;
    input.cost_bps = 200;
    input.execution_lag = 1;
    input.targets = vec![vec![0.5],vec![1.0],vec![1.0]];
    input.target_event_dates = days[..2].to_vec().into_iter().map(str::to_owned).collect();
    let orders = [(days[1],100),(days[2],99)].map(|(trade_date,quantity)| etf_account::OrderRequest {
        trade_date,ts_code:"A",quantity,limit_price:None,
    });
    let book = etf_account::replay_formed_orders(&input,&orders).unwrap();
    let rows = serde_json::to_value(&book).unwrap();
    let buy = &rows["order_ledger"][1];
    assert_eq!(buy["filled_shares"],0);
    assert_eq!(buy["reason"],"cash_or_lot_constraint");
    assert_eq!(buy["commission_cny"],0.0);
    assert_eq!(buy["cash_after"],10005.0);
    assert_eq!(rows["holding_ledger"][1]["shares"],101);

    let directory = std::env::temp_dir().join(format!("qr-etf-odd-buy-{}",uuid::Uuid::new_v4()));
    fs::create_dir(&directory).unwrap();
    let mut refs = json!({});
    for (name, bytes) in etf_account_tables::encode_order_book(&book).unwrap() {
        refs[name] = json!({"bytes":bytes.len(),"sha256":wire::sha256(&bytes)});
        fs::write(directory.join(format!("{name}.parquet")),bytes).unwrap();
    }
    let audit = aer_ledger_audit::audit_formed_orders(&input,&orders,&directory,&refs);
    fs::remove_dir_all(directory).unwrap();
    audit.unwrap();

    input.initial_cash = 10005.0;
    let empty = serde_json::to_value(etf_account::replay_formed_orders(&input,&orders[1..]).unwrap()).unwrap();
    assert_eq!(empty["order_ledger"][0]["filled_shares"],0);
    assert_eq!(empty["order_ledger"][0]["cash_after"],10005.0);
    assert!(empty["holding_ledger"].as_array().unwrap().is_empty());
}

#[test]
fn reverse_split_to_zero_removes_holdings_and_their_quote_requirement() {
    let mut input = split_fixture("0.001","floor_integer");
    input.sessions.push("2024-01-05".into());
    input.allow_decimal_share_actions = true;
    let missing = serde_json::from_value(json!([{"volume":0}])).unwrap();
    input.quotes[1] = missing;
    input.quotes.push(input.quotes[1].clone());
    input.initial_cash = 2100.0;
    input.targets = vec![vec![0.5];3];
    input.target_event_dates = vec![SPLIT_DAYS[0].into()];
    let orders = [etf_account::OrderRequest {trade_date:SPLIT_DAYS[0],ts_code:"A",quantity:100,limit_price:None}];
    for submitted in [None,Some(&orders[..])] {
        let book = match submitted {
            None => etf_account::replay(&input),
            Some(orders) => etf_account::replay_orders(&input,orders),
        }.unwrap();
        let rows = serde_json::to_value(book).unwrap();
        assert_eq!(rows["corporate_action_ledger"][0]["shares_delta"],-100);
        assert_eq!(rows["holding_ledger"].as_array().unwrap().len(),1);
        for equity in &rows["daily_equity"].as_array().unwrap()[1..] {
            assert_eq!(equity["position_count"],0);
            assert_eq!(equity["nav_cny"],equity["cash_cny"]);
        }
        audit_split_book(&input,submitted,&rows).unwrap();
    }
}

#[test]
fn historical_etf_rebalance_keeps_an_odd_lot_after_a_split() {
    let mut input = split_fixture("1.5", "floor_integer");
    input.initial_cash = 3500.0;
    input.targets = vec![vec![0.30],vec![1.0]];
    input.target_event_dates = SPLIT_DAYS.map(str::to_owned).to_vec();
    let historical = serde_json::to_value(etf_account::replay(&input).unwrap()).unwrap();
    assert_eq!(historical["order_ledger"][1]["requested_shares"],150);
    assert_eq!(historical["order_ledger"][1]["filled_shares"],150);
    assert_eq!(historical["holding_ledger"][1]["shares"],300);
    assert!(audit_split_book(&input,None,&historical).is_ok());
    let orders = [100,150].into_iter().zip(SPLIT_DAYS).map(|(quantity,trade_date)| etf_account::OrderRequest {
        trade_date,ts_code:"A",quantity,limit_price:None,
    }).collect::<Vec<_>>();
    let explicit = serde_json::to_value(etf_account::replay_orders(&input,&orders).unwrap()).unwrap();
    assert_eq!(explicit["order_ledger"][1]["filled_shares"],100);
    assert_eq!(explicit["holding_ledger"][1]["shares"],250);
    assert!(audit_split_book(&input,Some(&orders),&explicit).is_ok());
}

// Hand-entered ledger. No account replay supplies its prices, holdings or cash.
#[test]
fn dividend_and_order_witnesses_match_the_frozen_calendar() {
    let days = ["2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"];
    for (pay, phase, opening_cash) in [
        ("2024-01-07", "pay_close_non_session", 1004.8),
        ("2024-01-08", "pay_close", 994.8),
    ] {
        let dividend = json!({"event_id":"D","ts_code":"A","record_date":days[1],"ex_date":days[2],
            "pay_date":pay,"cash_per_share":0.1,"status":"confirmed","action_type":"cash_dividend"});
        let input: etf_account::Input = serde_json::from_value(json!({
            "sessions": days,"codes":["A"],"targets":[[0.5],[1.0],[1.0],[1.0]],
            "quotes":(0..4).map(|i| vec![json!({"open":10.0,"close":10.0,"pre_close":10.0,
                "volume":if i==2 {0.0} else {10000.0}})]).collect::<Vec<_>>(),
            "target_event_dates":[days[0],days[1]],"dividends":[dividend],
            "cost_bps":5,"item_id":"fixture","initial_cash":2000.0,"execution_lag":1
        })).unwrap();
        let mut entitlement = dividend.clone();
        entitlement["entitled_shares"] = json!(100);
        entitlement["entitlement_cny"] = json!(10.0);
        entitlement["paid"] = json!(true);
        entitlement["recognized"] = json!(true);
        let holdings: Vec<_> = days[1..].iter().enumerate().map(|(i,day)| json!({"trade_date":day,"ts_code":"A",
            "item_id":"fixture","cost_bps":5,"window_id":"full_cost5","shares":100,"market_value_cny":1000.0,
            "weight":1000.0/if i==0 {1994.8} else {2004.8}})).collect();
        let actions: Vec<_> = [("record_close",days[1],days[1]),("ex_receivable",days[2],days[2]),(phase,days[3],pay)]
            .iter().map(|(phase,session,day)| json!({"phase":phase,"posting_session":session,"trade_date":day,
                "item_id":"fixture","cost_bps":5,"window_id":"full_cost5",
                "ts_code":"A","event_id":"D","entitled_shares":100,"entitlement_cny":10.0,"cash_per_share":0.1,
                "cash_after":if *phase=="record_close" || *phase=="ex_receivable" {994.8} else {1004.8},
                "receivable_after":if *phase=="ex_receivable" {10.0} else {0.0}})).collect();
        let orders: Vec<_> = (0..2).map(|i| json!({"trade_date":days[i+1],"signal_date":days[i],"ts_code":"A",
            "side":"buy","requested_shares":100,"filled_shares":if i==0 {100} else {0},
            "cost_bps":5,"item_id":"fixture","window_id":"full_cost5","commission_cny":if i==0 {5.2} else {0.0},
            "execution_price":10.0,"cash_after":994.8,"reason":if i==0 {"filled"} else {"missing_open_or_zero_volume"}})).collect();
        let mut prior = 2000.0;
        let daily: Vec<_> = [(2000.0,2000.0,0.0,2000.0,2000.0),(1994.8,994.8,0.0,2000.0,2000.0),
            (2004.8,994.8,10.0,2004.8,994.8),(2004.8,1004.8,0.0,2004.8,opening_cash)]
            .into_iter().enumerate().map(|(i,(nav,cash,owed,open,available))| {
                let row = json!({"trade_date":days[i],"item_id":"fixture","cost_bps":5,"window_id":"full_cost5","nav_cny":nav,
                    "nav":nav/2000.0,"cash_cny":cash,"cash_weight":cash/nav,"receivable_cny":owed,
                    "position_count":if i==0 {0} else {1},"commission_cny":if i==1 {5.2} else {0.0},
                    "turnover":if i==1 {0.5} else {0.0},"daily_return":nav/prior-1.0,
                    "open_nav_cny":open,"cash_available_at_open_cny":available});
                prior = nav;
                row
            }).collect();
        let audit = |days:&[Value], orders:&[Value], actions:&[Value]| aer_ledger_audit::audit_rows(
            &input,days,orders,&holdings,actions,std::slice::from_ref(&entitlement));
        assert!(audit(&daily,&orders,&actions).is_ok());
        let mut changed = daily.clone();
        changed[2]["receivable_cny"] = json!(20.0);
        changed[2]["nav_cny"] = json!(2014.8);
        assert_eq!(audit(&changed,&orders,&actions).unwrap_err(),"aer_audit_financial_mismatch");
        let mut changed = actions.clone();
        changed[0]["entitled_shares"] = json!(99);
        assert_eq!(audit(&daily,&orders,&changed).unwrap_err(),"aer_audit_source");
        let mut changed = orders.clone();
        changed[1]["signal_date"] = json!(days[0]);
        assert_eq!(audit(&daily,&changed,&actions).unwrap_err(),"aer_audit_execution");
        changed[1] = orders[1].clone();
        changed[1]["commission_cny"] = json!(5.0);
        assert_eq!(audit(&daily,&changed,&actions).unwrap_err(),"aer_audit_financial_mismatch");
        assert_eq!(audit(&daily,&orders[..1],&actions).unwrap_err(),"aer_audit_requested_shares");
        let mut changed = holdings.clone();
        changed[0]["weight"] = json!(0.9);
        assert_eq!(aer_ledger_audit::audit_rows(&input,&daily,&orders,&changed,&actions,std::slice::from_ref(&entitlement))
            .unwrap_err(),"aer_audit_financial_mismatch");
        changed[0] = holdings[0].clone();
        changed[0]["item_id"] = json!("another-account");
        assert_eq!(aer_ledger_audit::audit_rows(&input,&daily,&orders,&changed,&actions,std::slice::from_ref(&entitlement))
            .unwrap_err(),"aer_audit_execution");
        let mut changed = actions.clone();
        changed[0]["window_id"] = json!("full_cost8");
        assert_eq!(audit(&daily,&orders,&changed).unwrap_err(),"aer_audit_execution");
        changed = actions.clone();
        changed[2]["receivable_after"] = json!(1.0);
        assert_eq!(audit(&daily,&orders,&changed).unwrap_err(),"aer_audit_financial_mismatch");
        let mut changed = orders.clone();
        changed[0]["cash_after"] = json!(995.8);
        assert_eq!(audit(&daily,&changed,&actions).unwrap_err(),"aer_audit_financial_mismatch");
        changed = orders.clone();
        changed[1]["reason"] = json!("filled");
        assert_eq!(audit(&daily,&changed,&actions).unwrap_err(),"aer_audit_execution");
    }
}

// These books are entered directly: no account replay creates the orders or balances.
#[test]
fn sell_fill_must_be_whole_or_zero() {
    let days = ["2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"];
    let input: etf_account::Input = serde_json::from_value(json!({
        "sessions":days,"codes":["A"],"targets":[[0.7],[0.0],[0.0],[0.0]],
        "quotes":(0..4).map(|_| vec![json!({"open":10.0,"close":10.0,"pre_close":10.0,"volume":10000.0})]).collect::<Vec<_>>(),
        "target_event_dates":[days[0],days[1],days[2]],"dividends":[],
        "cost_bps":5,"item_id":"fixture","initial_cash":3000.0,"execution_lag":1
    })).unwrap();
    let day = |i:usize, nav:f64, cash:f64, positions:i64, fee:f64, turnover:f64, prior:f64, open:f64, available:f64| {
        json!({"trade_date":days[i],"item_id":"fixture","cost_bps":5,"window_id":"full_cost5","nav_cny":nav,"nav":nav/3000.0,
            "cash_cny":cash,"cash_weight":cash/nav,"receivable_cny":0.0,"position_count":positions,
            "commission_cny":fee,"turnover":turnover,"daily_return":nav/prior-1.0,
            "open_nav_cny":open,"cash_available_at_open_cny":available})
    };
    let order = |i:usize, signal:usize, side:&str, requested:i64, filled:i64, fee:f64, cash:f64| {
        json!({"trade_date":days[i],"signal_date":days[signal],"ts_code":"A","side":side,
            "requested_shares":requested,"filled_shares":filled,"cost_bps":5,"item_id":"fixture","window_id":"full_cost5",
            "commission_cny":fee,"execution_price":10.0,"cash_after":cash,
            "reason":if filled==requested {"filled"} else if filled==0 {"missing_open_or_zero_volume"} else {"partial_cash_or_lot_constraint"}})
    };
    let holding = |i:usize, shares:i64, nav:f64| json!({"trade_date":days[i],"ts_code":"A",
        "item_id":"fixture","cost_bps":5,"window_id":"full_cost5","shares":shares,
        "market_value_cny":shares as f64*10.0,"weight":shares as f64*10.0/nav});
    let daily = vec![day(0,3000.0,3000.0,0,0.0,0.0,3000.0,3000.0,3000.0),
        day(1,2994.6,994.6,1,5.4,2000.0/3000.0,3000.0,3000.0,3000.0),
        day(2,2989.2,2989.2,0,5.4,2000.0/2994.6,2994.6,2994.6,994.6),
        day(3,2989.2,2989.2,0,0.0,0.0,2989.2,2989.2,2989.2)];
    let orders = vec![order(1,0,"buy",200,200,5.4,994.6),order(2,1,"sell",-200,-200,5.4,2989.2)];
    assert!(aer_ledger_audit::audit_rows(&input,&daily,&orders,&[holding(1,200,2994.6)],&[],&[]).is_ok());

    let partial_daily = vec![daily[0].clone(),daily[1].clone(),
        day(2,2989.4,1989.4,1,5.2,1000.0/2994.6,2994.6,2994.6,994.6),
        day(3,2984.2,2984.2,0,5.2,1000.0/2989.4,2989.4,2989.4,1989.4)];
    let partial_orders = vec![orders[0].clone(),order(2,1,"sell",-200,-100,5.2,1989.4),
        order(3,2,"sell",-100,-100,5.2,2984.2)];
    assert_eq!(aer_ledger_audit::audit_rows(&input,&partial_daily,&partial_orders,
        &[holding(1,200,2994.6),holding(2,100,2989.4)],&[],&[]).unwrap_err(),"aer_audit_execution");

    let mut blocked = input.clone();
    blocked.quotes[2][0].volume = Some(0.0);
    let blocked_daily = vec![daily[0].clone(),daily[1].clone(),
        day(2,2994.6,994.6,1,0.0,0.0,2994.6,2994.6,994.6),
        day(3,2989.2,2989.2,0,5.4,2000.0/2994.6,2994.6,2994.6,994.6)];
    let blocked_orders = vec![orders[0].clone(),order(2,1,"sell",-200,0,0.0,994.6),
        order(3,2,"sell",-200,-200,5.4,2989.2)];
    assert!(aer_ledger_audit::audit_rows(&blocked,&blocked_daily,&blocked_orders,
        &[holding(1,200,2994.6),holding(2,200,2994.6)],&[],&[]).is_ok());
}

#[test]
#[ignore = "requires frozen AER market and previously written engineering tables"]
fn audit_frozen_aer_ledger() {
    let engineering = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let table_root = fs::canonicalize(PathBuf::from(std::env::var("QR_AER_AUDIT_TABLE_ROOT").unwrap())).unwrap();
    assert!(table_root.starts_with(&engineering));
    let receipt_path = std::env::var_os("QR_AER_AUDIT_RECEIPT").map(PathBuf::from)
        .unwrap_or_else(|| table_root.join("receipt.json"));
    let raw = fs::read(receipt_path).unwrap();
    assert_eq!(wire::sha256(&raw),std::env::var("QR_AER_AUDIT_RECEIPT_SHA").unwrap());
    let receipt = wire::parse(&raw).unwrap();
    let plan_raw = fs::read(std::env::var("QR_AER_AUDIT_PLAN").unwrap()).unwrap();
    assert_eq!(wire::sha256(&plan_raw),std::env::var("QR_AER_AUDIT_PLAN_SHA").unwrap());
    let plan = wire::parse(&plan_raw).unwrap();
    let id = std::env::var("QR_AER_AUDIT_ACCOUNT_ID").unwrap();
    let account = match receipt["accounts"].as_array() {
        Some(rows) => {
            let matches: Vec<_> = rows.iter().filter(|a| a["computation_id"] == id).collect();
            assert_eq!(matches.len(), 1);
            matches[0]
        },
        None => &receipt,
    };
    let role = account["role"].as_str().unwrap_or("candidate");
    let scenario = account["scenario"].as_str().unwrap_or("normal");
    let blas = || aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let input = if plan["runner"] == "aer_reconstruction" {
        let (formation, contract) = aer_formation::from_plan(&plan,&blas()).unwrap();
        aer_market::account_input(&plan,&contract,&formation,role,scenario,&id).unwrap()
    } else if let Some(path) = std::env::var_os("QR_AER_AUDIT_WITNESSES") {
        let raw = fs::read(path).unwrap();
        assert_eq!(wire::sha256(&raw), std::env::var("QR_AER_AUDIT_WITNESS_SHA").unwrap());
        let spec = wire::parse(&raw).unwrap();
        let case = spec["cases"].as_array().unwrap().iter().find(|case| case["account"]["computation_id"] == id).unwrap();
        assert_eq!(case["plan"]["sha256"], wire::sha256(&plan_raw));
        let mut wrong_account = case["account"].clone();
        wrong_account["cohort"] = json!("other-cohort");
        assert!(aer_historical_witness::account(&plan,&case["target"],&case["manifest"],&wrong_account).is_err());
        let mut wrong_targets = case["target"].clone();
        wrong_targets["sha256"] = json!("0".repeat(64));
        assert!(aer_historical_witness::account(&plan,&wrong_targets,&case["manifest"],&case["account"]).is_err());
        aer_historical_witness::account(&plan,&case["target"],&case["manifest"],&case["account"]).unwrap()
    } else {
        assert_eq!(role, "candidate");
        aer_core_market::candidate(&plan,scenario,&id,&blas()).unwrap()
    };
    let mut compared_target_values = None;
    if let Some(member) = account["tables"].get("frozen_targets") {
        let mut reference = member.clone();
        reference["path"] = json!(table_root.join("frozen_targets.parquet"));
        let (dates,codes,weights) = aer_historical_witness::targets(&reference).unwrap();
        assert_eq!(codes,input.codes);
        assert_eq!(dates.len(),input.sessions.len());
        let mut cells = 0;
        for ((day,expected),(session,actual)) in dates.iter().zip(&weights).zip(input.sessions.iter().zip(&input.targets)) {
            let date = chrono::DateTime::<chrono::Utc>::from_timestamp(day/1_000_000_000,0).unwrap();
            assert_eq!(&date.date_naive().to_string(),session);
            assert!(expected.iter().map(|v| v.to_bits()).eq(actual.iter().map(|v| v.to_bits())));
            cells += expected.len();
        }
        compared_target_values = Some(cells);
    }
    let started = Instant::now();
    let audit = aer_ledger_audit::audit(&input,&table_root,&account["tables"]).expect("independent ledger audit failed");
    let proof = json!({"schema":"qr-aer-ledger-audit-proof-v1","environment":"engineering",
        "plan_sha256":wire::hash(&plan).unwrap(),"table_receipt_sha256":wire::sha256(&raw),
        "account_id":input.item_id,"audit":audit,"compared_target_values":compared_target_values,"wall_seconds":started.elapsed().as_secs_f64()});
    if let Some(output) = std::env::var_os("QR_AER_AUDIT_OUTPUT") {
        let output = PathBuf::from(output);
        assert!(fs::canonicalize(output.parent().unwrap()).unwrap().starts_with(&engineering));
        let mut file = OpenOptions::new().write(true).create_new(true).open(output).unwrap();
        file.write_all(wire::canonical(&proof).unwrap().as_bytes()).unwrap();
    }
    println!("{}",wire::canonical(&proof).unwrap());
}

#[test]
fn etf_pre_open_audit_rejects_open_sized_quantity_and_honors_halts() {
    let quote = json!({"open":10.5,"close":11.2,"pre_close":10.0,"volume":0.0});
    let mut input: etf_account::Input = serde_json::from_value(json!({
        "opening_clock":"pre_open_v2","sessions":["2024-01-02","2024-01-03","2024-01-04"],
        "codes":["A","B"],"quotes":[[quote,quote],[quote,quote],[quote,quote]],
        "targets":[[1.0,0.0],[0.0,1.0],[0.0,1.0]],"target_event_dates":["2024-01-02","2024-01-03"],
        "dividends":[],"cost_bps":5,"execution_lag":1,"initial_cash":10000.0,"item_id":"clock"
    })).unwrap();
    input.quotes[2][1].open = Some(9.5);
    let result = serde_json::to_value(etf_account::replay(&input).unwrap()).unwrap();
    assert!(audit_split_book(&input,None,&result).is_ok());
    assert_eq!(result["order_ledger"][0]["requested_shares"],1000);
    assert_eq!(result["order_ledger"][2]["requested_shares"],900);
    let mut tampered = result;
    tampered["order_ledger"][2]["requested_shares"] = json!(1100);
    assert!(audit_split_book(&input,None,&tampered).is_err());
    let mut raw = serde_json::to_value(input).unwrap();
    let mark = json!({"eligible":true,"valuation_open":10.5,"valuation_close":11.2});
    raw["session"] = json!({"clock":"scheduled_0930","marks":[[mark,mark],[mark,mark],[mark,mark]]});
    raw["session"]["marks"][2][1]["eligible"] = json!(false);
    let halted: etf_account::Input = serde_json::from_value(raw).unwrap();
    let book = serde_json::to_value(etf_account::replay(&halted).unwrap()).unwrap();
    assert_eq!(book["order_ledger"].as_array().unwrap().len(),2);
    assert!(audit_split_book(&halted,None,&book).is_ok());
}
