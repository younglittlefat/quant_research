//! Canonical JSON and identities shared with the existing service protocol.
use crate::error::{Error, Result};
use serde::de::{self, MapAccess, Visitor};
use serde::Deserializer;
use serde_json::{value::RawValue, Map, Value};
use sha2::{Digest, Sha256};
use std::fmt;

pub fn sha256(bytes: &[u8]) -> String {
    hex::encode(Sha256::digest(bytes))
}

pub fn token(value: &str) -> bool {
    let bytes = value.as_bytes();
    !bytes.is_empty()
        && bytes.len() <= 128
        && bytes[0].is_ascii_alphanumeric()
        && bytes
            .iter()
            .all(|b| b.is_ascii_alphanumeric() || b"_.:@-".contains(b))
}

fn lowercase_hex(s: &str, length: usize) -> bool {
    s.len() == length
        && s.bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

pub fn digest(s: &str) -> bool {
    lowercase_hex(s, 64)
}

pub fn run_id(s: &str) -> bool {
    lowercase_hex(s, 32)
}

pub fn member_name(s: &str) -> bool {
    !s.is_empty()
        && !s.bytes().any(|b| b < 32 || b == b'\\' || b == b':')
        && s.split('/').all(|p| !matches!(p, "" | "." | ".."))
}

pub fn fields(value: &Value, keys: &[&str]) -> bool {
    value
        .as_object()
        .is_some_and(|obj| obj.len() == keys.len() && keys.iter().all(|k| obj.contains_key(*k)))
}

pub fn text<'a>(value: &'a Value, key: &str) -> &'a str {
    value[key].as_str().unwrap_or("")
}

struct Object(usize);

impl<'a> Visitor<'a> for Object {
    type Value = Value;

    fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("a JSON object with unique keys")
    }

    fn visit_map<A>(self, mut source: A) -> std::result::Result<Value, A::Error>
    where
        A: MapAccess<'a>,
    {
        let mut map = Map::new();
        while let Some((key, raw)) = source.next_entry::<String, &RawValue>()? {
            if map.contains_key(&key) {
                return Err(de::Error::custom("duplicate_json_field"));
            }
            let parsed = decode(raw.get(), self.0 + 1).map_err(de::Error::custom)?;
            map.insert(key, parsed);
        }
        Ok(Value::Object(map))
    }
}

fn json_error(error: serde_json::Error) -> Error {
    let message = error.to_string();
    if message.starts_with("duplicate_json_field") {
        Error::bad("duplicate_json_field")
    } else {
        Error::bad("invalid_json")
    }
}

fn decode(raw: &str, depth: usize) -> Result<Value> {
    if depth > 128 {
        return Err(Error::bad("invalid_json"));
    }
    match raw.as_bytes().first() {
        Some(b'{') => serde_json::Deserializer::from_str(raw)
            .deserialize_map(Object(depth))
            .map_err(json_error),
        Some(b'[') => serde_json::from_str::<Vec<&RawValue>>(raw)
            .map_err(json_error)?
            .into_iter()
            .map(|item| decode(item.get(), depth + 1))
            .collect::<Result<Vec<_>>>()
            .map(Value::Array),
        _ => serde_json::from_str(raw).map_err(json_error),
    }
}

pub fn parse(bytes: &[u8]) -> Result<Value> {
    let bytes = bytes.strip_prefix(b"\xef\xbb\xbf").unwrap_or(bytes);
    let raw: &RawValue = serde_json::from_slice(bytes).map_err(json_error)?;
    decode(raw.get(), 0)
}

fn write_float(out: &mut String, value: f64) -> Result<()> {
    if !value.is_finite() {
        return Err(Error::bad("invalid_json_number"));
    }
    if value.is_sign_negative() {
        out.push('-');
    }
    if value == 0.0 {
        out.push_str("0.0");
        return Ok(());
    }

    let mut buf = ryu::Buffer::new();
    let raw = buf.format_finite(value.abs());
    let (mantissa, adjustment) = raw
        .split_once('e')
        .map(|(m, e)| (m, e.parse::<i32>().unwrap()))
        .unwrap_or((raw, 0));
    let base = mantissa
        .split_once('.')
        .map_or(mantissa.len(), |(a, _)| a.len());
    let digits: String = mantissa.chars().filter(|&c| c != '.').collect();
    let first = digits.len() - digits.trim_start_matches('0').len();
    let significant = digits[first..].trim_end_matches('0');
    let exponent = adjustment + base as i32 - first as i32 - 1;
    if !(-4..16).contains(&exponent) {
        out.push_str(&significant[..1]);
        if significant.len() > 1 {
            out.push('.');
            out.push_str(&significant[1..]);
        }
        out.push_str(&format!(
            "e{}{:02}",
            if exponent < 0 { '-' } else { '+' },
            exponent.abs()
        ));
    } else if exponent < 0 {
        out.push_str("0.");
        out.extend(std::iter::repeat('0').take((-exponent - 1) as usize));
        out.push_str(significant);
    } else {
        let position = exponent as usize + 1;
        if position >= significant.len() {
            out.push_str(significant);
            out.extend(std::iter::repeat('0').take(position - significant.len()));
            out.push_str(".0");
        } else {
            out.push_str(&significant[..position]);
            out.push('.');
            out.push_str(&significant[position..]);
        }
    }
    Ok(())
}

fn emit(value: &Value, out: &mut String) -> Result<()> {
    match value {
        Value::Number(n) => {
            let number = n.to_string();
            if number.contains(['.', 'e', 'E']) {
                write_float(
                    out,
                    n.as_f64()
                        .ok_or_else(|| Error::bad("invalid_json_number"))?,
                )?;
            } else {
                out.push_str(if number == "-0" { "0" } else { &number });
            }
        }
        Value::Array(items) => {
            out.push('[');
            for (i, val) in items.iter().enumerate() {
                if i > 0 {
                    out.push(',');
                }
                emit(val, out)?;
            }
            out.push(']');
        }
        Value::Object(obj) => {
            out.push('{');
            let mut keys: Vec<_> = obj.keys().collect();
            keys.sort_unstable();
            for (i, key) in keys.into_iter().enumerate() {
                if i > 0 {
                    out.push(',');
                }
                out.push_str(&serde_json::to_string(key).map_err(json_error)?);
                out.push(':');
                emit(&obj[key], out)?;
            }
            out.push('}');
        }
        _ => out.push_str(&serde_json::to_string(value).map_err(json_error)?),
    }
    Ok(())
}

pub fn canonical(value: &Value) -> Result<String> {
    let mut out = String::new();
    emit(value, &mut out)?;
    Ok(out)
}

pub fn hash(value: &Value) -> Result<String> {
    Ok(sha256(canonical(value)?.as_bytes()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn python_canonicalization() {
        let data = parse(
            br#"{"z":[-0,-0.0,1e16,1e15,1e-4,1e-5,1.0,1e20,18446744073709551616],"x":"\u4e2d"}"#,
        )
        .unwrap();
        assert_eq!(
            canonical(&data).unwrap(),
            r#"{"x":"中","z":[0,-0.0,1e+16,1000000000000000.0,0.0001,1e-05,1.0,1e+20,18446744073709551616]}"#
        );
    }

    #[test]
    fn nested_duplicate_is_rejected() {
        assert_eq!(
            parse(br#"{"a":[{"x":1,"x":2}]}"#).unwrap_err().code,
            "duplicate_json_field"
        );
        assert!(parse(br#"{"x":1}garbage"#).is_err());
    }
}
