//! Restricted scalar compatibility with the frozen Source85 CSV round trip.
//!
//! Pandas 2.3.3 uses its `precise_xstrtod` reader by default, which is not a
//! correctly-rounded decimal parser. This accepts only finite values whose
//! decimal scale fits the price/volume range below; other inputs are rejected.
//! The string conversion and parser still require end-to-end parity evidence.
//!
//! The decimal accumulation and scaling follow pandas 2.3.3's tokenizer.c.
//! Copyright (c) 2008-2011, AQR Capital Management, LLC, Lambda Foundry, Inc.
//! and PyData Development Team. Copyright (c) 2011-2023, open source contributors.
//! All rights reserved.
//!
//! Redistribution and use in source and binary forms, with or without
//! modification, are permitted provided that the following conditions are met:
//! * Redistributions of source code must retain the above copyright notice,
//!   this list of conditions and the following disclaimer.
//! * Redistributions in binary form must reproduce the above copyright notice,
//!   this list of conditions and the following disclaimer in the documentation
//!   and/or other materials provided with the distribution.
//! * Neither the name of the copyright holder nor the names of its
//!   contributors may be used to endorse or promote products derived from
//!   this software without specific prior written permission.
//!
//! THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
//! AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
//! IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
//! ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
//! LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
//! CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
//! SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
//! INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
//! CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
//! ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
//! POSSIBILITY OF SUCH DAMAGE.

const POWERS: [f64; 23] = [1.0, 1e1, 1e2, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9,
    1e10, 1e11, 1e12, 1e13, 1e14, 1e15, 1e16, 1e17, 1e18, 1e19, 1e20, 1e21, 1e22];

/// Convert a finite f64 through the historical writer/reader decimal path.
/// Values outside the verified numeric domain are rejected, not rounded by a
/// different parser or silently accepted as equivalent.
pub fn roundtrip(value: f64) -> Result<f64, &'static str> {
    if !value.is_finite() { return Err("invalid_trend_csv_value"); }
    let rendered = format!("{value:?}");
    let (mantissa, scientific) = match rendered.find(['e', 'E']) {
        Some(at) => (&rendered[..at], rendered[at+1..].parse::<i32>()
            .map_err(|_| "invalid_trend_csv_exponent")?),
        None => (rendered.as_str(), 0),
    };
    let (negative, magnitude) = match mantissa.strip_prefix('-') {
        Some(rest) => (true, rest), None => (false, mantissa),
    };
    let (integer, fraction) = magnitude.split_once('.').unwrap_or((magnitude, ""));
    let mut digits = 0usize;
    let mut scale = scientific;
    let mut number = 0.0;
    for b in integer.bytes() {
        if !b.is_ascii_digit() { return Err("invalid_trend_csv_digits"); }
        if digits < 17 { number = number * 10.0 + f64::from(b - b'0'); digits += 1; }
        else { scale += 1; }
    }
    for b in fraction.bytes() {
        if !b.is_ascii_digit() { return Err("invalid_trend_csv_digits"); }
        if digits < 17 { number = number * 10.0 + f64::from(b - b'0'); digits += 1; scale -= 1; }
    }
    if digits == 0 || scale.unsigned_abs() as usize >= POWERS.len() {
        return Err("unsupported_trend_csv_scale");
    }
    if negative { number = -number; }
    let result = if scale > 0 { number * POWERS[scale as usize] }
        else { number / POWERS[scale.unsigned_abs() as usize] };
    if !result.is_finite() { return Err("unsupported_trend_csv_result"); }
    Ok(result)
}
