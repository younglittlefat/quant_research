#[path = "../src/trend_signal_volatility.rs"]
mod trend_signal_volatility;

use trend_signal_volatility::{volatility, VolatilityPolicy};

#[test]
fn ewma_policies_match_frozen_pandas_bit_patterns() {
    let candidate = [
        0x3fa304d0b10f55c0, 0x3fa0887cbca567ca, 0x3fa321588683d043, 0x3fa0ae28fbba0d23,
        0x3f9edf886d1d6560, 0x3fa0f5a649c4d83e, 0x3f9f670ef9c423f5, 0x3fa11bd7a084ba8f,
        0x3f9fb00ba1217870, 0x3fa1647230b6ff50, 0x3fa01d1482da7366, 0x3fa18b19db0eac04,
        0x3fa0422f1b2d8ced,
    ];
    let base = [
        0x3fa304d0b10f55c2, 0x3fa0887cbca567cb, 0x3fa321588683d045, 0x3fa0ae28fbba0d25,
        0x3f9edf886d1d6564, 0x3fa0f5a649c4d83f, 0x3f9f670ef9c423fb, 0x3fa11bd7a084ba91,
        0x3f9fb00ba1217875, 0x3fa1647230b6ff52, 0x3fa01d1482da7368, 0x3fa18b19db0eac06,
        0x3fa0422f1b2d8cee,
    ];
    for i in 0..20 {
        let close: Vec<_> = (0..40)
            .map(|j| 10.0 + 0.07 * ((i * 7 + j * 11) % 13) as f64).collect();
        let c = volatility(&close, VolatilityPolicy::Trend62Candidate).unwrap().unwrap();
        let b = volatility(&close, VolatilityPolicy::DeployedBase).unwrap().unwrap();
        assert_eq!(c.to_bits(), candidate[i % 13], "candidate asset {i}");
        assert_eq!(b.to_bits(), base[i % 13], "Base asset {i}");
    }
}

#[test]
fn warmup_floor_and_invalid_values_follow_declared_contract() {
    for role in [VolatilityPolicy::Trend62Candidate, VolatilityPolicy::DeployedBase] {
        assert_eq!(volatility(&[], role).unwrap(), None);
        assert_eq!(volatility(&[10.0], role).unwrap(), None);
        assert_eq!(volatility(&[10.0, 10.0], role).unwrap(), Some(0.0001));
        assert_eq!(volatility(&[10.0, 10.0, 10.0], role).unwrap(), Some(0.0001));
        assert!(volatility(&[10.0, f64::NAN], role).is_err());
        assert!(volatility(&[10.0, 0.0], role).is_err());
    }
}
