#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;
#[path = "../src/trend_signal_momentum.rs"]
mod trend_signal_momentum;

#[test]
fn three_horizon_momentum_matches_frozen_pandas() {
    let bits = [0x3f7a545eb3321072, 0x3faff61903e219c9, 0x3f7d51f7e61c7a46,
        0x3faf737763b9b34a, 0x3f801ffa6f883736, 0x3fc150359d6c8b84,
        0x3f8195fae96898d0, 0x3fc14b07073f3aee, 0x3f8303bfd685f234,
        0x3fc7a1ecb0165ce3, 0x3f8471551045ac98, 0x3f86661bf4486a22,
        0x3fb136f268a0d92c, 0x3f8777e95f43b62c, 0x3fb14e20fb674bd6,
        0x3f88e8586e959aa7, 0x3fb105e521c12fa3, 0x3f8a4f0a0b521465,
        0x3fc1fcbb389a9f86, 0x3f8bb72434c8e038];
    let ranks = [20, 8, 19, 9, 18, 3, 17, 4, 16, 1, 15, 14, 6, 13, 5, 12, 7, 11, 2, 10];
    let input: Vec<Vec<_>> = (0..20).map(|i| (0..150).map(|j|
        10.0 + 0.07 * ((i*7+j*11)%13) as f64 + 0.004 * j as f64
             + 0.00003 * i as f64 * j as f64).collect()).collect();
    let actual = trend_signal_momentum::ranks(&input).unwrap();
    for (i, result) in actual.iter().enumerate() {
        let (value, rank) = result.unwrap();
        assert_eq!(value.to_bits(), bits[i], "asset {i}");
        assert_eq!(rank, ranks[i], "asset {i}");
    }
}

#[test]
fn incomplete_constant_and_tied_ranks_do_not_silently_proceed() {
    assert_eq!(trend_signal_momentum::score(&[10.0; 20]).unwrap(), None);
    assert_eq!(trend_signal_momentum::score(&[10.0; 130]).unwrap(), None);
    let close: Vec<_> = (0..30).map(|i| 10.0 + (i % 3) as f64 * 0.1).collect();
    assert_eq!(trend_signal_momentum::ranks(&[close.clone(), close]).unwrap_err(),
               "unsupported_trend_momentum_rank_tie");
}
