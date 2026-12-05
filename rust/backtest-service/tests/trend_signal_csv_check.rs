//! Standalone engineering comparator; built with rustc, not registered as a runner.
//! Input: magic QR62CSV1, u64 record count, then little-endian triples of f64
//! bits: (source value, multiplier, frozen Python result). Output is a new JSON
//! file; existing output is never overwritten. No financial account is run.

#[cfg(not(test))]
#[path = "../src/trend_signal_csv.rs"]
mod trend_signal_csv;

#[cfg(not(test))]
fn run() -> Result<bool, Box<dyn std::error::Error>> {
    use std::{env, fs::{self, OpenOptions}, io::Write, path::Path};
    let args: Vec<_> = env::args_os().collect();
    if args.len() != 3 { return Err("usage: trend_signal_csv_check INPUT OUTPUT".into()); }
    let input = fs::read(Path::new(&args[1]))?;
    if input.len() < 16 || &input[..8] != b"QR62CSV1" { return Err("invalid_header".into()); }
    let count = u64::from_le_bytes(input[8..16].try_into()?) as usize;
    let expected_len = count.checked_mul(24).and_then(|n| n.checked_add(16))
        .ok_or("invalid_count")?;
    if input.len() != expected_len { return Err("invalid_input_length".into()); }
    let mut errors = 0usize;
    let mut mismatches = 0usize;
    let mut first = Vec::new();
    for (index, record) in input[16..].chunks_exact(24).enumerate() {
        let source = f64::from_bits(u64::from_le_bytes(record[..8].try_into()?));
        let factor = f64::from_bits(u64::from_le_bytes(record[8..16].try_into()?));
        let expected = u64::from_le_bytes(record[16..24].try_into()?);
        match trend_signal_csv::roundtrip(source * factor) {
            Ok(actual) if actual.to_bits() == expected => {},
            Ok(actual) => {
                mismatches += 1;
                if first.len() < 10 {
                    first.push(format!("{{\"index\":{index},\"source_bits\":\"{:016x}\",\"factor_bits\":\"{:016x}\",\"expected_bits\":\"{expected:016x}\",\"actual_bits\":\"{:016x}\"}}", source.to_bits(), factor.to_bits(), actual.to_bits()));
                }
            }
            Err(_) => {
                errors += 1;
                if first.len() < 10 {
                    first.push(format!("{{\"index\":{index},\"source_bits\":\"{:016x}\",\"factor_bits\":\"{:016x}\",\"expected_bits\":\"{expected:016x}\",\"actual_bits\":null}}", source.to_bits(), factor.to_bits()));
                }
            }
        }
    }
    let passed = errors == 0 && mismatches == 0;
    let json = format!("{{\"schema\":\"qr-trend-csv-scalar-check-v1\",\"records\":{count},\"mismatches\":{mismatches},\"errors\":{errors},\"first_differences\":[{}],\"status\":\"{}\"}}\n", first.join(","), if passed { "passed" } else { "failed" });
    let mut output = OpenOptions::new().write(true).create_new(true).open(Path::new(&args[2]))?;
    output.write_all(json.as_bytes())?;
    output.sync_all()?;
    Ok(passed)
}

#[cfg(not(test))]
fn main() {
    match run() {
        Ok(true) => (),
        Ok(false) => std::process::exit(1),
        Err(error) => { eprintln!("{error}"); std::process::exit(2); }
    }
}
