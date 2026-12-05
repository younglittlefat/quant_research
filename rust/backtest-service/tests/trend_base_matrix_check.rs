//! Read-only validation of two frozen original TREND62 role matrices.
//! No account, financial signal, resume, queue or signing work runs here.
#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/trend_base.rs"] mod trend_base;
#[path = "../src/trend_signal.rs"] mod trend_signal;
#[path = "../src/trend_signal_cluster.rs"] mod trend_signal_cluster;
#[path = "../src/trend_signal_components.rs"] mod trend_signal_components;
#[path = "../src/trend_signal_csv.rs"] mod trend_signal_csv;
#[path = "../src/trend_signal_formation.rs"] mod trend_signal_formation;
#[path = "../src/trend_signal_momentum.rs"] mod trend_signal_momentum;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/trend_signal_source.rs"] mod trend_signal_source;
#[path = "../src/trend_signal_volatility.rs"] mod trend_signal_volatility;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/trend_replay.rs"] mod trend_replay;

use serde_json::json;
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

fn env(name: &str) -> String { std::env::var(name).unwrap_or_else(|_| panic!("missing {name}")) }

#[test]
#[ignore = "requires the two frozen historical plans and packet"]
fn validate_original_role_matrices() {
    let output = PathBuf::from(env("QR_TREND_MATRIX_OUTPUT"));
    let root = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205"))
        .expect("engineering root missing");
    let parent = fs::canonicalize(output.parent().expect("output parent missing")).expect("output parent missing");
    assert!(parent.starts_with(&root), "matrix proof outside engineering root");
    let start = Instant::now();
    let packet = fs::read(env("QR_TREND_MATRIX_PACKET")).expect("packet missing");
    let mut rows = Vec::new();
    for (cohort, key) in [("cash_start_2020","QR_TREND_MATRIX_PLAN_2020"),
                          ("continuous","QR_TREND_MATRIX_PLAN_CONTINUOUS")] {
        let raw = fs::read(env(key)).expect("plan missing");
        let plan = wire::parse(&raw).expect("plan JSON invalid");
        let workload_path = plan["execution"]["workload_ref"]["path"].as_str().expect("workload path missing");
        let workload = fs::read(workload_path).expect("workload missing");
        let scope = trend_replay::matrix::from_original(&plan,&packet,&workload).expect("original matrix rejected");
        assert_eq!(scope.cohort(),cohort);
        assert_eq!(scope.physical_accounts().len(),18);
        assert_eq!(scope.logical_accounts().len(),21);
        let mut changed = workload.clone();
        changed[0] ^= 1;
        assert!(trend_replay::matrix::from_original(&plan,&packet,&changed).is_err());
        let mut bad_plan = plan.clone();
        bad_plan["accounts"][0]["scenario"] = json!("unknown");
        assert!(trend_replay::matrix::from_original(&bad_plan,&packet,&workload).is_err());
        let physical: Vec<_> = scope.physical_accounts().iter().map(|job|
            json!({"role":job.role,"scenario":job.scenario,"delay":job.delay,"slippage_bps":job.slippage_bps})).collect();
        let aliases: Vec<_> = scope.logical_accounts().iter().filter(|item| item.role=="base:candidate").map(|item|
            json!({"role":item.role,"scenario":item.scenario,"physical":item.physical})).collect();
        rows.push(json!({"cohort":cohort,"plan_sha256":wire::hash(&plan).unwrap(),
            "workload_sha256":wire::sha256(&workload),"physical":physical,"aliases":aliases}));
    }
    let proof = json!({"schema":"qr-trend62-original-matrix-check-v1","status":"passed",
        "packet_sha256":wire::sha256(&packet),"matrices":rows,"wall_seconds":start.elapsed().as_secs_f64(),
        "scope":"read-only original plan/workload validation; no account or signal executed"});
    let mut file=OpenOptions::new().write(true).create_new(true).open(output).expect("output exists");
    file.write_all(serde_json::to_string(&proof).unwrap().as_bytes()).unwrap();
    file.write_all(b"\n").unwrap();
}
