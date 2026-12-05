//! Finite-input rolling means matching pandas 2.3.3 for the frozen trend path.
//!
//! Kept separate because both the component volume filter and the Base's
//! account-specific ATR use the same historical rolling mean semantics.

/// NumPy's float64 pairwise reduction for short, contiguous vectors.
pub fn numpy_sum(values: &[f64]) -> f64 {
    if values.len() < 8 {
        let mut result = -0.0;
        for value in values {
            result += value;
        }
        return result;
    }
    if values.len() <= 128 {
        let mut acc = [0.0; 8];
        acc.copy_from_slice(&values[..8]);
        let end = values.len() - values.len() % 8;
        let mut i = 8;
        while i < end {
            for j in 0..8 {
                acc[j] += values[i + j];
            }
            i += 8;
        }
        let mut result =
            ((acc[0] + acc[1]) + (acc[2] + acc[3])) + ((acc[4] + acc[5]) + (acc[6] + acc[7]));
        for value in &values[end..] {
            result += value;
        }
        return result;
    }
    let mut middle = values.len() / 2;
    middle -= middle % 8;
    numpy_sum(&values[..middle]) + numpy_sum(&values[middle..])
}

pub fn rolling_mean(values: &[f64], window: usize) -> Vec<Option<f64>> {
    if window == 0 {
        return vec![None; values.len()];
    }
    let mut sum = 0.0;
    let mut add_compensation = 0.0;
    let mut remove_compensation = 0.0;
    let mut negative = 0usize;
    let mut consecutive = 0usize;
    let mut previous = values.first().copied().unwrap_or(0.0);
    let mut result = Vec::with_capacity(values.len());
    for (i, &value) in values.iter().enumerate() {
        if i >= window {
            let old = values[i - window];
            let y = -old - remove_compensation;
            let t = sum + y;
            remove_compensation = t - sum - y;
            sum = t;
            if old.is_sign_negative() {
                negative -= 1;
            }
        }
        let y = value - add_compensation;
        let t = sum + y;
        add_compensation = t - sum - y;
        sum = t;
        if value.is_sign_negative() {
            negative += 1;
        }
        if value == previous {
            consecutive += 1;
        } else {
            consecutive = 1;
        }
        previous = value;
        let count = (i + 1).min(window);
        if count < window {
            result.push(None);
        } else {
            let mut mean = sum / count as f64;
            if consecutive >= count {
                mean = previous;
            } else if (negative == 0 && mean < 0.0) || (negative == count && mean > 0.0) {
                mean = 0.0;
            }
            result.push(Some(mean));
        }
    }
    result
}
