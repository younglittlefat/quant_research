//! Test-only disposable directories with verified deletion boundaries.
use std::{fs, path::{Path, PathBuf}};

fn parent() -> PathBuf {
    #[cfg(windows)]
    let path = PathBuf::from("D:/cleanup");
    #[cfg(not(windows))]
    let path = std::env::temp_dir();
    let metadata = fs::symlink_metadata(&path).expect("fixture parent must exist");
    assert!(metadata.is_dir() && !crate::worker_isolation::is_link_or_reparse(&metadata));
    path.canonicalize().expect("fixture parent must already exist")
}

pub(crate) fn create(prefix: &str) -> PathBuf {
    assert!(!prefix.is_empty() && prefix.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-'));
    let path = parent().join(format!("{prefix}-{}", uuid::Uuid::new_v4().simple()));
    fs::create_dir(&path).expect("create fresh fixture directory");
    path
}

pub(crate) fn cleanup(path: &Path, prefix: &str) {
    let metadata = fs::symlink_metadata(path).expect("fixture directory exists");
    assert!(metadata.is_dir() && !crate::worker_isolation::is_link_or_reparse(&metadata));
    let name = path.file_name().and_then(|n| n.to_str()).expect("fixture name");
    let suffix = name.strip_prefix(&format!("{prefix}-")).expect("fixture prefix");
    assert!(crate::wire::run_id(suffix));
    let resolved = path.canonicalize().expect("resolve fixture target");
    assert!(resolved.is_absolute() && resolved.parent() == Some(parent().as_path()) && resolved.file_name() == path.file_name());
    fs::remove_dir_all(resolved).expect("remove only verified fixture directory");
}
