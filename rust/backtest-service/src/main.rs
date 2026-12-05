mod aer_blas;
mod aer_capacity;
mod aer_evaluation;
mod aer_execution;
mod aer_formation;
mod aer_ledger_audit;
mod aer_market;
mod aer_selector;
mod attestation;
mod dividend_preparation;
mod dividend_core_signal;
mod dividend_definition;
mod error;
mod etf_account;
mod etf_account_tables;
mod http;
mod metrics;
mod native_sealing;
mod orders_interactive;
mod orders_admission;
mod orders_preparation;
mod parquet_output;
mod plan;
mod queue;
mod stock_cash_account;
mod strategy_order;
mod stock_order_formation;
mod stock_cash_ledger_audit;
mod stock_cash_market;
mod stock_cash_tables;
mod trend_base;
mod trend_base_evaluation;
mod trend_base_readback;
mod trend_base_tables;
mod trend_base_verify;
mod trend_ledger;
mod trend_replay;
mod trend_signal;
mod trend_signal_cluster;
mod trend_signal_components;
mod trend_signal_csv;
mod trend_signal_formation;
mod trend_signal_momentum;
mod trend_signal_rolling;
mod trend_signal_source;
mod trend_signal_volatility;
mod wire;
mod worker;
mod worker_aer;
mod worker_archive;
mod worker_audit;
mod worker_dividend;
mod worker_fire;
mod worker_orders;
mod trend_order_evaluation;
mod stock_order_evaluation;
mod worker_isolation;
mod worker_runners;
mod worker_signing;
mod worker_trend62;
mod worker_trend62_package;
#[cfg(test)]
mod worker_fixture;

use error::{Error, Result};
use std::{env, fs, path::Path, sync::Arc, time::Duration};
use ed25519_dalek::SigningKey;

fn settings(path: &str) -> Result<serde_json::Value> {
    let config = checked_file(Path::new(path))?;
    let settings = wire::parse(&fs::read(config).map_err(|_| Error::bad("config_unavailable"))?)?;
    check_service_settings(&settings, env::var("QR_STORAGE_BACKEND").as_deref() == Ok("offline"))?;
    Ok(settings)
}

fn check_service_settings(settings: &serde_json::Value, offline: bool) -> Result<()> {
    if offline { return Err(Error::bad("service_requires_central_storage")); }
    let allowed = [
        "schema",
        "environment",
        "store_prefix",
        "plans",
        "plan_dir",
        "tokens",
        "dividend_prepare",
    ];
    if !settings
        .as_object()
        .is_some_and(|m| m.keys().all(|k| allowed.contains(&k.as_str())))
        || settings["schema"] != "qr-backtest-service-v1"
        || settings["environment"] != "engineering"
        || !wire::engineering_prefix(wire::text(settings, "store_prefix"))
    {
        return Err(Error::bad("invalid_engineering_configuration"));
    }
    Ok(())
}

fn usage() -> Error {
    Error::bad("invalid_arguments")
}

fn build_id() -> Result<String> {
    let executable = env::current_exe().map_err(|_| Error::bad("build_identity_unavailable"))?;
    let bytes = fs::read(executable).map_err(|_| Error::bad("build_identity_unavailable"))?;
    Ok(wire::sha256(&bytes))
}

fn checked_file(path: &Path) -> Result<std::path::PathBuf> {
    if !path.is_absolute() || !fs::symlink_metadata(path).is_ok_and(|m|
        m.file_type().is_file() && !worker_isolation::is_link_or_reparse(&m)) {
        return Err(Error::bad("unsafe_worker_installation"));
    }
    path.canonicalize().map_err(|_| Error::bad("unsafe_worker_installation"))
}

/// Bind write-capable entry points to the operator's engineering installation,
/// its registered namespace, executable and NAS identity.
fn installation_identity(settings: &serde_json::Value, install: &serde_json::Value, build: &str) -> Result<()> {
    if install["schema"] != 1 || install["environment"] != "engineering"
        || install["environment"] != settings["environment"] || install["store_prefix"] != settings["store_prefix"]
        || install["build_sha256"] != build {
        return Err(Error::bad("invalid_worker_installation"));
    }
    Ok(())
}

fn engineering(settings: &serde_json::Value, config: &str) -> Result<(queue::Store, serde_json::Value)> {
    let config = checked_file(Path::new(config))?;
    if config.file_name().and_then(|v| v.to_str()) != Some("config.json") {
        return Err(Error::bad("unsafe_worker_installation"));
    }
    let release = config.parent().ok_or_else(|| Error::bad("unsafe_worker_installation"))?;
    let executable = env::current_exe().and_then(fs::canonicalize).map_err(|_| Error::bad("build_identity_unavailable"))?;
    if executable.parent() != Some(release) { return Err(Error::bad("unsafe_worker_installation")); }
    let path = checked_file(&release.join("installation.json"))?;
    if path.parent() != Some(release) { return Err(Error::bad("unsafe_worker_installation")); }
    let install = wire::parse(&fs::read(path).map_err(|_| Error::bad("installation_unavailable"))?)?;
    installation_identity(settings, &install, &build_id()?)?;
    if let Some(dir) = settings["plan_dir"].as_str() {
        let plans = Path::new(dir);
        if !plans.is_absolute() || plans.canonicalize().ok().as_deref() != Some(release.join("plans").as_path()) {
            return Err(Error::bad("unsafe_plan_directory"));
        }
    }
    let archive = Path::new(wire::text(&install, "archive_root"));
    let root = worker_isolation::register_engineering_root(wire::text(&install, "store_prefix"), archive,
        &install["rust_engineering_root_identity"])?;
    let work = Path::new(wire::text(&install, "work_root"));
    if !work.is_absolute() || !fs::symlink_metadata(work).is_ok_and(|m|
        m.file_type().is_dir() && !worker_isolation::is_link_or_reparse(&m))
        || work.canonicalize().ok() != archive.canonicalize().ok().map(|r| r.join("runs")) {
        return Err(Error::bad("invalid_worker_archive_root"));
    }
    let store = queue::Store::new(wire::text(&install, "store_prefix"), wire::text(&install, "environment"))?
        .bind_engineering_root(root, archive)?;
    Ok((store, install))
}

/// Explicit setup is available only for fresh isolated Rust fixtures. Serving
/// and processing an existing installation never invoke setup.
fn isolated_setup(prefix: &str, archive: &Path) -> bool {
    prefix.strip_prefix("qr_bt_eng_rust_").is_some_and(|suffix| suffix.len() > 1)
        && archive.components().any(|part| part.as_os_str().to_string_lossy().eq_ignore_ascii_case("tests"))
}

fn run_worker(config: &str, release: &str, once: bool) -> Result<()> {
    let release = Path::new(release);
    if !release.is_absolute() || !fs::symlink_metadata(release).is_ok_and(|m|
        m.file_type().is_dir() && !worker_isolation::is_link_or_reparse(&m)) {
        return Err(Error::bad("unsafe_worker_installation"));
    }
    let release = release.canonicalize().map_err(|_| Error::bad("unsafe_worker_installation"))?;
    let config_path = checked_file(Path::new(config))?;
    if config_path.parent() != Some(release.as_path()) || config_path.file_name().and_then(|v| v.to_str()) != Some("config.json") {
        return Err(Error::bad("unsafe_worker_installation"));
    }
    let settings = settings(config)?;
    let (store, install) = engineering(&settings, config)?;
    let build = wire::text(&install, "build_sha256");
    let archive = Path::new(wire::text(&install, "archive_root"));
    let work = Path::new(wire::text(&install, "work_root"));
    let work = work.canonicalize().map_err(|_| Error::bad("invalid_worker_settings"))?;
    let key_id = wire::text(&install, "key_id");
    if !wire::token(key_id) { return Err(Error::bad("invalid_worker_settings")); }
    let key_path = checked_file(Path::new(wire::text(&install, "key_file")))?;
    let key_hex = fs::read_to_string(key_path).map_err(|_| Error::bad("invalid_worker_signing_key"))?;
    let mut secret = [0u8; 32];
    hex::decode_to_slice(key_hex.trim(), &mut secret).map_err(|_| Error::bad("invalid_worker_signing_key"))?;
    let key = SigningKey::from_bytes(&secret);
    secret.fill(0);
    if hex::encode(key.verifying_key().as_bytes()) != wire::text(&install, "public_key_hex") {
        return Err(Error::bad("invalid_worker_signing_key"));
    }
    let root = settings["plan_dir"].as_str().map(Path::new);
    let registry = plan::Registry::new(&settings["plans"], root)?;
    let store = Arc::new(store);
    let archive = worker_archive::Archive::new(archive, Arc::clone(&store))?;
    let installation_path = release.join("installation.json");
    let worker = worker::NormalWorker { store:&store, registry:&registry, archive:&archive, work_root:&work,
        installation_path:&installation_path, installation:&install, build, signer:&key };
    if once {
        let result = worker.step()?;
        let output = result.as_ref().map(queue::status).unwrap_or_else(|| serde_json::json!({"state":"idle"}));
        println!("{}", wire::canonical(&output)?);
        return Ok(());
    }
    loop {
        match worker.step() {
            Ok(Some(job)) => {
                if wire::text(&job, "state").ends_with("_failed") {
                    eprintln!("worker: run {} ended in {}: {}", wire::text(&job, "run_id"),
                        wire::text(&job, "state"), wire::text(&job, "failure"));
                }
                continue;
            },
            Ok(None) => (),
            Err(error) => eprintln!("worker: {}", error.code),
        }
        std::thread::sleep(Duration::from_secs(2));
    }
}

fn run() -> Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    match args
        .iter()
        .map(String::as_str)
        .collect::<Vec<_>>()
        .as_slice()
    {
        ["internal-engineering-audit", installation] => worker_audit::child(Path::new(installation)),
        ["internal-engineering-replay", installation] => worker_audit::replay_child(Path::new(installation)),
        ["build-id"] => {
            println!("{}", wire::canonical(&serde_json::json!({"build_sha256":build_id()?}))?);
            Ok(())
        }
        ["worker", conf, release] => run_worker(conf, release, false),
        ["worker-once", conf, release] => run_worker(conf, release, true),
        ["initialize", conf] => {
            let settings = settings(conf)?;
            if !wire::text(&settings, "store_prefix").starts_with("qr_bt_eng_rust_") {
                return Err(Error::bad("initialize_requires_isolated_fixture"));
            }
            let (store, install) = engineering(&settings, conf)?;
            if !isolated_setup(wire::text(&install, "store_prefix"), Path::new(wire::text(&install, "archive_root"))) {
                return Err(Error::bad("initialize_requires_isolated_fixture"));
            }
            store.initialize()
        }
        ["serve", conf, port] => {
            let settings = settings(conf)?;
            let port = port
                .parse::<u16>()
                .ok()
                .filter(|x| *x > 0)
                .ok_or_else(|| Error::bad("invalid_service_port"))?;
            let root = settings["plan_dir"].as_str().map(Path::new);
            let registry = plan::Registry::new(&settings["plans"], root)?;
            let (store, install) = engineering(&settings, conf)?;
            if install["port"].as_u64() != Some(port as u64) { return Err(Error::bad("invalid_worker_installation")); }
            let release = checked_file(Path::new(conf))?.parent().ok_or_else(|| Error::bad("invalid_worker_installation"))?.to_path_buf();
            let mut api = http::Api::new(store, registry, &settings["tokens"], wire::text(&install, "build_sha256"), release)?;
            if settings["plan_dir"].is_string() {
                api = api.with_orders(Path::new(wire::text(&install,"archive_root")),wire::text(&install,"build_sha256"))?;
            }
            if settings.get("dividend_prepare").is_some() {
                api = api.with_dividend(&settings, Path::new(wire::text(&install, "archive_root")),
                    wire::text(&install, "build_sha256"))?;
            }
            tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()
                .map_err(|_| Error::unavailable())?
                .block_on(http::serve(api, port))
        }
        ["retry", _, _] => Err(Error::bad("retry_not_in_scope")),
        ["plans", release, filters @ ..] => {
            let installation = checked_file(&Path::new(release).join("installation.json"))?;
            let installed = wire::parse(&fs::read(installation).map_err(|_| Error::bad("installation_unavailable"))?)?;
            if installed["build_sha256"] != build_id()? { return Err(Error::bad("approved_build_differs")); }
            let plans = plan::list_release(Path::new(release), filters, |plan| worker::complete_runner_available(plan))?;
            println!("{}", wire::canonical(&plans)?);
            Ok(())
        }
        ["replay-trend", input, digest] => {
            let raw = fs::read(input).map_err(|_| Error::bad("trend_replay_input_unavailable"))?;
            let book = trend_replay::from_frozen_input(&raw, digest)?;
            println!("{}", wire::canonical(&book)?);
            Ok(())
        }
        ["replay-order-days", input, digest] => orders_interactive::run(Path::new(input), digest),
        ["replay-trend-days", input, digest] => orders_interactive::run_trend(Path::new(input), digest),
        ["form-target-orders", input, digest] => {
            let bytes = fs::read(checked_file(Path::new(input))?).map_err(|_| Error::bad("formation_input_unavailable"))?;
            if wire::sha256(&bytes) != *digest { return Err(Error::bad("formation_input_sha256_differs")); }
            let orders = worker_orders::form_target_orders(&bytes)?;
            println!("{}", wire::canonical(&serde_json::to_value(orders).map_err(|_| Error::bad("invalid_order_batch"))?)?);
            Ok(())
        }
        ["form-stock-orders", input, digest, output] =>
            stock_order_formation::freeze_projected(Path::new(input), digest, Path::new(output)),
        [command @ ("form-aer-orders" | "form-dividend-core-orders"), release, trial, definition, output] => {
            let release = Path::new(release);
            let plan_file = plan::plan_filename(trial, definition)?;
            let path = checked_file(&release.join("plans").join(plan_file))?;
            let plan = wire::parse(&fs::read(path).map_err(|_| Error::bad("plan_unavailable"))?)?;
            if plan["trial_id"] != *trial || plan["definition_sha256"] != *definition {
                return Err(Error::bad("invalid_plan_identity"));
            }
            if *command == "form-aer-orders" {
                aer_execution::freeze_orders(&plan, release, Path::new(output))
            } else {
                worker_dividend::freeze_orders(&plan, release, Path::new(output))
            }
        }
        [command @ ("verify" | "reconcile-trend"), release, envelope, run, trial, definition] => {
            let envelope =
                wire::parse(&fs::read(envelope).map_err(|_| Error::bad("envelope_unavailable"))?)?;
            let proof = attestation::verify(
                Path::new(release),
                envelope,
                run,
                trial,
                definition,
                *command == "reconcile-trend",
            )?;
            println!("{}", wire::canonical(&proof)?);
            Ok(())
        }
        _ => Err(usage()),
    }
}

fn main() {
    if let Err(err) = run() {
        eprintln!("{err}");
        if err.code == "invalid_arguments" {
            eprintln!(
                "qr-backtest build-id | worker[-once] CONFIG RELEASE | initialize CONFIG | serve CONFIG PORT | \
                       (verify|reconcile-trend) RELEASE ENVELOPE RUN_ID TRIAL_ID DEFINITION_SHA256 | \
                       replay-trend INPUT SHA256 | replay-order-days INPUT SHA256 | +                       plans RELEASE [--lane LANE] [--item ITEM] [--cohort COHORT]"
            );
        }
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn serving_accepts_existing_engineering_namespaces_but_setup_is_isolated() {
        let mut config = json!({"schema":"qr-backtest-service-v1", "environment":"engineering",
            "store_prefix":"qr_bt_eng_rust_test_", "plans":[], "tokens":{}});
        assert!(check_service_settings(&config, false).is_ok());
        assert_eq!(check_service_settings(&config, true).unwrap_err().code, "service_requires_central_storage");
        let fixture = Path::new(r"\\fnos\archive\tests\fixture");
        for prefix in ["qr_bt_eng_", "qr_bt_eng_salvage_"] {
            config["store_prefix"] = json!(prefix);
            assert!(check_service_settings(&config, false).is_ok());
            assert!(!isolated_setup(prefix, fixture));
        }
        assert!(!isolated_setup("qr_bt_eng_rust_fixture_", Path::new(r"\\fnos\archive\retained")));
        #[cfg(windows)]
        assert!(isolated_setup("qr_bt_eng_rust_fixture_", fixture));
        for prefix in ["qr_production_", "qr_bt_eng_rust", "qr_bt_eng_bad-_"] {
            config["store_prefix"] = json!(prefix);
            assert_eq!(check_service_settings(&config, false).unwrap_err().code, "invalid_engineering_configuration");
        }
    }

    #[test]
    fn installation_must_match_config_and_executable_build() {
        let settings = json!({"environment":"engineering", "store_prefix":"qr_bt_eng_rust_fixture_"});
        let install = json!({"schema":1,"environment":"engineering","store_prefix":settings["store_prefix"],
            "build_sha256":"b".repeat(64)});
        assert!(installation_identity(&settings, &install, &"b".repeat(64)).is_ok());
        assert_eq!(installation_identity(&settings, &install, &"c".repeat(64)).unwrap_err().code, "invalid_worker_installation");
        let mut other = install.clone(); other["store_prefix"] = json!("qr_bt_eng_rust_other_");
        assert_eq!(installation_identity(&settings, &other, &"b".repeat(64)).unwrap_err().code, "invalid_worker_installation");
    }
}
