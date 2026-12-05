//! Native BLAS used by the frozen AER covariance calculation.
//!
//! NumPy's historical calculation calls an ILP64 OpenBLAS build. Its reduction
//! order affects target weights at the last bit, so an arbitrary scalar matrix
//! multiplication is not an interchangeable implementation. The caller must
//! supply the pinned native library in the service's trusted release directory.

use crate::metrics;

pub const OPENBLAS_SHA256: &str =
    "6547e9fb966e9773caee2755e91a8bf4d6f3a2f0eebf9646b0158f8675ea4ab5";

/// Layout of the pandas risk window before the original transposition.
#[derive(Clone, Copy, Debug)]
pub enum RiskLayout {
    /// Each security's 63 observations are contiguous, as in the frozen Parquet source.
    ColumnContiguous,
    /// Each observation's securities are contiguous.
    RowContiguous,
}

#[cfg(windows)]
mod windows {
    use super::{metrics, RiskLayout, OPENBLAS_SHA256};
    use sha2::{Digest, Sha256};
    use std::{ffi::c_void, fs::{self, File, OpenOptions}, io::Read,
        os::windows::{ffi::OsStrExt, fs::OpenOptionsExt}, path::Path, ptr};

    type Dsyrk = unsafe extern "C" fn(i32, i32, i32, i64, i64, f64, *const f64, i64, f64, *mut f64, i64);
    type Dgemv = unsafe extern "C" fn(i32, i32, i64, i64, f64, *const f64, i64, *const f64, i64, f64, *mut f64, i64);
    type Ddot = unsafe extern "C" fn(i64, *const f64, i64, *const f64, i64) -> f64;

    #[link(name = "kernel32")]
    extern "system" {
        fn LoadLibraryExW(name: *const u16, file: *mut c_void, flags: u32) -> *mut c_void;
        fn GetProcAddress(module: *mut c_void, name: *const u8) -> *mut c_void;
        fn FreeLibrary(module: *mut c_void) -> i32;
    }

    pub struct AerBlas {
        module: *mut c_void,
        // Deny write/delete sharing while the verified DLL is loaded.
        _file: File,
        dsyrk: Dsyrk,
        dgemv: Dgemv,
        ddot: Ddot,
    }

    impl Drop for AerBlas {
        fn drop(&mut self) { unsafe { FreeLibrary(self.module); } }
    }

    impl AerBlas {
        /// Open the exact frozen library. No Python interpreter is loaded.
        pub fn load(path: &Path) -> Result<Self, &'static str> {
            let path = fs::canonicalize(path).map_err(|_| "aer_blas_path")?;
            let mut file = OpenOptions::new().read(true).share_mode(1).open(&path)
                .map_err(|_| "aer_blas_open")?;
            let mut bytes = Vec::new();
            file.read_to_end(&mut bytes).map_err(|_| "aer_blas_read")?;
            if hex::encode(Sha256::digest(&bytes)) != OPENBLAS_SHA256 {
                return Err("aer_blas_digest");
            }
            let wide = path.as_os_str().encode_wide().chain(Some(0)).collect::<Vec<_>>();
            // The release directory and the Windows system directory are the only
            // DLL dependency search locations; the working directory is excluded.
            let module = unsafe { LoadLibraryExW(wide.as_ptr(), ptr::null_mut(), 0x100 | 0x800) };
            if module.is_null() { return Err("aer_blas_load"); }
            unsafe {
                let a = GetProcAddress(module, b"scipy_cblas_dsyrk64_\0".as_ptr());
                let b = GetProcAddress(module, b"scipy_cblas_dgemv64_\0".as_ptr());
                let c = GetProcAddress(module, b"scipy_cblas_ddot64_\0".as_ptr());
                if a.is_null() || b.is_null() || c.is_null() {
                    FreeLibrary(module);
                    return Err("aer_blas_symbols");
                }
                Ok(Self { module, _file: file, dsyrk: std::mem::transmute::<*mut c_void, Dsyrk>(a),
                    dgemv: std::mem::transmute::<*mut c_void, Dgemv>(b),
                    ddot: std::mem::transmute::<*mut c_void, Ddot>(c) })
            }
        }

        /// pandas/NumPy sample covariance for a complete 63-session window.
        /// Input rows are chronological, columns are in the frozen code order.
        pub fn covariance(&self, rows: &[Vec<f64>], layout: RiskLayout) -> Result<Vec<f64>, &'static str> {
            let n = rows.first().map_or(0, Vec::len);
            if rows.len() != 63 || n == 0 || n > 1024 || rows.iter().any(|r|
                r.len() != n || r.iter().any(|v| !v.is_finite())) {
                return Err("aer_invalid_covariance_input");
            }
            let mut centered = vec![0.0; n * 63];
            for j in 0..n {
                let col = rows.iter().map(|row| row[j]).collect::<Vec<_>>();
                let sum = match layout {
                    RiskLayout::ColumnContiguous => metrics::numpy_sum(&col, |x| x),
                    RiskLayout::RowContiguous => col.iter().copied().sum(),
                };
                let mean = sum / 63.0;
                for i in 0..63 { centered[j * 63 + i] = col[i] - mean; }
            }
            let mut cov = vec![0.0; n * n];
            unsafe { (self.dsyrk)(101, 122, 111, n as i64, 63, 1.0, centered.as_ptr(),
                63, 0.0, cov.as_mut_ptr(), n as i64); }
            for i in 0..n {
                for j in 0..i { cov[j * n + i] = cov[i * n + j]; }
            }
            let scale = 1.0 / 62.0;
            for v in &mut cov { *v *= scale; }
            if cov.iter().any(|v| !v.is_finite()) { return Err("aer_invalid_covariance"); }
            Ok(cov)
        }

        /// NumPy's `cov` dot-product path for the frozen T43 formation. NumPy
        /// uses a vector dot for one security; for multiple securities it uses
        /// the upper symmetric triangle and then mirrors it. The lower-triangle
        /// path above remains unchanged for the independently verified AER
        /// carrier, because BLAS reduction order can change the last bit.
        pub fn covariance_numpy(&self, rows: &[Vec<f64>], layout: RiskLayout) -> Result<Vec<f64>, &'static str> {
            let n = rows.first().map_or(0, Vec::len);
            if rows.len() != 63 || n == 0 || n > 1024 || rows.iter().any(|r|
                r.len() != n || r.iter().any(|v| !v.is_finite())) {
                return Err("aer_invalid_covariance_input");
            }
            let mut centered = vec![0.0; n * 63];
            for j in 0..n {
                let col = rows.iter().map(|row| row[j]).collect::<Vec<_>>();
                let sum = match layout {
                    RiskLayout::ColumnContiguous => metrics::numpy_sum(&col, |x| x),
                    RiskLayout::RowContiguous => col.iter().copied().sum(),
                };
                let mean = sum / 63.0;
                for i in 0..63 { centered[j * 63 + i] = col[i] - mean; }
            }
            let mut cov = vec![0.0; n * n];
            unsafe {
                if n == 1 {
                    cov[0] = (self.ddot)(63, centered.as_ptr(), 1, centered.as_ptr(), 1);
                } else {
                    (self.dsyrk)(101, 121, 111, n as i64, 63, 1.0, centered.as_ptr(),
                        63, 0.0, cov.as_mut_ptr(), n as i64);
                }
            }
            for i in 0..n {
                for j in 0..i { cov[i * n + j] = cov[j * n + i]; }
            }
            let scale = 1.0 / 62.0;
            for value in &mut cov { *value *= scale; }
            if cov.iter().any(|v| !v.is_finite()) { return Err("aer_invalid_covariance"); }
            Ok(cov)
        }

        /// Preserve NumPy's `weights @ covariance @ weights` operation order.
        pub fn quadratic(&self, cov: &[f64], weights: &[f64]) -> Result<f64, &'static str> {
            let n = weights.len();
            if n == 0 || n > 1024 || cov.len() != n * n || weights.iter().any(|v| !v.is_finite())
                || cov.iter().any(|v| !v.is_finite()) { return Err("aer_invalid_quadratic_input"); }
            let mut tmp = vec![0.0; n];
            unsafe {
                (self.dgemv)(101, 112, n as i64, n as i64, 1.0, cov.as_ptr(), n as i64,
                    weights.as_ptr(), 1, 0.0, tmp.as_mut_ptr(), 1);
                let value = (self.ddot)(n as i64, tmp.as_ptr(), 1, weights.as_ptr(), 1);
                if !value.is_finite() { return Err("aer_invalid_quadratic"); }
                Ok(value)
            }
        }
    }
}

#[cfg(windows)]
pub use windows::AerBlas;

#[cfg(not(windows))]
pub struct AerBlas;

#[cfg(not(windows))]
impl AerBlas {
    pub fn load(_: &std::path::Path) -> Result<Self, &'static str> { Err("aer_blas_unsupported_platform") }
    pub fn covariance(&self, _: &[Vec<f64>], _: RiskLayout) -> Result<Vec<f64>, &'static str> {
        Err("aer_blas_unsupported_platform")
    }
    pub fn covariance_numpy(&self, _: &[Vec<f64>], _: RiskLayout) -> Result<Vec<f64>, &'static str> {
        Err("aer_blas_unsupported_platform")
    }
    pub fn quadratic(&self, _: &[f64], _: &[f64]) -> Result<f64, &'static str> {
        Err("aer_blas_unsupported_platform")
    }
}
