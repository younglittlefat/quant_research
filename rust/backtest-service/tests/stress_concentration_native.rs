#[allow(dead_code)]
#[path = "../src/metrics.rs"]
mod metrics;

use chrono::NaiveDate;
use metrics::stress_concentration::{concentration, ConcentrationError, InstrumentPnl, SessionPnl};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};

fn date(day: &str) -> NaiveDate {
    day.parse().unwrap()
}

#[test]
fn annual_profit_denominator_tie_break_and_funded_withdrawals() {
    let sessions = [
        ("2024-12-30", 110.0, 0.0, 0.1),
        ("2024-12-31", 94.5, 10.0, -0.05),
        ("2025-01-02", 87.5, 0.0, 87.5 / 94.5 - 1.0),
        ("2026-01-02", 87.5, 0.0, 0.0),
    ]
    .map(
        |(day, ending_nav, paid_withdrawal, daily_return)| SessionPnl {
            trade_date: date(day),
            ending_nav,
            paid_withdrawal,
            daily_return,
        },
    );
    let attribution = [
        (0, "C", 3.0),
        (0, "B", -2.0),
        (0, "C", 3.0),
        (0, "A", 6.0),
        (1, "B", -5.5),
        (2, "B", -7.0),
    ]
    .map(|(i, instrument, amount)| InstrumentPnl {
        trade_date: sessions[i].trade_date,
        instrument: Some(instrument),
        amount,
    });

    let actual = serde_json::to_value(concentration(&sessions, &attribution).unwrap()).unwrap();
    assert_eq!(
        actual,
        json!({"status":"available","years":{
            "2024":{"top_profitable_instrument":"A","share_of_positive_pnl":0.5,
                "positive_pnl":12.0,"net_pnl":4.5,"largest_absolute_share":7.5/19.5},
            "2025":{"top_profitable_instrument":null,"share_of_positive_pnl":null,
                "positive_pnl":0.0,"net_pnl":-7.0,"largest_absolute_share":1.0},
            "2026":{"top_profitable_instrument":null,"share_of_positive_pnl":null,
                "positive_pnl":0.0,"net_pnl":0.0,"largest_absolute_share":null}
        }})
    );
}

#[test]
fn rejects_invalid_attribution_and_reconciles_each_day() {
    let sessions = [
        SessionPnl {
            trade_date: date("2025-01-02"),
            ending_nav: 100.0,
            paid_withdrawal: 0.0,
            daily_return: 0.0,
        },
        SessionPnl {
            trade_date: date("2025-01-03"),
            ending_nav: 100.0,
            paid_withdrawal: 0.0,
            daily_return: 0.0,
        },
    ];
    let first = InstrumentPnl {
        trade_date: sessions[0].trade_date,
        instrument: Some("ETF"),
        amount: 1.0,
    };
    let second = InstrumentPnl {
        trade_date: sessions[1].trade_date,
        amount: -1.0,
        ..first
    };
    assert_eq!(
        concentration(&sessions, &[first, second]),
        Err(ConcentrationError::UnreconciledPnl(first.trade_date))
    );
    for row in [
        InstrumentPnl {
            instrument: None,
            ..first
        },
        InstrumentPnl {
            amount: f64::NAN,
            ..first
        },
        InstrumentPnl {
            trade_date: date("2025-01-01"),
            ..first
        },
    ] {
        assert_eq!(
            concentration(&sessions, &[row]),
            Err(ConcentrationError::InvalidInstrumentAttribution)
        );
    }
    assert_eq!(
        concentration(&[sessions[0], sessions[0]], &[]),
        Err(ConcentrationError::InvalidStressCalendar)
    );
}

#[test]
#[ignore = "requires an explicitly supplied projection of verified historical ledgers"]
fn compare_with_signed_concentration() {
    let file = std::env::var("QR_RUST_TEST_STRESS_CONCENTRATION_PATH").unwrap();
    let expected_hash = std::env::var("QR_RUST_TEST_STRESS_CONCENTRATION_SHA256").unwrap();
    let bytes = std::fs::read(file).unwrap();
    assert_eq!(hex::encode(Sha256::digest(&bytes)), expected_hash);
    let fixture: Value = serde_json::from_slice(&bytes).unwrap();
    let accounts = fixture["accounts"].as_array().unwrap();
    assert!(!accounts.is_empty());
    let mut compared_fields = 0;
    for account in accounts {
        let sessions: Vec<_> = account["sessions"]
            .as_array()
            .unwrap()
            .iter()
            .map(|row| SessionPnl {
                trade_date: date(row[0].as_str().unwrap()),
                ending_nav: row[1].as_f64().unwrap(),
                paid_withdrawal: row[2].as_f64().unwrap(),
                daily_return: row[3].as_f64().unwrap(),
            })
            .collect();
        let attribution: Vec<_> = account["attribution"]
            .as_array()
            .unwrap()
            .iter()
            .map(|row| InstrumentPnl {
                trade_date: date(row[0].as_str().unwrap()),
                instrument: row[1].as_str(),
                amount: row[2].as_f64().unwrap(),
            })
            .collect();
        let result = concentration(&sessions, &attribution).unwrap();
        let actual = serde_json::to_value(result).unwrap();
        let expected = &account["expected"];
        assert_eq!(actual["status"], expected["status"]);
        let actual_years = actual["years"].as_object().unwrap();
        let expected_years = expected["years"].as_object().unwrap();
        assert_eq!(
            actual_years.keys().collect::<Vec<_>>(),
            expected_years.keys().collect::<Vec<_>>()
        );
        for (year, expected_row) in expected_years {
            for (field, value) in expected_row.as_object().unwrap() {
                let actual_field = &actual_years[year][field];
                match value.as_f64() {
                    Some(number) => assert_eq!(
                        actual_field.as_f64().unwrap().to_bits(),
                        number.to_bits(),
                        "role={}, {year} {field}",
                        account["role"]
                    ),
                    None => assert_eq!(
                        actual_field, value,
                        "role={}, {year} {field}",
                        account["role"]
                    ),
                }
                compared_fields += 1;
            }
        }
    }
    println!(
        "{} accounts, {compared_fields} annual fields",
        accounts.len()
    );
}
