mod attestation;
mod error;
mod http;
mod plan;
mod queue;
mod trend_ledger;
mod trend_replay;
mod wire;

use error::{Error, Result};
use std::{env, fs, path::Path};

fn settings(path: &str) -> Result<serde_json::Value> {
    let settings = wire::parse(&fs::read(path).map_err(|_| Error::bad("config_unavailable"))?)?;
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
        || !wire::text(&settings, "store_prefix").starts_with("qr_bt_eng_")
    {
        return Err(Error::bad("invalid_engineering_configuration"));
    }
    Ok(settings)
}

fn engineering(settings: &serde_json::Value) -> Result<queue::Store> {
    queue::Store::new(
        wire::text(settings, "store_prefix"),
        wire::text(settings, "environment"),
    )
}

fn usage() -> Error {
    Error::bad("invalid_arguments")
}

fn run() -> Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    match args
        .iter()
        .map(String::as_str)
        .collect::<Vec<_>>()
        .as_slice()
    {
        ["initialize", conf] => engineering(&settings(conf)?)?.initialize(),
        ["serve", conf, port] => {
            let settings = settings(conf)?;
            if settings.get("dividend_prepare").is_some() {
                return Err(Error::bad("dividend_preparation_requires_python_release"));
            }
            let port = port
                .parse::<u16>()
                .ok()
                .filter(|x| *x > 0)
                .ok_or_else(|| Error::bad("invalid_service_port"))?;
            let root = settings["plan_dir"].as_str().map(Path::new);
            let registry = plan::Registry::new(&settings["plans"], root)?;
            let api = http::Api::new(engineering(&settings)?, registry, &settings["tokens"])?;
            tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()
                .map_err(|_| Error::unavailable())?
                .block_on(http::serve(api, port))
        }
        ["retry", conf, run] if wire::run_id(run) => {
            let status = engineering(&settings(conf)?)?.retry(run)?;
            println!("{}", wire::canonical(&status)?);
            Ok(())
        }
        ["plans", release, filters @ ..] => {
            let plans = plan::list_release(Path::new(release), filters)?;
            println!("{}", wire::canonical(&plans)?);
            Ok(())
        }
        ["replay-trend", input, digest] => {
            let raw = fs::read(input).map_err(|_| Error::bad("trend_replay_input_unavailable"))?;
            let book = trend_replay::from_frozen_input(&raw, digest)?;
            println!("{}", wire::canonical(&book)?);
            Ok(())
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
                "qr-backtest initialize CONFIG | serve CONFIG PORT | retry CONFIG RUN_ID | \
                       (verify|reconcile-trend) RELEASE ENVELOPE RUN_ID TRIAL_ID DEFINITION_SHA256 | \
                       replay-trend INPUT SHA256 | plans RELEASE [--lane LANE] [--item ITEM] [--cohort COHORT]"
            );
        }
        std::process::exit(1);
    }
}
