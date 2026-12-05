//! Canonical JSON and identities shared with the existing service protocol.
use crate::error::{Error, Result};
use serde::de::{self, MapAccess, Visitor};
use serde::Deserializer;
use serde_json::{value::RawValue, Map, Value};
use sha2::{Digest, Sha256};
use std::borrow::Cow;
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

pub(crate) fn engineering_prefix(prefix: &str) -> bool {
    prefix.len() <= 43 && prefix.strip_prefix("qr_bt_eng_").is_some_and(|suffix|
        suffix.is_empty() || (suffix.len() > 1 && suffix.ends_with('_')))
        && prefix.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_')
}

pub fn fields(value: &Value, keys: &[&str]) -> bool {
    value
        .as_object()
        .is_some_and(|obj| obj.len() == keys.len() && keys.iter().all(|k| obj.contains_key(*k)))
}

pub fn text<'a>(value: &'a Value, key: &str) -> &'a str {
    value[key].as_str().unwrap_or("")
}

/// Identity of the frozen economic definition used by historical campaigns.
pub(crate) fn candidate_identity(experiment: &Value) -> Result<String> {
    let keys = ["lane", "formula", "sources", "timing", "universe", "holding_sessions",
        "decision_time", "execution_time", "timezone"];
    let fields = experiment.as_object().ok_or_else(|| Error::bad("invalid_candidate_definition"))?
        .iter().filter(|(key, _)| keys.contains(&key.as_str()))
        .map(|(key, value)| (key.clone(), match value.as_str() {
            Some(text) => Value::String(text.split_whitespace().collect::<Vec<_>>().join(" ")),
            None => value.clone(),
        })).collect();
    hash(&Value::Object(fields))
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

// Python's json.loads accepts byte strings in UTF-8, UTF-16, or UTF-32,
// detecting the endianness from a BOM or the initial zero-byte pattern. Keep
// the original bytes with the caller for its frozen SHA and decode only here.
fn json_text(bytes: &[u8]) -> Result<Cow<'_, str>> {
    #[derive(Clone, Copy)]
    enum Encoding { Utf8, Utf16Le, Utf16Be, Utf32Le, Utf32Be }
    let (encoding, content) = if let Some(rest) = bytes.strip_prefix(b"\x00\x00\xfe\xff") {
        (Encoding::Utf32Be, rest)
    } else if let Some(rest) = bytes.strip_prefix(b"\xff\xfe\x00\x00") {
        (Encoding::Utf32Le, rest)
    } else if let Some(rest) = bytes.strip_prefix(b"\xfe\xff") {
        (Encoding::Utf16Be, rest)
    } else if let Some(rest) = bytes.strip_prefix(b"\xff\xfe") {
        (Encoding::Utf16Le, rest)
    } else if let Some(rest) = bytes.strip_prefix(b"\xef\xbb\xbf") {
        (Encoding::Utf8, rest)
    } else if bytes.len() >= 4 && bytes[0] == 0 {
        (if bytes[1] == 0 { Encoding::Utf32Be } else { Encoding::Utf16Be }, bytes)
    } else if bytes.len() >= 4 && bytes[1] == 0 {
        (if bytes[2] == 0 && bytes[3] == 0 { Encoding::Utf32Le } else { Encoding::Utf16Le }, bytes)
    } else if bytes.len() == 2 && bytes[0] == 0 {
        (Encoding::Utf16Be, bytes)
    } else if bytes.len() == 2 && bytes[1] == 0 {
        (Encoding::Utf16Le, bytes)
    } else {
        (Encoding::Utf8, bytes)
    };
    let invalid = || Error::bad("invalid_json");
    match encoding {
        Encoding::Utf8 => std::str::from_utf8(content).map(Cow::Borrowed).map_err(|_| invalid()),
        Encoding::Utf16Le | Encoding::Utf16Be => {
            if content.len() % 2 != 0 { return Err(invalid()); }
            let values = content.chunks_exact(2).map(|c| {
                if matches!(encoding, Encoding::Utf16Le) {
                    u16::from_le_bytes([c[0], c[1]])
                } else {
                    u16::from_be_bytes([c[0], c[1]])
                }
            }).collect::<Vec<_>>();
            String::from_utf16(&values).map(Cow::Owned).map_err(|_| invalid())
        }
        Encoding::Utf32Le | Encoding::Utf32Be => {
            if content.len() % 4 != 0 { return Err(invalid()); }
            let mut output = String::new();
            for c in content.chunks_exact(4) {
                let word = [c[0], c[1], c[2], c[3]];
                let value = if matches!(encoding, Encoding::Utf32Le) {
                    u32::from_le_bytes(word)
                } else {
                    u32::from_be_bytes(word)
                };
                output.push(char::from_u32(value).ok_or_else(invalid)?);
            }
            Ok(Cow::Owned(output))
        }
    }
}

pub fn parse(bytes: &[u8]) -> Result<Value> {
    let text = json_text(bytes)?;
    let raw: &RawValue = serde_json::from_str(&text).map_err(json_error)?;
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

    #[test]
    fn python_json_byte_encodings_preserve_identity_and_reject_duplicates() {
        let original = "{\"中文\":[\"𝄞\",1]}";
        let expected = parse(original.as_bytes()).unwrap();
        let mut encodings = vec![original.as_bytes().to_vec(),
                                 [b"\xef\xbb\xbf".as_slice(), original.as_bytes()].concat()];
        for little in [true, false] {
            let mut utf16 = Vec::new();
            for word in original.encode_utf16() {
                utf16.extend(if little { word.to_le_bytes() } else { word.to_be_bytes() });
            }
            encodings.push(utf16.clone());
            encodings.push([if little { b"\xff\xfe".as_slice() } else { b"\xfe\xff".as_slice() }, &utf16].concat());
            let mut utf32 = Vec::new();
            for ch in original.chars() {
                let word = ch as u32;
                utf32.extend(if little { word.to_le_bytes() } else { word.to_be_bytes() });
            }
            encodings.push(utf32.clone());
            encodings.push([if little { b"\xff\xfe\x00\x00".as_slice() } else { b"\x00\x00\xfe\xff".as_slice() }, &utf32].concat());
        }
        for encoded in &encodings {
            assert_eq!(parse(encoded).unwrap(), expected);
        }
        assert_ne!(sha256(&encodings[0]), sha256(&encodings[2]));
        let duplicate: Vec<u8> = "{\"a\":{\"b\":1,\"b\":2}}".encode_utf16().flat_map(u16::to_le_bytes).collect();
        assert_eq!(parse(&duplicate).unwrap_err().code, "duplicate_json_field");
        assert_eq!(parse(b"\xff\xfe\x7b").unwrap_err().code, "invalid_json");
        assert_eq!(parse(b"\x00\x00\xfe\xff\x00\x11\x00\x00").unwrap_err().code, "invalid_json");
    }
}
