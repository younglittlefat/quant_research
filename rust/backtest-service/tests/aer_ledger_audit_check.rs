//! Independent audit of existing engineering Parquet; no account is run here.
#![cfg(windows)]

#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_selector.rs"] mod aer_selector;
#[path = "../src/aer_formation.rs"] mod aer_formation;
#[path = "../src/etf_account.rs"] mod etf_account;
#[path = "../src/aer_market.rs"] mod aer_market;
#[path = "../src/aer_core_signal.rs"] mod aer_core_signal;
#[path = "../src/aer_core_market.rs"] mod aer_core_market;
#[path = "../src/aer_historical_witness.rs"] mod aer_historical_witness;
#[path = "../src/aer_ledger_audit.rs"] mod aer_ledger_audit;

use serde_json::{json, Value};
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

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
