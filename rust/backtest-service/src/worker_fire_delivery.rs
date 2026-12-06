//! Independently read FIRE persisted books, replay the frozen economic evaluation, and bind delivery.
use super::*;
use crate::{metrics, stock_cash_ledger_audit::TableRef};
use bytes::Bytes;
use chrono::DateTime;
use parquet::{
    file::reader::{FileReader, SerializedFileReader},
    record::{Field, Row},
};

const AUDIT: &str = "historical_exact_native_v1";
const DIAGNOSTICS: &str = "fire_historical_daily_bank_risk_engineering";
pub(super) const FORMATION_PROOF: &str = "independent-signal-proof.json";

pub(super) fn mismatch() -> Error {
    bad("fire_historical_exact_comparison_failed")
}

fn reader(raw: Vec<u8>) -> Result<SerializedFileReader<Bytes>> {
    SerializedFileReader::new(Bytes::from(raw)).map_err(|_| mismatch())
}

pub(super) fn table_shape(raw: &[u8]) -> Result<Value> {
    let reader = reader(raw.to_vec())?;
    let metadata = reader.metadata().file_metadata();
    Ok(json!({"rows":metadata.num_rows(),"columns":metadata.schema_descr().columns().iter()
        .map(|column| column.name()).collect::<Vec<_>>()}))
}

fn pandas(reader: &SerializedFileReader<Bytes>) -> Result<Value> {
    let metadata = reader
        .metadata()
        .file_metadata()
        .key_value_metadata()
        .ok_or_else(mismatch)?;
    let raw = metadata
        .iter()
        .find(|entry| entry.key == "pandas")
        .and_then(|entry| entry.value.as_deref())
        .ok_or_else(mismatch)?;
    let mut value = wire::parse(raw.as_bytes())?;
    let fields = value.as_object_mut().ok_or_else(mismatch)?;
    fields.remove("creator");
    fields.remove("pandas_version");
    Ok(value)
}

pub(super) fn same_table(expected: Vec<u8>, actual: Vec<u8>) -> Result<Value> {
    let old = reader(expected)?;
    let new = reader(actual)?;
    let a = old.metadata().file_metadata();
    let b = new.metadata().file_metadata();
    let cols = |schema: &parquet::schema::types::SchemaDescriptor| {
        schema
            .columns()
            .iter()
            .map(|column| {
                (
                    column.name().to_owned(),
                    column.physical_type(),
                    column.logical_type(),
                    column.max_def_level(),
                    column.max_rep_level(),
                )
            })
            .collect::<Vec<_>>()
    };
    if a.num_rows() != b.num_rows()
        || cols(a.schema_descr()) != cols(b.schema_descr())
        || pandas(&old)? != pandas(&new)?
    {
        return Err(mismatch());
    }
    if a.num_rows() > 0 {
        let old_rows = old.get_row_iter(None).map_err(|_| mismatch())?;
        let new_rows = new.get_row_iter(None).map_err(|_| mismatch())?;
        for (old, new) in old_rows.zip(new_rows) {
            let old = old.map_err(|_| mismatch())?;
            let new = new.map_err(|_| mismatch())?;
            if old.len() != new.len()
                || old
                    .get_column_iter()
                    .zip(new.get_column_iter())
                    .any(|((a, x), (b, y))| {
                        a != b
                            || match (x, y) {
                                (Field::Double(x), Field::Double(y)) => x.to_bits() != y.to_bits(),
                                _ => x != y,
                            }
                    })
            {
                return Err(mismatch());
            }
        }
    }
    Ok(
        json!({"rows":a.num_rows(),"columns":a.schema_descr().columns().iter().map(|column| column.name()).collect::<Vec<_>>() }),
    )
}

pub(super) fn daily(raw: Vec<u8>, sessions: &[String]) -> Result<Vec<f64>> {
    let reader = reader(raw)?;
    let mut dates = Vec::new();
    let mut values = Vec::new();
    for row in reader.get_row_iter(None).map_err(|_| mismatch())? {
        let row = row.map_err(|_| mismatch())?;
        let field = |name: &str| {
            row.get_column_iter()
                .find(|(column, _)| *column == name)
                .map(|(_, value)| value)
                .ok_or_else(mismatch)
        };
        let date = match field("trade_date")? {
            Field::Long(ns) if ns.rem_euclid(86_400_000_000_000) == 0 => {
                DateTime::from_timestamp(ns / 1_000_000_000, 0)
            }
            _ => None,
        }
        .ok_or_else(mismatch)?;
        dates.push(date.date_naive().to_string());
        let Field::Double(value) = field("daily_return")? else {
            return Err(mismatch());
        };
        values.push(*value);
    }
    metrics::session_returns(&dates, sessions, &values).map_err(|_| mismatch())?;
    Ok(values)
}

fn cell<'a>(row: &'a Row, name: &str) -> Result<&'a Field> {
    row.get_column_iter()
        .find_map(|(key, value)| (key == name).then_some(value))
        .ok_or_else(mismatch)
}

fn timestamp_date(row: &Row, name: &str) -> Result<String> {
    match cell(row, name)? {
        Field::Long(ns) if ns.rem_euclid(86_400_000_000_000) == 0 => {
            DateTime::from_timestamp(ns / 1_000_000_000, 0)
                .map(|date| date.date_naive().to_string())
                .ok_or_else(mismatch)
        }
        _ => Err(mismatch()),
    }
}

pub(super) fn participation(
    check: &Value,
    expected: &Value,
    market: &FireServiceMarket,
    slot: &Slot,
    sessions: &[String],
    positions: Vec<u8>,
    orders: Vec<u8>,
) -> Result<Option<Value>> {
    if check.is_null() {
        return expected.is_null().then_some(None).ok_or_else(mismatch);
    }
    let declaration = &check["declaration"];
    if check["schema"] != 2
        || check["status"] != "passed"
        || declaration["version"] != 2
        || check.get("historical_absence").is_some()
        || check.get("conditional_observation").is_some()
        || slot.role != "candidate"
        || expected["check_sha256"] != wire::hash(check)?
        || check["calendar_sha256"] != wire::hash(&json!(sessions))?
    {
        return Err(unsupported());
    }
    let first = market
        .input
        .sessions
        .binary_search(&sessions[0])
        .map_err(|_| mismatch())?;
    let prior = first.checked_sub(2).ok_or_else(mismatch)?;
    let start = &market.input.sessions[prior];
    let pre = &check["pre_calendar_signal"];
    if declaration["signal_start"] != *start
        || pre["date"] != *start
        || pre["market_calendar_sha256"] != wire::hash(&json!(market.input.sessions))?
        || pre["preceding_sessions"] != json!(market.input.sessions[prior..first])
    {
        return Err(mismatch());
    }
    let first_execution = &market.input.sessions[prior + slot.terms.delay];
    let instruments = array(&declaration["required_instruments"])?;
    if instruments.is_empty()
        || declaration["participation"].as_object().map(Map::len) != Some(instruments.len())
    {
        return Err(unsupported());
    }
    let decisions: Vec<_> = market.streams[slot.sleeve]
        .receipts
        .iter()
        .map(|row| &row["formation_date"])
        .collect();
    if check["decision_dates"] != json!(decisions) {
        return Err(mismatch());
    }
    let mut active = BTreeMap::new();
    let mut intended = BTreeMap::new();
    let mut holds = BTreeMap::<&str, BTreeSet<String>>::new();
    let mut buys = BTreeMap::<&str, usize>::new();
    for instrument in instruments {
        let code = instrument.as_str().ok_or_else(mismatch)?;
        if !matches!(
            wire::text(&declaration["participation"], code),
            "holding" | "new_trade"
        ) || intended.contains_key(code)
        {
            return Err(unsupported());
        }
        let mut values = BTreeMap::new();
        let mut schedule = Vec::new();
        let row_weights: BTreeMap<_, _> = market
            .input
            .targets
            .iter()
            .filter(|target| target.ts_code == code)
            .map(|target| (target.formation_date.as_str(), target.target_weight))
            .collect();
        for day in &decisions {
            let day = day.as_str().ok_or_else(mismatch)?;
            let weight = row_weights.get(day).copied().unwrap_or(0.0);
            values.insert(day, weight);
            schedule.push(json!([day, weight]));
        }
        if crate::trend_base_evaluation::compare_reference(
            &check["required_target_schedule"][code],
            &json!(schedule),
        )
        .len()
            != 0
            || values.values().all(|weight| *weight <= 0.0)
        {
            return Err(mismatch());
        }
        let mut active_dates = BTreeSet::new();
        for (offset, date) in sessions.iter().enumerate() {
            let information = &market.input.sessions[first + offset - slot.terms.delay];
            if date >= first_execution
                && values
                    .range(..=information.as_str())
                    .next_back()
                    .is_some_and(|(_, weight)| *weight > 0.0)
            {
                active_dates.insert(date.as_str());
            }
        }
        intended.insert(code, values);
        active.insert(code, active_dates);
        holds.insert(code, BTreeSet::new());
        buys.insert(code, 0);
    }
    for row in reader(positions)?
        .get_row_iter(None)
        .map_err(|_| mismatch())?
    {
        let row = row.map_err(|_| mismatch())?;
        let Field::Str(code) = cell(&row, "ts_code")? else {
            return Err(mismatch());
        };
        if let Some(active) = active.get(code.as_str()) {
            let day = timestamp_date(&row, "trade_date")?;
            let Field::Long(quantity) = cell(&row, "position_after")? else {
                return Err(mismatch());
            };
            let Field::Double(marked) = cell(&row, "market_value")? else {
                return Err(mismatch());
            };
            if *quantity > 0 && *marked > 0.0 && active.contains(day.as_str()) {
                holds.get_mut(code.as_str()).unwrap().insert(day);
            }
        }
    }
    let mut filled = 0;
    for row in reader(orders)?.get_row_iter(None).map_err(|_| mismatch())? {
        let row = row.map_err(|_| mismatch())?;
        let Field::Long(quantity) = cell(&row, "fill_quantity")? else {
            return Err(mismatch());
        };
        if *quantity == 0 || cell(&row, "formation")? == &Field::Null {
            continue;
        }
        let formation = timestamp_date(&row, "formation")?;
        if &formation < start {
            continue;
        }
        filled += 1;
        let Field::Str(code) = cell(&row, "ts_code")? else {
            return Err(mismatch());
        };
        if *quantity > 0
            && intended
                .get(code.as_str())
                .and_then(|dates| dates.get(formation.as_str()))
                .is_some_and(|weight| *weight > 0.0)
            && active[code.as_str()].contains(timestamp_date(&row, "trade_date")?.as_str())
        {
            *buys.get_mut(code.as_str()).unwrap() += 1;
        }
    }
    let mut required = Map::new();
    for (code, dates) in active {
        let mode = wire::text(&declaration["participation"], code);
        let holding = holds[code].len();
        let buys = buys[code];
        if holding == 0 || mode == "new_trade" && buys == 0 {
            return Err(mismatch());
        }
        required.insert(
            code.to_owned(),
            json!({"mode":mode,"target_holding_sessions":dates.len(),
            "holding_days":holding,"new_signal_buys":buys,"passed":true}),
        );
    }
    let output = json!({"status":"passed","check_sha256":wire::hash(check)?,"first_execution":first_execution,
        "required_instruments":required,"new_rule_fills":filled,
        "observation":if filled == 0 {"no_new_rule_fills"} else {"new_rule_fills_observed"},
        "scope":"Version 2 frozen holding/new_trade roles; target-aligned holdings exclude warmup and exited residuals. Qualification is separate."});
    if &output != expected {
        return Err(bad("fire_historical_participation_differs"));
    }
    Ok(Some(output))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fixture() -> (Value, PathBuf, Value) {
        let path = |name| PathBuf::from(std::env::var_os(name).unwrap());
        let plan = wire::parse(&fs::read(path("QR_FIRE_SERVICE_PLAN")).unwrap()).unwrap();
        let release = path("QR_FIRE_SERVICE_RELEASE");
        let envelope =
            wire::parse(&fs::read(path("QR_FIRE_SERVICE_ORIGINAL_ATTESTATION")).unwrap()).unwrap();
        (plan, release, envelope)
    }

    #[test]
    #[ignore = "requires retained historical FIRE inputs and signed readback; does not fund accounts"]
    fn checks_review_and_formation_against_retained_fire_accounts() {
        let (plan, release, envelope) = fixture();
        let contract = contract(&plan, &release).unwrap();
        let original = contract.old_manifest(&plan, &envelope).unwrap();
        let physical = physical(&contract, original).unwrap();
        // The child receives a signed old envelope, not database credentials.
        let origin = json!({"schema":"qr-fire-original-evidence-v1","envelope":envelope.clone()});
        assert_eq!(prepare_replay(&plan, &release, &origin).unwrap().physical.len(), physical.len());
        let mut changed_origin = origin.clone();
        changed_origin["envelope"]["manifest"]["artifact_ref"]["sha256"] = json!("0".repeat(64));
        assert!(prepare_replay(&plan, &release, &changed_origin).is_err());
        let archive = Path::new(wire::text(&contract.installation, "archive_root"));
        let market = contract.market(&plan).unwrap();
        let mut daily_series = BTreeMap::new();
        let mut formed = BTreeMap::new();
        for account in &physical {
            let slot = &account.slot;
            let returns = daily(
                old_member(
                    archive,
                    signed_member(&account.original, "daily_equity.parquet").unwrap(),
                )
                .unwrap(),
                &contract.sessions,
            )
            .unwrap();
            for binding in &account.logical {
                daily_series.insert(binding.name.clone(), returns.clone());
            }
            let members = formed
                .entry(slot.sleeve)
                .or_insert_with(|| formation_files(&market, slot.sleeve).unwrap());
            for (table, bytes) in members {
                let name = format!("{table}.parquet");
                let original =
                    old_member(archive, signed_member(&account.original, &name).unwrap()).unwrap();
                same_table(original, bytes.clone()).unwrap_or_else(|err| {
                    panic!("{}/{}/{}: {err}", slot.role, slot.scenario, name)
                });
            }
            let persisted = |name| {
                old_member(archive, signed_member(&account.original, name).unwrap()).unwrap()
            };
            let old = wire::parse(&persisted("manifest.json")).unwrap();
            if !old["identity"]["implementation_check"].is_null() {
                participation(
                    &old["identity"]["implementation_check"],
                    &old["audit"]["implementation"],
                    &market,
                    slot,
                    &contract.sessions,
                    persisted("positions.parquet"),
                    persisted("orders.parquet"),
                )
                .unwrap_or_else(|err| {
                    panic!("{}/{}/implementation: {err}", slot.role, slot.scenario)
                });
            }
        }
        let value = evaluation(&contract, original, &daily_series).unwrap();
        let report = json!({
            "evaluation": &value,
            "original_attestation": &envelope,
            "physical_accounts": physical.iter().map(|item| &item.old_id).collect::<Vec<_>>(),
        });
        let binding = delivery_binding(&plan, &report, &json!({})).unwrap();
        assert!(wire::digest(wire::text(&binding, "original_review_sha256")));
        assert_eq!(
            binding["original_review_sha256"],
            report["original_attestation"]["manifest"]["evaluation"]["original_review_sha256"]
        );
        assert_eq!(
            value["comparisons"].as_object().unwrap().len(),
            contract
                .logical
                .iter()
                .filter(|slot| slot.role != "candidate")
                .count()
        );
        println!("{} logical accounts; {} unique funding terms; {} independently formed sleeves; {} exact comparisons",
            contract.logical.len(),physical.len(),formed.len(),value["comparisons"].as_object().unwrap().len());
        let mut changed = plan.clone();
        changed["accounts"].as_array_mut().unwrap().pop();
        assert_eq!(
            super::contract(&changed, &release).err().unwrap().code,
            "unsupported_fire_rust_plan"
        );
    }

    #[test]
    #[ignore = "funds the complete approved FIRE matrix once; coordinate before execution"]
    fn normal_fire_matrix_replays_and_independently_audits() {
        let (plan, release, _) = fixture();
        let (prepared, original) = prepare(&plan, &release).unwrap();
        let origin = original.for_plan(&plan).unwrap();
        let output = PathBuf::from(std::env::var_os("QR_FIRE_SERVICE_ENGINEERING_OUTPUT").unwrap());
        let replay_output = output.join("replay");
        let audit_output = output.join("audit");
        assert!(output.is_absolute() && output.read_dir().unwrap().next().is_none());
        fs::create_dir(&replay_output).unwrap();
        fs::create_dir(&audit_output).unwrap();
        let receipt = prepared.replay(&plan, &replay_output).unwrap();
        let files = worker::evidence_files(&replay_output).unwrap();
        let (report, members) = audit(
            &plan,
            &release,
            &origin,
            &replay_output,
            &files,
            &receipt,
            &audit_output,
        )
        .unwrap();
        check_delivery(&plan, &report, &members).unwrap();
        create(
            &output.join("verified-report.json"),
            wire::canonical(&report).unwrap().as_bytes(),
        )
        .unwrap();
        create(
            &output.join("verified-files.json"),
            wire::canonical(&members).unwrap().as_bytes(),
        )
        .unwrap();
    }
}

fn metric(value: metrics::Metrics) -> Value {
    json!({"annual_return":value.annual_return,"annual_volatility":value.annual_volatility,
        "max_drawdown":value.max_drawdown,"sharpe":value.sharpe,"total_return":value.total_return,
        "sessions":value.sessions})
}

pub(super) fn calculated_evaluation(
    contract: &Contract,
    series: &BTreeMap<String, Vec<f64>>,
) -> Result<(Value, Value)> {
    let mut comparisons = Map::new();
    let mut cohorts = Map::new();
    let sessions = &contract.sessions;
    let cohort = json!({"start":sessions.first(),"end":sessions.last(),"sessions":sessions.len(),
        "initial_cash":contract.campaign["initial_cash"]});
    for slot in contract
        .logical
        .iter()
        .filter(|slot| slot.role != "candidate")
    {
        let candidate = contract
            .logical
            .iter()
            .find(|c| c.role == "candidate" && c.terms == slot.terms)
            .ok_or_else(mismatch)?;
        let values = |label| series.get(label).ok_or_else(mismatch);
        let pair = metrics::paired_metrics(
            sessions,
            values(&candidate.name)?,
            sessions,
            values(&slot.name)?,
        )
        .map_err(|_| mismatch())?;
        comparisons.insert(slot.name.clone(),json!({"candidate":metric(pair.candidate),"control":metric(pair.control),
            "annual_return_gap":pair.annual_return_gap,"volatility_increment":pair.volatility_increment,
            "drawdown_increment":pair.drawdown_increment}));
        cohorts.insert(slot.name.clone(), cohort.clone());
    }
    let comparisons = Value::Object(comparisons);
    let cohorts = Value::Object(cohorts);
    Ok((comparisons, cohorts))
}

fn evaluation(contract: &Contract, original: &Value, series: &BTreeMap<String, Vec<f64>>) -> Result<Value> {
    let (comparisons, cohorts) = calculated_evaluation(contract, series)?;
    let review = &contract.review;
    let old = &original["evaluation"];
    let matches = |left, right| crate::trend_base_evaluation::compare_reference(left, right).is_empty();
    if !matches(&old["comparisons"], &comparisons) || !matches(&review["comparisons"], &comparisons)
        || !matches(&old["cohorts"], &cohorts) || !matches(&review["cohorts"], &cohorts)
        || series.len() != contract.logical.len()
    {
        return Err(bad("fire_economic_review_differs"));
    }
    let qualification = &old["qualification"];
    if qualification["production_adoption_certified"] != false
        || qualification["live_opening_tradability_certified"] != false
        || qualification["schema"] != "qr-backtest-qualification-v1"
    {
        return Err(unsupported());
    }
    Ok(
        json!({"original_review_sha256":old["original_review_sha256"],"comparisons":comparisons,"cohorts":cohorts,
        "qualification":qualification,
        "stress_reference":{"schema":"qr-advisory-stress-v1","purpose":"research_reference_only",
            "status":"unavailable","reason":"The original FIRE historical contract covers actual role/scenario accounts; advisory execution perturbations are outside its signed evaluation."},
        "limitations":["Engineering reproduction of the approved historical campaign and original economic comparisons.",
            "PIT first disclosure, live opening tradability and production adoption remain uncertified."]}),
    )
}

fn signed_member<'a>(account: &'a Value, filename: &str) -> Result<&'a Value> {
    let suffix = format!("/{filename}");
    let mut refs = array(&account["evidence"])?
        .iter()
        .filter(|r| wire::text(r, "path").ends_with(&suffix));
    let member = refs.next().ok_or_else(mismatch)?;
    if refs.next().is_some() {
        return Err(mismatch());
    }
    Ok(member)
}

fn old_member(archive: &Path, reference: &Value) -> Result<Vec<u8>> {
    let sha = wire::text(reference, "sha256");
    if !wire::digest(sha) {
        return Err(mismatch());
    }
    let path = archive
        .join("quant_research")
        .join("objects")
        .join("sha256")
        .join(&sha[..2])
        .join(&sha[2..4])
        .join(sha);
    checked_bytes(&path, reference)
}

fn signature_evidence(id: &str, old_id: &str) -> Vec<String> {
    let stem = format!("accounts/{id}");
    let mut files = vec![
        format!("{stem}/manifest.json"),
        format!("{stem}/verification-{old_id}.json"),
        FORMATION_PROOF.to_owned(),
    ];
    files.extend(
        TABLES
            .into_iter()
            .map(|name| format!("{stem}/{name}.parquet")),
    );
    files
}

fn readback_receipt(
    plan: &Value,
    physical: &[Physical],
    files: &Value,
    receipt: &Value,
) -> Result<()> {
    if receipt["schema"] != RECEIPT
        || receipt["cohort"] != plan["execution"]["cohort"]
        || receipt["logical_accounts"] != Value::Array(slot_json(physical))
        || receipt["plan_sha256"] != wire::hash(plan)?
        || receipt["execution_sha256"] != wire::hash(&plan["execution"])?
        || files
            .as_object()
            .is_none_or(|m| m.len() != 1 + physical.len() * TABLES.len())
        || array(&receipt["accounts"])?.len() != physical.len()
    {
        return Err(mismatch());
    }
    let raw = wire::canonical(receipt)?;
    if files["receipt.json"] != json!({"sha256":wire::sha256(raw.as_bytes()),"bytes":raw.len()}) {
        return Err(mismatch());
    }
    for (index, row) in physical.iter().enumerate() {
        let manifest = &receipt["accounts"][index];
        if manifest["index"] != index
            || manifest["role"] != row.slot.role
            || manifest["scenario"] != row.slot.scenario
            || manifest["tables"]
                .as_object()
                .is_none_or(|m| m.len() != TABLES.len())
        {
            return Err(mismatch());
        }
        for name in TABLES {
            let filename = format!("{name}.parquet");
            let path = format!("account-{index:02}/{filename}");
            let expected = &files[&path];
            if !wire::digest(wire::text(expected, "sha256"))
                || &manifest["tables"][filename] != expected
            {
                return Err(mismatch());
            }
        }
    }
    Ok(())
}

pub(crate) fn audit(
    plan: &Value,
    release: &Path,
    origin: &Value,
    source: &Path,
    files: &Value,
    receipt: &Value,
    destination: &Path,
) -> Result<(Value, Value)> {
    if !wire::fields(origin, &["schema", "envelope"])
        || origin["schema"] != "qr-fire-original-evidence-v1"
    {
        return Err(mismatch());
    }
    let contract = contract(plan, release)?;
    let signed = contract.old_manifest(plan, &origin["envelope"])?;
    let physical = physical(&contract, signed)?;
    readback_receipt(plan, &physical, files, receipt)?;
    let mut market = contract.market(plan)?;
    let outside = empty_directory(destination)?;
    let source = source.canonicalize().map_err(|_| mismatch())?;
    if outside.starts_with(&source)
        || source.starts_with(&outside)
        || worker::evidence_files(&source)? != *files
    {
        return Err(mismatch());
    }
    let archive = Path::new(wire::text(&contract.installation, "archive_root"));
    let root = outside.join("accounts");
    fs::create_dir(&root).map_err(|_| mismatch())?;
    let mut daily_series = BTreeMap::new();
    let mut accounts = Vec::new();
    let mut attest = Vec::new();
    let mut formed = BTreeMap::new();
    for (index, row) in physical.iter().enumerate() {
        let slot = &row.slot;
        market
            .configure(
                slot.sleeve,
                f64::from(slot.terms.cost),
                slot.terms.delay,
                slot.terms.withdrawal,
            )
            .map_err(|_| mismatch())?;
        let directory = source.join(format!("account-{index:02}"));
        let mut refs = BTreeMap::new();
        for name in TABLES {
            let file = format!("account-{index:02}/{name}.parquet");
            refs.insert(
                name.to_owned(),
                serde_json::from_value::<TableRef>(files[file].clone()).map_err(|_| mismatch())?,
            );
        }
        let old_manifest_ref = signed_member(&row.original, "manifest.json")?;
        let old_account = wire::parse(&old_member(archive, old_manifest_ref)?)?;
        let old_identity = &old_account["identity"];
        if old_account["audit"]["status"] != "passed"
            || old_identity["execution_units"] != "a_share_board_v1"
            || old_identity["cost"].as_f64() != Some(f64::from(slot.terms.cost))
            || old_identity["delay"] != slot.terms.delay
            || old_identity["withdrawal"] != slot.terms.withdrawal
            || old_identity["fire"] != true
            || old_identity["initial_cash"].as_f64() != Some(market.input.initial_cash)
            || old_identity["account_window"]
                != json!({"start":market.input.start,"end":market.input.end})
        {
            return Err(mismatch());
        }
        let finance_refs: BTreeMap<_, _> = refs
            .iter()
            .filter(|(name, _)| !matches!(name.as_str(), "frozen_targets" | "formation_receipt"))
            .map(|(name, value)| (name.clone(), value.clone()))
            .collect();
        let checked = stock_cash_ledger_audit::audit(&market.input, &directory, &finance_refs)
            .map_err(|e| bad(e.code))?;
        let newly_formed = match formed.entry(slot.sleeve) {
            std::collections::btree_map::Entry::Vacant(entry) => {
                entry.insert(formation_files(&market, slot.sleeve)?)
            }
            std::collections::btree_map::Entry::Occupied(entry) => entry.into_mut(),
        };
        let identity = json!({"schema":"qr-rust-fire-historical-account-v1","plan_sha256":wire::hash(plan)?,
            "execution_sha256":wire::hash(&plan["execution"])?,"rust_executable_sha256":plan["build_sha256"],
            "original_account_id":row.old_id,"policy":"DailyCarry","sleeve":slot.sleeve,"cohort":plan["execution"]["cohort"],
            "scenario":slot.scenario,"initial_cash":market.input.initial_cash,"cost":slot.terms.cost,
            "delay":slot.terms.delay,"withdrawal":slot.terms.withdrawal,"frozen_targets_ref":refs["frozen_targets"],
            "formation_receipt_ref":refs["formation_receipt"]});
        let id = wire::hash(&identity)?;
        let destination = root.join(&id);
        fs::create_dir(&destination).map_err(|_| mismatch())?;
        let mut tables = Map::new();
        let mut returns = None;
        for name in TABLES {
            let filename = format!("{name}.parquet");
            let ref_value = serde_json::to_value(&refs[name]).map_err(|_| mismatch())?;
            let actual = checked_bytes(&directory.join(&filename), &ref_value)?;
            if let Some((_, formed)) = newly_formed.iter().find(|(key, _)| *key == name) {
                same_table(formed.clone(), actual.clone())?;
            }
            let previous = old_member(archive, signed_member(&row.original, &filename)?)?;
            let structure = same_table(previous, actual.clone())?;
            if name == "daily_equity" {
                returns = Some(daily(actual.clone(), &contract.sessions)?);
            }
            let mut structure = structure;
            structure["file"] = json!(filename);
            structure["sha256"] = ref_value["sha256"].clone();
            tables.insert(name.to_owned(), structure);
            create(&destination.join(filename), &actual)?;
        }
        let mut audit = serde_json::to_value(checked).map_err(|_| mismatch())?;
        let reread = |name: &str| {
            let reference = serde_json::to_value(&refs[name]).map_err(|_| mismatch())?;
            checked_bytes(&directory.join(format!("{name}.parquet")), &reference)
        };
        if let Some(value) = participation(
            &old_identity["implementation_check"],
            &old_account["audit"]["implementation"],
            &market,
            slot,
            &contract.sessions,
            reread("positions")?,
            reread("orders")?,
        )? {
            audit["implementation"] = value;
        }
        let manifest = json!({"identity":identity,"audit":audit,"tables":tables});
        create(
            &destination.join("manifest.json"),
            wire::canonical(&manifest)?.as_bytes(),
        )?;
        let verification = json!({"original_account_id":row.old_id,"original_manifest_sha256":old_manifest_ref["sha256"],
            "new_account_id":id,"independent_audit":audit,"exact_table_comparison":{"status":"passed","tables":tables.len()}});
        create(
            &destination.join(format!("verification-{}.json", row.old_id)),
            wire::canonical(&verification)?.as_bytes(),
        )?;
        attest.push(json!({"computation_id":id,"original_account_id":row.old_id}));
        let returns = returns.ok_or_else(mismatch)?;
        for slot in &row.logical {
            daily_series.insert(slot.name.clone(), returns.clone());
            accounts.push(json!({"role":slot.role,"scenario":slot.scenario,"cohort":plan["execution"]["cohort"],"computation_id":id,
                "evidence":signature_evidence(&id,&row.old_id)}));
        }
    }
    let mut evaluation = evaluation(&contract, signed, &daily_series)?;
    let mut stream_refs = Map::new();
    for (role, tables) in formed {
        let refs = tables
            .into_iter()
            .map(|(name, bytes)| {
                (
                    name.to_owned(),
                    json!({"sha256":wire::sha256(&bytes),"bytes":bytes.len()}),
                )
            })
            .collect::<Map<_, _>>();
        stream_refs.insert(role.to_owned(), Value::Object(refs));
    }
    let proof = json!({"schema":"qr-rust-fire-historical-source-v1","plan_sha256":wire::hash(plan)?,
        "mechanism":contract.campaign["experiments"][0]["formula_key"],
        "market_manifest_ref":plan["execution"]["market_manifest_ref"],
        "deployed_source_ref":contract.source_proof["base_source_ref"],
        "original_signed_source_ref":signed["evaluation"]["independent_signal_source_ref"],
        "native_streams":stream_refs,"old_target_and_receipt_comparison":"all_formed_rows_exact"});
    let proof_ref = create(
        &outside.join(FORMATION_PROOF),
        wire::canonical(&proof)?.as_bytes(),
    )?;
    evaluation["independent_signal_source_ref"] = json!({"path":FORMATION_PROOF,
        "sha256":proof_ref["sha256"],"bytes":proof_ref["bytes"]});
    if worker::evidence_files(&source)? != *files {
        return Err(mismatch());
    }
    let output_files = worker::evidence_files(&outside)?;
    let report = json!({"audit_version":AUDIT,"input_files":files,"accounts":accounts,"physical_accounts":attest,
        "original_attestation":origin["envelope"],"evaluation":evaluation});
    let mut report = report;
    report["evaluation"]["delivery_compatibility"] =
        delivery_binding(plan, &report, &output_files)?;
    check_delivery(plan, &report, &output_files)?;
    Ok((report, output_files))
}

fn delivery_binding(plan: &Value, report: &Value, files: &Value) -> Result<Value> {
    Ok(
        json!({"status":"verified","scope":DIAGNOSTICS,"plan_sha256":wire::hash(plan)?,
        "evidence_sha256":wire::hash(files)?,"original_attestation_sha256":wire::hash(&report["original_attestation"])?,
        "original_review_sha256":report["evaluation"]["original_review_sha256"],
        "physical_accounts":array(&report["physical_accounts"])?.len(),"logical_accounts":array(&plan["accounts"])?.len(),
        "members":files.as_object().ok_or_else(mismatch)?.len()}),
    )
}

pub(crate) fn check_delivery(plan: &Value, report: &Value, files: &Value) -> Result<()> {
    worker::checked_audit(plan, report)?;
    worker::checked_audit_files(report, files)?;
    crate::native_sealing::validate_stress_reference(
        &plan["accounts"],
        &report["evaluation"]["stress_reference"],
    )?;
    let x = &plan["execution"];
    let original = &report["original_attestation"]["manifest"];
    let old = &original["evaluation"];
    let evaluation = &report["evaluation"];
    if !supports(plan)
        || report["audit_version"] != AUDIT
        || original["run_id"] != x["original_run_id"]
        || original["artifact_ref"]["sha256"] != x["original_artifact_sha256"]
        || evaluation["original_review_sha256"] != old["original_review_sha256"]
        || !crate::trend_base_evaluation::compare_reference(
            &evaluation["comparisons"],
            &old["comparisons"],
        )
        .is_empty()
        || !crate::trend_base_evaluation::compare_reference(&evaluation["cohorts"], &old["cohorts"])
            .is_empty()
        || evaluation["qualification"] != old["qualification"]
        || evaluation["delivery_compatibility"] != delivery_binding(plan, report, files)?
    {
        return Err(mismatch());
    }
    let physical = array(&report["physical_accounts"])?;
    let proof = &evaluation["independent_signal_source_ref"];
    if !wire::fields(proof, &["path", "sha256", "bytes"])
        || proof["path"] != FORMATION_PROOF
        || proof["sha256"] != files[FORMATION_PROOF]["sha256"]
        || proof["bytes"] != files[FORMATION_PROOF]["bytes"]
    {
        return Err(mismatch());
    }
    let aliases: BTreeMap<_, _> = physical
        .iter()
        .map(|a| {
            (
                wire::text(a, "computation_id"),
                wire::text(a, "original_account_id"),
            )
        })
        .collect();
    if aliases.len() != physical.len()
        || physical.is_empty()
        || original["evaluation"]["qualification"]["original_accounts_checked"] != physical.len()
    {
        return Err(mismatch());
    }
    let mut members = BTreeSet::new();
    let mut utilized = BTreeSet::new();
    for account in array(&report["accounts"])? {
        let id = wire::text(account, "computation_id");
        let old_id = *aliases.get(id).ok_or_else(mismatch)?;
        let old_account = array(&original["accounts"])?
            .iter()
            .find(|old| {
                ["role", "scenario", "cohort"]
                    .iter()
                    .all(|k| old[*k] == account[*k])
            })
            .ok_or_else(mismatch)?;
        if !wire::digest(id)
            || !wire::digest(old_id)
            || old_account["computation_id"] != old_id
            || account["evidence"] != json!(signature_evidence(id, old_id))
        {
            return Err(mismatch());
        }
        members.extend(signature_evidence(id, old_id));
        utilized.insert(id);
    }
    if utilized.len() != physical.len()
        || files
            .as_object()
            .ok_or_else(mismatch)?
            .keys()
            .cloned()
            .collect::<BTreeSet<_>>()
            != members
        || members.len() != 1 + physical.len() * (TABLES.len() + 2)
    {
        return Err(mismatch());
    }
    Ok(())
}
