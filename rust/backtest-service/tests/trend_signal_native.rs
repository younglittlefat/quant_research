#[path = "../src/trend_signal.rs"]
mod trend_signal;
#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;

use trend_signal::{Asset, Role};

// Expected values are from the NAS SHA-pinned trend.py on artificial
// component facts, before any funds or financial account are replayed.
#[test]
fn synthetic_policy_matches_frozen_python() {
    let mut assets = Vec::new();
    for i in 0..20 {
        assets.push(Asset { symbol: format!("S{i:02}"), score: Some((20 - i) as f64),
            cluster: if i < 12 { Some((i / 3) as i32) } else { None },
            sigma: Some(0.01 + 0.001 * (i % 10) as f64),
            intent: [Some(i < 10), Some(i % 3 != 0),
                     if i == 2 { None } else { Some(i % 4 != 0) }],
        });
    }
    let parent: [f64; 20] = [0.084, 0.15, 0.0, 0.113935294041873, 0.11393991589602495,
        0.0, 0.0981974264090218, 0.12607318211473398, 0.0, 0.08320053223582728,
        0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0];
    let direct: [f64; 20] = [0.047040000000000005, 0.15, 0.0, 0.08659082347182348,
        0.09115193271681997, 0.0, 0.07463004407085658, 0.12607318211473398, 0.0,
        0.06323240449922873, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0];
    let consensus: [f64; 20] = [0.047040000000000005, 0.15, 0.0, 0.08659082347182348,
        0.09115193271681997, 0.0, 0.07463004407085658, 0.15, 0.0,
        0.06323240449922873, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0];
    let simple: [f64; 20] = [0.07249283128528243, 0.15, 0.0, 0.10616992446050227,
        0.1093325264920217, 0.0, 0.09053806362415809, 0.14104543581195894, 0.0,
        0.07662863149148263, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0];
    for (role, expected) in [(Role::StateParent, parent), (Role::DirectParent, direct),
                              (Role::ConsensusTransfer, consensus), (Role::SimpleTransfer, simple)] {
        let formed = trend_signal::form(&assets, role).unwrap();
        for (i, (actual, expected)) in formed.target.iter().zip(expected).enumerate() {
            assert_eq!(actual.to_bits(), expected.to_bits(), "{role:?} column {i}");
        }
    }
}
