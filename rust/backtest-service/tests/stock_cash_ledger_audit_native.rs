#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"]
mod stock_cash_account;
#[path = "../src/parquet_output.rs"]
mod parquet_output;
#[path = "../src/stock_cash_tables.rs"]
mod stock_cash_tables;
#[path = "../src/stock_cash_ledger_audit.rs"]
mod stock_cash_ledger_audit;

use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use stock_cash_account::Input;
use stock_cash_ledger_audit::{audit, TableRef};

fn evidence() -> PathBuf {
    PathBuf::from(std::env::var_os("STOCK_CASH_AUDIT_EVIDENCE").unwrap())
}

fn fixture(directory: &Path) -> (Input, BTreeMap<String, TableRef>) {
    let input =
        serde_json::from_slice(&std::fs::read(directory.join("input.json")).unwrap()).unwrap();
    let refs =
        serde_json::from_slice(&std::fs::read(directory.join("refs.json")).unwrap()).unwrap();
    (input, refs)
}

#[test]
#[ignore = "requires pre-frozen synthetic persisted Parquet books"]
fn audits_the_frozen_stock_cash_books_without_replaying_them() {
    let root = evidence();
    let mut reports: BTreeMap<&str, Value> = BTreeMap::new();
    for name in [
        "account-1",
        "account-2",
        "account-3",
        "account-5",
        "account-6",
        "account-7",
        "account-fifo-mixed",
        "account-fifo-legacy",
        "account-sizing-competition",
    ] {
        let files = root.join(name);
        let (contract, refs) = fixture(&files);
        let report = audit(&contract, &files, &refs).unwrap_or_else(|err| panic!("{name}: {err}"));
        assert_eq!(report.status, "passed");
        assert!(report.sessions >= 5 && report.checks > 100);
        assert_eq!(
            report.sessions,
            report.sized_sessions
                + report.sizing_skipped_reserve_sessions
                + report.sizing_skipped_tax_aware_sessions,
            "{name}"
        );
        match name {
            "account-1" => {
                assert_eq!(report.sizing_skipped_reserve_sessions, 1);
                assert_eq!(report.sized_orders, report.orders - 1);
            }
            "account-5" => {
                assert_eq!(report.sizing_skipped_tax_aware_sessions, report.sessions);
                assert_eq!(report.sized_orders, 0);
            }
            _ => assert_eq!(report.sized_orders, report.orders, "{name}"),
        }
        reports.insert(name, json!(report));
    }
    std::fs::write(
        root.join("audit-reports.json"),
        serde_json::to_vec_pretty(&reports).unwrap(),
    )
    .unwrap();
}

#[test]
#[ignore = "requires frozen mutations of synthetic persisted Parquet books"]
fn rejects_changed_bytes_and_rehashed_financial_forgery() {
    let root = evidence();
    let mut outcomes = BTreeMap::new();
    for (name, expected, detail) in [
        ("tampered-digest", "stock_cash_audit_reference", "orders"),
        (
            "tampered-fee",
            "stock_cash_audit_financial_mismatch",
            "source transaction fee",
        ),
        (
            "tampered-action",
            "stock_cash_audit_financial_mismatch",
            "corporate action cash",
        ),
        ("tampered-tax", "stock_cash_audit_tax", "tax collection"),
        (
            "tampered-position",
            "stock_cash_audit_positions",
            "share movements",
        ),
        (
            "tampered-fifo-acquired",
            "stock_cash_audit_tax",
            "FIFO sold lot identity",
        ),
        (
            "tampered-fifo-missing-zero",
            "stock_cash_audit_tax",
            "FIFO tax row count",
        ),
        (
            "tampered-fifo-legacy-basis",
            "stock_cash_audit_tax",
            "per-share dividend basis",
        ),
        (
            "tampered-fifo-liquidation",
            "stock_cash_audit_tax",
            "hypothetical liquidation tax",
        ),
        (
            "tampered-sizing-requested",
            "stock_cash_audit_sizing",
            "512010.SH: requested quantity differs",
        ),
        (
            "tampered-sizing-fill",
            "stock_cash_audit_sizing",
            "512010.SH: filled quantity 4900 differs from 5000",
        ),
        (
            "tampered-sizing-zero",
            "stock_cash_audit_sizing",
            "512010.SH: filled quantity 0 differs from 5000",
        ),
        (
            "tampered-sizing-sequence",
            "stock_cash_audit_sizing",
            "688001.SH: ordinary order sequence differs",
        ),
    ] {
        let files = root.join(name);
        let (contract, refs) = fixture(&files);
        let error = audit(&contract, &files, &refs).unwrap_err();
        assert_eq!(error.code, expected, "{name}: {error}");
        assert!(error.detail.contains(detail), "{name}: {error}");
        outcomes.insert(name, json!({"code":error.code,"detail":error.detail}));
    }
    std::fs::write(
        root.join("tamper-results.json"),
        serde_json::to_vec_pretty(&outcomes).unwrap(),
    )
    .unwrap();
}
