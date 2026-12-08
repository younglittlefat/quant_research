//! Route operator-registered native plan versions to their execution adapters.
use crate::{error::{Error, Result}, native_sealing, plan, trend_replay, wire, worker,
    worker_aer, worker_dividend, worker_fire, worker_orders, worker_trend62, worker_trend62_package};
use serde_json::Value;
use std::path::Path;

#[derive(Clone, Copy)]
pub(crate) enum NativeRunner {
    HistoricalTrend,
    RegisteredTrend,
    HistoricalFire,
    RegisteredFire,
    CashOrders,
    AerReconstruction,
    DividendCore,
}

impl NativeRunner {
    pub(crate) fn select(plan: &Value) -> Result<Self> {
        plan::check_plan(plan)?;
        match (wire::text(plan, "runner"), wire::text(&plan["execution"], "schema")) {
            ("historical", worker_trend62::SCHEMA) => Ok(Self::HistoricalTrend),
            ("historical", "historical_campaign_replay_v1") if worker_trend62::supports_registered(plan) => Ok(Self::RegisteredTrend),
            ("historical", worker_fire::SCHEMA) if worker_fire::supports(plan) => Ok(Self::HistoricalFire),
            ("historical", worker_fire::REGISTERED_SCHEMA) if worker_fire::supports_registered(plan) => Ok(Self::RegisteredFire),
            ("historical", worker_orders::SCHEMA) if worker_orders::supports(plan) => Ok(Self::CashOrders),
            ("aer_reconstruction", worker_aer::SCHEMA) if worker_aer::supports(plan) => Ok(Self::AerReconstruction),
            ("dividend_core_satellite", _) if worker_dividend::supports(plan) => Ok(Self::DividendCore),
            _ => Err(Error::new("runner_not_migrated", 503)),
        }
    }

    /// Validate before claiming the job and produce the old signed envelope
    /// when the route requires an authoritative historical comparison.
    pub(crate) fn prepare(self, plan: &Value, release: &Path) -> Result<Value> {
        match self {
            Self::HistoricalTrend => {
                let (_, original) = worker_trend62::prepare(plan, release)?;
                original.for_plan(plan)
            }
            Self::RegisteredTrend => worker_trend62::registered_origin(plan),
            Self::HistoricalFire => {
                let original = worker_fire::preflight(plan, release)?;
                original.for_plan(plan)
            }
            Self::RegisteredFire => {
                worker_fire::validate_registered(plan)?;
                worker_fire::registered_origin(plan)
            }
            Self::CashOrders => worker_orders::preflight(plan,release),
            Self::AerReconstruction => worker_aer::preflight(plan, release),
            Self::DividendCore => {
                worker_dividend::prepare(plan, release)?;
                worker_dividend::origin(plan)
            }
        }
    }

    pub(crate) fn replay(self, plan: &Value, release: &Path, origin: &Value, output: &Path, markets: &mut crate::worker_orders::MarketCache) -> Result<Value> {
        match self {
            Self::HistoricalTrend => {
                let scope = worker_trend62::prepare_replay(plan, release, origin)?;
                worker_trend62::replay(&scope, plan, output)
            }
            Self::RegisteredTrend => worker_trend62::replay_registered(plan, origin, output),
            Self::HistoricalFire => worker_fire::prepare_replay(plan, release, origin)?.replay(plan, output),
            Self::RegisteredFire => worker_fire::replay_registered(plan, origin, output),
            Self::CashOrders => worker_orders::replay_cached(plan,release,origin,output,markets),
            Self::AerReconstruction => worker_aer::replay(plan, release, origin, output),
            Self::DividendCore => {
                if *origin != worker_dividend::origin(plan)? { return Err(Error::bad("invalid_dividend_origin")); }
                worker_dividend::prepare(plan, release)?.replay(plan, output)
            }
        }
    }

    pub(crate) fn audit(self, packet: &Value, release: &Path, source: &Path, destination: &Path, markets: &mut crate::worker_orders::MarketCache) -> Result<(Value, Value)> {
        let plan = &packet["plan"];
        let files = &packet["replay_files"];
        match self {
            Self::HistoricalTrend => {
                let audited = worker_trend62::audit(plan, release, &packet["origin"], source, files, &packet["replay_receipt"])?;
                worker::checked_audit(plan, audited.report())?;
                worker::checked_audit_files(audited.report(), files)?;
                native_sealing::validate_stress_reference(&plan["accounts"], &audited.report()["evaluation"]["stress_reference"])?;
                worker_trend62_package::package(plan, &audited, source, files, destination)
            }
            Self::RegisteredTrend => worker_trend62::audit_registered(packet, source, destination),
            Self::HistoricalFire => worker_fire::audit(plan, release, &packet["origin"], source, files,
                &packet["replay_receipt"], destination),
            Self::RegisteredFire => worker_fire::audit_registered(packet, source, destination),
            Self::CashOrders => worker_orders::audit_cached(packet,release,source,destination,markets),
            Self::AerReconstruction => worker_aer::audit(packet, release, source, destination),
            Self::DividendCore => worker_dividend::audit(packet, release, source, destination),
        }
    }

    pub(crate) fn check_delivery(self, plan: &Value, report: &Value, files: &Value) -> Result<()> {
        match self {
            Self::HistoricalTrend => worker_trend62_package::check_delivery(plan, report, files),
            Self::RegisteredTrend => worker_trend62_package::check_delivery(plan, report, files),
            Self::HistoricalFire => worker_fire::check_delivery(plan, report, files),
            Self::RegisteredFire => worker_fire::check_registered_delivery(plan, report, files),
            Self::CashOrders => worker_orders::check_delivery(plan,report,files),
            Self::AerReconstruction => worker_aer::check_delivery(plan, report, files),
            Self::DividendCore => worker_dividend::check_delivery(plan, report, files),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn routes_by_runner_and_schema_before_adapter_preflight() {
        let mut plan = json!({"schema":"qr-backtest-plan-v1", "trial_id":"another-trial", "task_id":"task",
            "lane":"trend_following", "definition_sha256":"a".repeat(64), "plan_revision":"b".repeat(64),
            "build_sha256":"c".repeat(64), "principals":["research"], "runner":"historical", "disclosure":"owner",
            "execution":{"schema":worker_trend62::SCHEMA, "cohort":"continuous"},
            "accounts":[{"role":"candidate", "cohort":"continuous", "scenario":"normal"}]});
        let adapter = NativeRunner::select(&plan).unwrap();
        assert_eq!(adapter.prepare(&plan, Path::new("unused")).err().unwrap().code, "unsupported_trend62_rust_plan");
        plan["execution"]["schema"] = json!("historical_campaign_replay_v1");
        assert!(matches!(NativeRunner::select(&plan).unwrap(), NativeRunner::RegisteredTrend));
        plan["execution"]["schema"] = json!(worker_trend62::SCHEMA);
        plan["runner"] = json!("trend_round");
        assert_eq!(NativeRunner::select(&plan).err().unwrap().code, "runner_not_migrated");

        plan["execution"]["schema"] = json!(worker_fire::SCHEMA);
        plan["runner"] = json!("historical");
        assert_eq!(NativeRunner::select(&plan).err().unwrap().code, "runner_not_migrated");
        plan["lane"] = json!("bank_fire_cashflow");
        let fire = NativeRunner::select(&plan).unwrap();
        assert!(matches!(fire, NativeRunner::HistoricalFire));
        assert_eq!(fire.prepare(&plan, Path::new("unused")).err().unwrap().code, "unsupported_fire_rust_plan");
        plan["execution"] = json!({"schema":worker_fire::REGISTERED_SCHEMA,"independent_signal_source_ref":{}});
        assert!(matches!(NativeRunner::select(&plan).unwrap(), NativeRunner::RegisteredFire));
        plan["lane"] = json!("adaptive_etf_rotation");
        assert_eq!(NativeRunner::select(&plan).err().unwrap().code, "runner_not_migrated");
        plan["runner"] = json!("aer_reconstruction");
        plan["lane"] = json!("adaptive_etf_rotation");
        plan["execution"] = json!({"schema":worker_aer::SCHEMA,"original_comparison":false});
        assert!(matches!(NativeRunner::select(&plan).unwrap(), NativeRunner::AerReconstruction));
        plan["execution"]["original_comparison"] = json!(true);
        assert!(matches!(NativeRunner::select(&plan).unwrap(), NativeRunner::AerReconstruction));
        plan["execution"]["original_comparison"] = json!("invalid");
        assert_eq!(NativeRunner::select(&plan).err().unwrap().code, "runner_not_migrated");
        plan["runner"] = json!("dividend_core_satellite");
        plan["lane"] = json!("a_share_dividend_income");
        plan["execution"] = json!({"definition_ref":{"sha256":"a".repeat(64),"bytes":1}});
        assert!(matches!(NativeRunner::select(&plan).unwrap(), NativeRunner::DividendCore));
        plan["runner"] = json!("historical");
        plan["execution"] = json!({"schema":worker_orders::SCHEMA,"accounts":[]});
        for lane in ["trend_following","bank_fire_cashflow","adaptive_etf_rotation","a_share_dividend_income"] {
            plan["lane"] = json!(lane);
            assert!(matches!(NativeRunner::select(&plan).unwrap(), NativeRunner::CashOrders));
        }
    }
}
