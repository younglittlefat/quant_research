#[path = "../src/trend_signal_csv.rs"]
mod trend_signal_csv;

#[test]
fn synthetic_adjustment_csv_matches_default_pandas_reader() {
    let expected = [0x3fe75c28f94988b0, 0x3fe806056bbacdd3, 0x3fe8b146623a2a12,
        0x3fe95debdcc79d69, 0x3fea0bf5db6327dc, 0x3feabb645e0cc966,
        0x3feb6c3764c4820d, 0x3fec1e6eef8a51cc, 0x3fecd20afe5e38a7,
        0x3fed870b9140369a, 0x3fee3d70a8304ba9, 0x3feef53a432e77cf,
        0x3fefae68623abb11, 0x3fee6e9791e83646, 0x3fe7b3b10b040a78,
        0x3fe85e8925f7ba46, 0x3fe90ac5c4f9812c, 0x3fe9b866e8095f2e,
        0x3fea676c8f275447, 0x3feb17d6ba53607d];
    for i in 0..20 {
        let raw = 0.73 + 0.001 * ((i * 17) % 231) as f64;
        let factor = 1.000000009 + 0.005 * (i % 13) as f64;
        let direct = raw * factor;
        let parsed = trend_signal_csv::roundtrip(direct).unwrap();
        assert_eq!(parsed.to_bits(), expected[i], "price {i}");
        if i == 11 { assert_ne!(direct.to_bits(), parsed.to_bits()); }
    }
}

#[test]
fn reject_unsupported_numeric_inputs() {
    assert!(trend_signal_csv::roundtrip(f64::NAN).is_err());
    assert!(trend_signal_csv::roundtrip(f64::INFINITY).is_err());
    assert!(trend_signal_csv::roundtrip(1e-100).is_err());
    assert_eq!(trend_signal_csv::roundtrip(0.0).unwrap().to_bits(), 0.0_f64.to_bits());
}
