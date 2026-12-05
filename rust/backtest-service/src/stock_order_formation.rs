//! Capture native stock policy requests before matching for the shared order protocol.
use crate::{error::{Error, Result}, plan, stock_cash_account::{self, Input}, wire};
use serde_json::{json, Map, Value};
use std::{fs, io::Write, path::Path};

const RULE: &str = "stock_formed_cash_v1";

pub(crate) fn freeze_projected(path: &Path, sha: &str, output: &Path) -> Result<()> {
    let invalid = || Error::bad("invalid_stock_order_formation_input");
    let raw = fs::read(crate::checked_file(path)?).map_err(|_| invalid())?;
    if wire::sha256(&raw) != sha { return Err(invalid()); }
    let mut document = wire::parse(&raw)?;
    drop(raw);
    if !wire::fields(&document, &["schema", "source", "details", "accounts"])
        || document["schema"] != "qr-stock-order-formation-input-v1" { return Err(invalid()); }
    let root = path.parent().ok_or_else(invalid)?.canonicalize().map_err(|_| invalid())?;
    let entries = document["accounts"].take();
    let entries = entries.as_array().ok_or_else(invalid)?;
    let mut rows = Vec::new();
    for (index, entry) in entries.iter().enumerate() {
        if !wire::fields(entry, &["row", "input_ref"])
            || !crate::orders_admission::reference(&entry["input_ref"]) {
            return Err(invalid());
        }
        rows.push(entry["row"].clone());
        let expected = root.join(format!("projected-{index:03}.json"));
        if crate::checked_file(&expected)? != expected { return Err(invalid()); }
    }
    let mut frozen = Frozen::new(&document["source"], &rows, output)?;
    for (index, entry) in entries.iter().enumerate() {
        let raw = fs::read(root.join(format!("projected-{index:03}.json"))).map_err(|_| invalid())?;
        let reference = &entry["input_ref"];
        if reference["bytes"] != raw.len() || reference["sha256"] != wire::sha256(&raw) {
            return Err(invalid());
        }
        let input: Input = serde_json::from_slice(&raw).map_err(|_| invalid())?;
        frozen.capture(rows[index].clone(), &input)?;
    }
    let details = document["details"].take();
    if document["source"]["runner"] == "dividend_search" && details.get("members").is_none() {
        return Err(invalid());
    }
    if let Some(members) = details.get("members") {
        if document["source"]["runner"] != "dividend_search" || !wire::fields(members, &["formation.parquet"]) {
            return Err(invalid());
        }
        let name = "formation.parquet";
        let expected = root.join(name);
        if crate::checked_file(&expected)? != expected { return Err(invalid()); }
        let table = fs::read(expected).map_err(|_| invalid())?;
        if members[name] != json!({"bytes":table.len(),"sha256":wire::sha256(&table)}) {
            return Err(invalid());
        }
        save(output, name, &table)?;
    }
    frozen.finish(&document["source"], details)
}

fn save(output: &Path, name: &str, bytes: &[u8]) -> Result<Value> {
    fs::OpenOptions::new().write(true).create_new(true).open(output.join(name))
        .and_then(|mut file| file.write_all(bytes))
        .map_err(|_| Error::bad("stock_order_formation_output_unavailable"))?;
    Ok(json!({"sha256":wire::sha256(bytes),"bytes":bytes.len()}))
}

pub(crate) fn freeze(
    source: &Value,
    formation: Value,
    accounts: impl IntoIterator<Item = (Value, Input)>,
    output: &Path,
) -> Result<()> {
    let accounts: Vec<_> = accounts.into_iter().collect();
    let matrix: Vec<_> = accounts.iter().map(|(row, _)| row.clone()).collect();
    let mut frozen = Frozen::new(source, &matrix, output)?;
    for (row, input) in accounts {
        frozen.capture(row, &input)?;
    }
    frozen.finish(source, formation)
}

struct Frozen<'a> {
    output: &'a Path,
    rows: Vec<Value>,
    bindings: Vec<Value>,
}

impl<'a> Frozen<'a> {
    fn new(source: &Value, rows: &[Value], output: &'a Path) -> Result<Self> {
        if plan::account_matrix(&json!(rows), true)? != plan::account_matrix(&source["accounts"], true)? {
            return Err(Error::bad("stock_order_formation_matrix_differs"));
        }
        fs::create_dir(output).map_err(|_| Error::bad("stock_order_formation_output_unavailable"))?;
        Ok(Self { output, rows: Vec::new(), bindings: Vec::new() })
    }

    fn capture(&mut self, mut row: Value, input: &Input) -> Result<()> {
        let requests = stock_cash_account::form_orders(input).map_err(|error| {
            eprintln!("Stock formation {row}: {error}");
            Error::bad("stock_order_formation_failed")
        })?;
        let orders = serde_json::to_value(requests).map_err(|_| Error::bad("stock_order_formation_failed"))?;
        let raw = wire::canonical(&json!({"schema":"qr-stock-formed-orders-v1","account":input}))?;
        let filename = format!("input-{:03}.json", self.rows.len());
        let reference = save(self.output, &filename, raw.as_bytes())?;
        let raw_orders = wire::canonical(&orders)?;
        let mut binding = row.clone();
        binding["input_ref"] = reference.clone();
        binding["orders_ref"] = json!({"sha256":wire::sha256(raw_orders.as_bytes()),"bytes":raw_orders.len()});
        binding["account_rule"] = json!(RULE);
        self.bindings.push(binding);
        row["input_file"] = json!(filename);
        row["input_sha256"] = reference["sha256"].clone();
        row["orders"] = orders;
        self.rows.push(row);
        Ok(())
    }

    fn finish(self, source: &Value, formation: Value) -> Result<()> {
        let mut spec = Map::new();
        for key in ["trial_id", "task_id", "lane"] {
            spec.insert(key.to_owned(), source[key].clone());
        }
        spec.insert("accounts".into(), Value::Array(self.rows));
        for (file, value) in [
            ("formation.json", json!({"schema":"qr-order-stock-formation-v1",
                "source_plan_sha256":wire::hash(source)?,"details":formation,"accounts":self.bindings})),
            ("bindings.json", json!(self.bindings)),
            ("spec.json", Value::Object(spec)),
        ] {
            save(self.output, file, wire::canonical(&value)?.as_bytes())?;
        }
        Ok(())
    }
}
