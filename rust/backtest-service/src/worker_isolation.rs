//! Engineering-write isolation gate.
//!
//! Engineering instances bind their queue and archive root to an installation
//! registered by the operator. Actual Windows directory identities are read
//! back at startup. This is the existing same-user engineering trust model:
//! it does not discover unknown instances or establish production isolation.
use crate::{error::{Error, Result}, wire};
use serde_json::Value;
use std::path::{Path, PathBuf};

pub(crate) fn is_link_or_reparse(metadata: &std::fs::Metadata) -> bool {
    if metadata.file_type().is_symlink() { return true; }
    #[cfg(windows)]
    { use std::os::windows::fs::MetadataExt; metadata.file_attributes() & 0x400 != 0 }
    #[cfg(not(windows))]
    { false }
}

#[derive(Clone)]
pub(crate) struct EngineeringRoot {
    prefix: String,
    root: PathBuf,
    identity: Value,
}

fn root_identity(expected: &Value, observed: &Value) -> Result<()> {
    if !wire::fields(expected, &["volume_serial", "file_index"])
        || !expected["volume_serial"].as_u64().is_some_and(|x| x > 0)
        || !expected["file_index"].as_u64().is_some_and(|x| x > 0)
        || expected != observed {
        return Err(Error::new("engineering_root_identity_differs", 503));
    }
    Ok(())
}

/// Registration is supplied by the operator-controlled installation, not by
/// a request. Both an existing engineering queue and a new isolated fixture
/// use their registered NAS directory identity.
pub(crate) fn register_engineering_root(prefix: &str, root: &Path, identity: &Value) -> Result<EngineeringRoot> {
    let name = root.to_str().ok_or_else(|| Error::bad("invalid_worker_archive_root"))?;
    if !wire::engineering_prefix(prefix) || !root.is_absolute() || !name.starts_with("\\\\") {
        return Err(Error::bad("invalid_worker_archive_root"));
    }
    let identities = collect_lineage(root)?;
    let observed = identities.as_array().and_then(|v| v.first()).ok_or_else(|| Error::bad("invalid_worker_archive_root"))?;
    root_identity(identity, observed)?;
    let root = root.canonicalize().map_err(|_| Error::bad("invalid_worker_archive_root"))?;
    Ok(EngineeringRoot { prefix:prefix.into(), root, identity:identity.clone() })
}

impl EngineeringRoot {
    pub(crate) fn matches(&self, prefix: &str, root: &Path) -> Result<()> {
        if prefix != self.prefix || root.canonicalize().ok().as_deref() != Some(self.root.as_path()) {
            return Err(Error::bad("invalid_worker_archive_root"));
        }
        let identities = collect_lineage(root)?;
        let observed = identities.as_array().and_then(|v| v.first()).ok_or_else(|| Error::bad("invalid_worker_archive_root"))?;
        root_identity(&self.identity, observed)
    }
}

fn lineage(value: &Value) -> Result<Vec<(u64, u64)>> {
    let entries = value.as_array().filter(|items| items.len() >= 2)
        .ok_or_else(|| Error::new("engineering_isolation_identity_unknown", 503))?;
    let identities: Vec<_> = entries.iter().map(|item| {
        if !wire::fields(item, &["volume_serial", "file_index"]) {
            return Err(Error::new("engineering_isolation_identity_unknown", 503));
        }
        let volume = item["volume_serial"].as_u64().filter(|n| *n != 0)
            .ok_or_else(|| Error::new("engineering_isolation_identity_unknown", 503))?;
        let index = item["file_index"].as_u64().filter(|n| *n != 0)
            .ok_or_else(|| Error::new("engineering_isolation_identity_unknown", 503))?;
        Ok((volume, index))
    }).collect::<Result<_>>()?;
    let mut seen = std::collections::BTreeSet::new();
    if identities.iter().any(|id| id.0 != identities[0].0 || !seen.insert(*id)) {
        return Err(Error::new("engineering_isolation_identity_unknown", 503));
    }
    Ok(identities)
}

/// Obtain every existing Windows directory's actual file-handle identity,
/// including the share root. Reparse points and unknown identities fail shut.
#[cfg(windows)]
pub(crate) fn collect_lineage(path: &std::path::Path) -> Result<Value> {
    use std::{fs::OpenOptions, os::windows::{fs::OpenOptionsExt, io::AsRawHandle}};
    use serde_json::json;
    #[repr(C)]
    #[derive(Default)]
    struct FileTime { low: u32, high: u32 }
    #[repr(C)]
    #[derive(Default)]
    struct HandleInformation {
        attributes:u32, created:FileTime, accessed:FileTime, written:FileTime,
        volume_serial:u32, size_high:u32, size_low:u32, links:u32, index_high:u32, index_low:u32,
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn GetFileInformationByHandle(handle: *mut std::ffi::c_void, info: *mut HandleInformation) -> i32;
    }
    if !path.is_absolute() || !path.to_string_lossy().starts_with("\\\\") {
        return Err(Error::new("engineering_isolation_identity_unknown", 503));
    }
    let mut identities = Vec::new();
    for component in path.ancestors() {
        let file = OpenOptions::new().access_mode(0x80).share_mode(0x7)
            .custom_flags(0x0200_0000 | 0x0020_0000)
            .security_qos_flags(0x0001_0000).open(component)
            .map_err(|_| Error::new("engineering_isolation_identity_unknown", 503))?;
        let mut info = HandleInformation::default();
        // The live File owns a valid handle and the target structure is
        // allocated for the duration of the Windows API call.
        let ok = unsafe { GetFileInformationByHandle(file.as_raw_handle(), &mut info) };
        let index = ((info.index_high as u64) << 32) | info.index_low as u64;
        if ok == 0 || info.attributes & 0x400 != 0 || info.attributes & 0x10 == 0
            || info.volume_serial == 0 || index == 0 {
            return Err(Error::new("engineering_isolation_identity_unknown", 503));
        }
        identities.push(json!({"volume_serial":info.volume_serial,"file_index":index}));
    }
    let value = Value::Array(identities);
    lineage(&value)?;
    Ok(value)
}

#[cfg(not(windows))]
pub(crate) fn collect_lineage(_: &std::path::Path) -> Result<Value> {
    Err(Error::new("engineering_isolation_identity_unknown", 503))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn engineering_root_registration_rejects_wrong_or_unknown_identity() {
        let actual = json!({"volume_serial":1, "file_index":23});
        assert!(root_identity(&actual, &actual).is_ok());
        assert_eq!(root_identity(&json!({"volume_serial":1,"file_index":24}), &actual).unwrap_err().code,
            "engineering_root_identity_differs");
        assert_eq!(root_identity(&json!({"volume_serial":0,"file_index":23}), &actual).unwrap_err().code,
            "engineering_root_identity_differs");
    }

    #[cfg(windows)]
    #[test]
    #[ignore = "requires the operator-selected independent NAS root"]
    fn windows_fixture_collects_real_file_identities() {
        let root = std::path::PathBuf::from(std::env::var("QR_RUST_TEST_ISOLATION_ROOT").expect("fixture root required"));
        let value = collect_lineage(&root).unwrap();
        let identities = lineage(&value).unwrap();
        let expected_volume: u64 = std::env::var("QR_RUST_TEST_ISOLATION_VOLUME").unwrap().parse().unwrap();
        let expected_file: u64 = std::env::var("QR_RUST_TEST_ISOLATION_FILE_ID").unwrap().parse().unwrap();
        assert_eq!(identities[0], (expected_volume, expected_file));
        println!("isolation_fixture_lineage={}", wire::canonical(&value).unwrap());
    }
}
