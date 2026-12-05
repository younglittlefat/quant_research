#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;

#[test]
fn compensated_add_remove_matches_frozen_pandas_bits() {
    // Deliberately large values make ordinary re-summing differ by several
    // ULPs; expected output was measured with frozen pandas 2.3.3.
    let values: Vec<_> = (0..50).map(|i| 1e16 + ((i * 7) % 13) as f64 * 2.0).collect();
    for (window, unusual, unusual_bits) in [
        (14, vec![9, 11, 20, 24], 0x4341c37937e08007_u64),
        (20, vec![12, 26], 0x4341c37937e08005_u64),
    ] {
        let result = trend_signal_rolling::rolling_mean(&values, window);
        assert!(result[..window-1].iter().all(Option::is_none));
        for (i, value) in result[window-1..].iter().enumerate() {
            let expected = if unusual.contains(&i) { unusual_bits } else { 0x4341c37937e08006_u64 };
            assert_eq!(value.unwrap().to_bits(), expected, "window {window}, output {i}");
        }
    }
}

#[test]
fn constant_values_remain_exact_after_many_sliding_updates() {
    let values = vec![0.1_f64; 70];
    let result = trend_signal_rolling::rolling_mean(&values, 20);
    assert!(result[19..].iter().all(|v| v.unwrap().to_bits() == 0.1_f64.to_bits()));
}
