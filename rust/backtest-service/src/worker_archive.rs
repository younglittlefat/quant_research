//! Content-addressed objects and catalog readback for registered engineering
//! instances. Production deployment still requires protected permissions.
use crate::{error::{Error, Result}, queue::Store, wire, worker_isolation::is_link_or_reparse};
use mysql::prelude::Queryable;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{collections::BTreeMap, fs::{self, File, OpenOptions}, io::{self, Read, Write}, path::{Path, PathBuf}, sync::Arc};

#[derive(Clone)]
pub struct Archive {
    root: PathBuf,
    store: Arc<Store>,
    #[cfg(test)]
    readback_count: Arc<std::sync::atomic::AtomicUsize>,
}

impl Archive {
    pub(crate) fn namespace(&self) -> (&str, &str) { self.store.namespace() }

    pub(crate) fn shares_store(&self, store: &Store) -> bool {
        std::ptr::eq(self.store.as_ref(), store)
    }

    #[cfg(test)]
    pub(crate) fn for_fixture(root: &Path, store: Arc<Store>) -> Result<Self> {
        Self::checked(root, store)
    }

    /// The store must carry the operator-registered engineering root; direct
    /// fixture access is confined to test builds.
    pub fn new(root: &Path, store: Arc<Store>) -> Result<Self> {
        store.check_engineering_root(root)?;
        Self::checked(root, store)
    }

    fn checked(root: &Path, store: Arc<Store>) -> Result<Self> {
        if store.namespace().1 != "engineering" || !root.is_absolute()
            || !fs::symlink_metadata(root).is_ok_and(|m| m.file_type().is_dir() && !is_link_or_reparse(&m)) {
            return Err(Error::bad("invalid_worker_archive_root"));
        }
        Ok(Self { root: root.canonicalize().map_err(|_| Error::bad("invalid_worker_archive_root"))?, store,
            #[cfg(test)] readback_count: Default::default() })
    }

    /// Archive exactly these bytes and return the service wire reference.
    pub fn put_bytes(&self, data: &[u8]) -> Result<Value> {
        let digest = wire::sha256(data);
        self.store_object(&digest, data.len() as u64, &mut io::Cursor::new(data))
    }

    /// Hash, stage and recheck a file without loading its full contents.
    pub fn put_file(&self, path: &Path) -> Result<Value> {
        let metadata = fs::symlink_metadata(path).map_err(|_| Error::bad("archive_source_unavailable"))?;
        if !metadata.is_file() || is_link_or_reparse(&metadata) { return Err(Error::bad("archive_source_unavailable")); }
        let (digest, size) = file_identity(path)?;
        let mut source = File::open(path).map_err(|_| Error::bad("archive_source_unavailable"))?;
        self.store_object(&digest, size, &mut source)
    }

    /// Archive a path only under the SHA/byte identity frozen by the audit.
    /// The target is catalogued and read back before the source is checked
    /// again. This does not replace protected ACLs or stable directory handles
    /// against concurrent modification by a privileged writer.
    pub fn put_verified_file(&self, path: &Path, expected: &Value) -> Result<Value> {
        let (digest, size) = self.reference(expected)?;
        verify_source(path, digest, size)?;
        let mut source = File::open(path).map_err(|_| Error::bad("verified_evidence_changed"))?;
        let reference = self.store_object(digest, size, &mut source)?;
        if &reference != expected { return Err(Error::bad("verified_evidence_changed")); }
        verify_source(path, digest, size)?;
        Ok(reference)
    }

    /// Archive every member of an audited tree and return the bundle reference
    /// with its canonical bytes. The final queue transaction verifies the stored bundle and members.
    pub fn put_verified_tree(&self, root: &Path, expected: &Value) -> Result<(Value, Vec<u8>)> {
        let bundle = crate::native_sealing::bundle(expected)?;
        let wanted = expected.as_object().ok_or_else(|| Error::bad("invalid_verified_inventory"))?;
        let sources = tree_paths(root)?;
        if sources.len() != wanted.len() || sources.keys().any(|name| !wanted.contains_key(name)) {
            return Err(Error::bad("verified_evidence_changed"));
        }
        // The bundle already validates shared digest sizes. Archive each
        // content identity once and verify every logical path below.
        let mut objects = BTreeMap::new();
        for (name, path) in &sources {
            let item = &wanted[name];
            let (digest, _) = self.reference(item)?;
            objects.entry(digest).or_insert((path, item));
        }
        let jobs = objects.into_values().collect::<Vec<_>>();
        for_each_bounded(&jobs, |(path,item)| {
            if &self.put_verified_file(path, item)? != *item {
                return Err(Error::bad("verified_evidence_changed"));
            }
            Ok(())
        })?;
        let after = tree_paths(root)?;
        if after.len() != wanted.len() || after.keys().any(|name| !wanted.contains_key(name)) {
            return Err(Error::bad("verified_evidence_changed"));
        }
        let checks = after.iter().map(|(name,path)|
            wanted.get(name).map(|item| (path,item)).ok_or_else(|| Error::bad("verified_evidence_changed")))
            .collect::<Result<Vec<_>>>()?;
        for_each_bounded(&checks, |(path,item)| {
            let (digest, bytes) = self.reference(item)?;
            verify_source(path, digest, bytes)
        })?;
        let bundle_ref = self.put_bytes(&bundle)?;
        // complete_normal verifies all distinct stored members before publishing.
        Ok((bundle_ref, bundle))
    }

    /// Validate the bundle and all distinct referenced CAS objects against
    /// the catalog and the audited inventory.
    pub fn read_verified_bundle(&self, expected: &Value, bundle_ref: &Value) -> Result<Vec<u8>> {
        let wanted = expected.as_object().ok_or_else(|| Error::bad("invalid_verified_inventory"))?;
        let expected_bundle = crate::native_sealing::bundle(expected)?;
        let bundle = self.read(bundle_ref)?;
        if bundle != expected_bundle { return Err(Error::bad("verified_evidence_changed")); }
        // Multiple roles may cite the same immutable bytes.
        let mut seen = BTreeMap::new();
        for item in wanted.values() {
            let (digest, size) = self.reference(item)?;
            if let Some((previous,_)) = seen.insert(digest, (size,item)) {
                if previous != size { return Err(Error::bad("inconsistent_archive_reference_size")); }
            }
        }
        let references = seen.into_values().map(|(_,item)| item).collect::<Vec<_>>();
        for_each_bounded(&references, |item| self.verify_reference(item))?;
        Ok(bundle)
    }

    fn store_object(&self, digest: &str, size: u64, source: &mut impl Read) -> Result<Value> {
        let (target, uri) = self.coordinates(digest, true)?;
        match fs::symlink_metadata(&target) {
            Ok(_) => verify_file(&target, digest, size)?,
            Err(e) if e.kind() == io::ErrorKind::NotFound => {
                let partial = target.with_file_name(format!("{}.{}.partial", digest, uuid::Uuid::new_v4().simple()));
                let mut staged = OpenOptions::new().write(true).create_new(true).open(&partial)
                    .map_err(|_| Error::bad("archive_write_unavailable"))?;
                io::copy(source, &mut staged).and_then(|_| staged.flush()).and_then(|_| staged.sync_all())
                    .map_err(|_| Error::bad("archive_write_unavailable"))?;
                drop(staged);
                verify_file(&partial, digest, size)?;
                match fs::hard_link(&partial, &target) {
                    Ok(()) => { fs::remove_file(&partial).map_err(|_| Error::bad("archive_write_unavailable"))?; }
                    Err(e) if e.kind() == io::ErrorKind::AlreadyExists => {
                        verify_file(&target, digest, size)?;
                        fs::remove_file(&partial).map_err(|_| Error::bad("archive_write_unavailable"))?;
                    }
                    Err(_) => return Err(Error::bad("archive_publish_unavailable")),
                }
            }
            Err(_) => return Err(Error::bad("archive_write_unavailable")),
        }
        self.register(digest, size, &uri)?;
        let reference = json!({"sha256":digest,"bytes":size});
        self.verify_reference(&reference)?;
        Ok(reference)
    }

    fn register(&self, digest: &str, size: u64, uri: &str) -> Result<()> {
        if size > i64::MAX as u64 { return Err(Error::bad("invalid_archive_size")); }
        let mut conn = self.store.connection().map_err(|_| Error::new("archive_catalog_connection_unavailable", 503))?;
        let mut tx = conn.start_transaction(mysql::TxOpts::default()).map_err(catalog_error)?;
        tx.exec_drop(format!("INSERT IGNORE INTO {} (sha256,byte_size,uri) VALUES (?,?,?)", self.store.table("object")),
            (digest, size, uri)).map_err(catalog_error)?;
        // Duplicate INSERT IGNORE already takes a shared row lock. Upgrading
        // multiple duplicate writers to FOR UPDATE can deadlock; a shared
        // locking read protects this comparison through commit without an
        // unnecessary lock upgrade.
        let found: Option<(u64, String)> = tx.exec_first(format!("SELECT byte_size,uri FROM {} WHERE sha256=? FOR SHARE", self.store.table("object")), (digest,))
            .map_err(catalog_error)?;
        if found.as_ref().map(|(n, u)| (*n, u.as_str())) != Some((size, uri)) {
            return Err(Error::bad("object_catalog_conflict"));
        }
        tx.commit().map_err(catalog_error)?;
        Ok(())
    }

    /// Query the actual catalog and verify every returned byte against both
    /// the caller's `bytes` and the catalog's `byte_size`/canonical URI.
    pub fn read(&self, reference: &Value) -> Result<Vec<u8>> {
        let (digest, size) = self.reference(reference)?;
        let (path, uri) = self.coordinates(digest, false)?;
        self.check_catalog(digest, size, &uri)?;
        let metadata = fs::symlink_metadata(&path).map_err(|_| Error::bad("archive_readback_failed"))?;
        if !metadata.is_file() || is_link_or_reparse(&metadata) { return Err(Error::bad("archive_readback_failed")); }
        let data = fs::read(path).map_err(|_| Error::bad("archive_readback_failed"))?;
        if data.len() as u64 != size || wire::sha256(&data) != digest { return Err(Error::bad("archive_readback_failed")); }
        Ok(data)
    }

    fn verify_reference(&self, reference: &Value) -> Result<()> {
        #[cfg(test)]
        self.readback_count.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        let (digest, size) = self.reference(reference)?;
        let (path, uri) = self.coordinates(digest, false)?;
        self.check_catalog(digest, size, &uri)?;
        verify_file(&path, digest, size)
    }

    fn reference<'a>(&self, value: &'a Value) -> Result<(&'a str, u64)> {
        let digest = wire::text(value, "sha256");
        if !wire::fields(value, &["sha256", "bytes"]) || !wire::digest(digest) {
            return Err(Error::bad("invalid_archive_reference"));
        }
        let size = value["bytes"].as_u64().filter(|n| *n <= i64::MAX as u64)
            .ok_or_else(|| Error::bad("invalid_archive_reference"))?;
        Ok((digest, size))
    }

    fn check_catalog(&self, digest: &str, size: u64, uri: &str) -> Result<()> {
        let mut conn = self.store.connection().map_err(|_| Error::new("archive_catalog_connection_unavailable", 503))?;
        let found: Option<(u64, String)> = conn.exec_first(
            format!("SELECT byte_size,uri FROM {} WHERE sha256=?", self.store.table("object")), (digest,)).map_err(catalog_error)?;
        if found.as_ref().map(|(n, u)| (*n, u.as_str())) != Some((size, uri)) {
            return Err(Error::bad("object_catalog_conflict"));
        }
        Ok(())
    }

    fn coordinates(&self, digest: &str, create: bool) -> Result<(PathBuf, String)> {
        if !wire::digest(digest) { return Err(Error::bad("invalid_archive_reference")); }
        let mut path = self.root.clone();
        for part in ["quant_research", "objects", "sha256", &digest[..2], &digest[2..4]] {
            path.push(part);
            if create {
                match fs::create_dir(&path) {
                    Ok(()) => (),
                    Err(e) if e.kind() == io::ErrorKind::AlreadyExists => (),
                    Err(_) => return Err(Error::bad("archive_write_unavailable")),
                }
            }
            if !fs::symlink_metadata(&path).is_ok_and(|m| m.is_dir() && !is_link_or_reparse(&m))
                || path.canonicalize().ok().as_deref() != Some(path.as_path()) {
                return Err(Error::bad("unsafe_archive_path"));
            }
        }
        path.push(digest);
        let uri = format!("bt-archive://quant_research/sha256/{}/{}/{}", &digest[..2], &digest[2..4], digest);
        Ok((path, uri))
    }
}

// Match the existing archive client's four-worker I/O ceiling. Each operation
// still performs all source, catalog, digest and byte-count checks. Completion
// is returned only after every worker has joined successfully.
fn for_each_bounded<T: Sync>(items: &[T], operation: impl Fn(&T) -> Result<()> + Sync) -> Result<()> {
    if items.is_empty() { return Ok(()); }
    let chunk = items.len().div_ceil(4);
    std::thread::scope(|scope| {
        let threads = items.chunks(chunk).map(|part| {
            let operation=&operation;
            scope.spawn(move || {
                for item in part { operation(item)?; }
                Ok(())
            })
        }).collect::<Vec<_>>();
        let mut failure = None;
        for thread in threads {
            let result = thread.join().unwrap_or_else(|_| Err(Error::bad("archive_parallel_worker_failed")));
            if failure.is_none() { failure = result.err(); }
        }
        failure.map_or(Ok(()), Err)
    })
}

fn catalog_error(error: mysql::Error) -> Error {
    let code = match error { mysql::Error::MySqlError(error) => Some(error.code), _ => None };
    catalog_error_code(code)
}

fn catalog_error_code(code: Option<u16>) -> Error {
    match code {
        Some(1213) => Error::new("archive_catalog_deadlock", 503),
        Some(1205) => Error::new("archive_catalog_lock_timeout", 503),
        Some(_) => Error::new("archive_catalog_database_error", 503),
        None => Error::new("archive_catalog_unavailable", 503),
    }
}

fn file_identity(path: &Path) -> Result<(String, u64)> {
    let mut file = File::open(path).map_err(|_| Error::bad("archive_readback_failed"))?;
    let mut digest = Sha256::new();
    let mut length = 0_u64;
    let mut buffer = [0; 65536];
    loop {
        let count = file.read(&mut buffer).map_err(|_| Error::bad("archive_readback_failed"))?;
        if count == 0 { break; }
        digest.update(&buffer[..count]);
        length = length.checked_add(count as u64).ok_or_else(|| Error::bad("invalid_archive_size"))?;
    }
    Ok((hex::encode(digest.finalize()), length))
}

fn verify_file(path: &Path, digest: &str, size: u64) -> Result<()> {
    let metadata = fs::symlink_metadata(path).map_err(|_| Error::bad("archive_readback_failed"))?;
    if !metadata.is_file() || is_link_or_reparse(&metadata) || file_identity(path)? != (digest.to_owned(), size) {
        return Err(Error::bad("archive_readback_failed"));
    }
    Ok(())
}

fn verify_source(path: &Path, digest: &str, size: u64) -> Result<()> {
    let metadata = fs::symlink_metadata(path).map_err(|_| Error::bad("verified_evidence_changed"))?;
    if !metadata.is_file() || is_link_or_reparse(&metadata)
        || file_identity(path).map_err(|_| Error::bad("verified_evidence_changed"))? != (digest.to_owned(), size) {
        return Err(Error::bad("verified_evidence_changed"));
    }
    Ok(())
}

fn tree_paths(root: &Path) -> Result<BTreeMap<String, PathBuf>> {
    if !root.is_absolute() || !fs::symlink_metadata(root).is_ok_and(|m| m.is_dir() && !is_link_or_reparse(&m)) {
        return Err(Error::bad("unsafe_artifact_path"));
    }
    let root = root.canonicalize().map_err(|_| Error::bad("unsafe_artifact_path"))?;
    let mut files = BTreeMap::new();
    let mut pending = vec![(root, String::new(), false)];
    while let Some((directory, prefix, excluded)) = pending.pop() {
        for entry in fs::read_dir(directory).map_err(|_| Error::bad("unsafe_artifact_path"))? {
            let entry = entry.map_err(|_| Error::bad("unsafe_artifact_path"))?;
            let path = entry.path();
            let metadata = fs::symlink_metadata(&path).map_err(|_| Error::bad("unsafe_artifact_path"))?;
            if is_link_or_reparse(&metadata) { return Err(Error::bad("unsafe_artifact_path")); }
            let name = entry.file_name().into_string().map_err(|_| Error::bad("unsafe_artifact_path"))?;
            let relative = if prefix.is_empty() { name.clone() } else { format!("{prefix}/{name}") };
            if !wire::member_name(&relative) { return Err(Error::bad("unsafe_artifact_path")); }
            if metadata.is_dir() {
                pending.push((path, relative, excluded || name == "__pycache__"));
            } else if metadata.is_file() {
                if !excluded && name != "artifact_bundle.json" { files.insert(relative, path); }
            } else {
                return Err(Error::bad("unsafe_artifact_path"));
            }
        }
    }
    Ok(files)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{env, sync::{Barrier, atomic::{AtomicUsize, Ordering}}};

    #[test]
    fn bounded_archive_checks_complete_and_propagate_failures() {
        let counts = (0..180).map(|_| AtomicUsize::new(0)).collect::<Vec<_>>();
        let indices = (0..counts.len()).collect::<Vec<_>>();
        for_each_bounded(&indices, |index| {
            counts[*index].fetch_add(1, Ordering::Relaxed);
            Ok(())
        }).unwrap();
        assert!(counts.iter().all(|count| count.load(Ordering::Relaxed)==1));
        assert_eq!(for_each_bounded(&indices, |index| {
            if *index==42 { Err(Error::bad("fixture_archive_failure")) } else { Ok(()) }
        }).unwrap_err().code, "fixture_archive_failure");
    }

    #[test]
    fn archive_catalog_errors_are_classified() {
        assert_eq!(catalog_error_code(Some(1213)).code, "archive_catalog_deadlock");
        assert_eq!(catalog_error_code(Some(1205)).code, "archive_catalog_lock_timeout");
        assert_eq!(catalog_error_code(None).code, "archive_catalog_unavailable");
    }

    #[test]
    #[ignore = "requires an operator-seeded Python object in an isolated MySQL/NAS fixture"]
    fn reads_python_seeded_archive_fixture() {
        assert_eq!(env::var("QR_RUST_TEST_MYSQL").as_deref(), Ok("1"));
        let root = PathBuf::from(env::var("QR_RUST_TEST_ARCHIVE_ROOT").expect("independent root required"));
        let prefix = env::var("QR_RUST_TEST_ARCHIVE_PREFIX").expect("isolated fixture prefix required");
        assert!(prefix.starts_with("qr_bt_eng_rust_a_"));
        let store = Arc::new(Store::new(&prefix, "engineering").unwrap());
        let archive = Archive::checked(&root, store).unwrap();
        let expected = b"python-created-archive-fixture-v1";
        let reference = json!({"sha256":wire::sha256(expected),"bytes":expected.len()});
        assert_eq!(archive.read(&reference).unwrap(), expected);
        println!("python_fixture_reference={}", wire::canonical(&reference).unwrap());
    }

    #[test]
    #[ignore = "requires an isolated MySQL/NAS archive fixture"]
    fn archives_complete_verified_tree_and_bundle() {
        assert_eq!(env::var("QR_RUST_TEST_MYSQL").as_deref(), Ok("1"));
        let root = PathBuf::from(env::var("QR_RUST_TEST_ARCHIVE_ROOT").expect("independent root required"));
        let prefix = env::var("QR_RUST_TEST_ARCHIVE_PREFIX").expect("isolated fixture prefix required");
        assert!(prefix.starts_with("qr_bt_eng_rust_a_"));
        let store = Arc::new(Store::new(&prefix, "engineering").unwrap());
        store.initialize().unwrap();
        let archive = Archive::checked(&root, store).unwrap();
        let source = crate::worker_fixture::create("qr-archive-tree");
        fs::create_dir(source.join("account")).unwrap();
        let unique = uuid::Uuid::new_v4().simple().to_string();
        let nav = format!("fixture nav {unique}");
        let audit = format!("fixture independent audit {unique}");
        fs::write(source.join("account").join("nav"), nav.as_bytes()).unwrap();
        fs::write(source.join("audit"), audit.as_bytes()).unwrap();
        let alias = source.join("duplicate-nav");
        fs::write(&alias, nav.as_bytes()).unwrap();
        let nav_ref = json!({"sha256":wire::sha256(nav.as_bytes()),"bytes":nav.len()});
        let files = json!({"account/nav":nav_ref,"duplicate-nav":nav_ref,
            "audit":{"sha256":wire::sha256(audit.as_bytes()),"bytes":audit.len()}});
        let (reference, verified_bytes) = archive.put_verified_tree(&source, &files).unwrap();
        assert_eq!(verified_bytes, crate::native_sealing::bundle(&files).unwrap());
        assert_eq!(archive.read(&reference).unwrap(), verified_bytes);
        // Two distinct members and the bundle, independent of the duplicate logical alias.
        assert_eq!(archive.readback_count.load(std::sync::atomic::Ordering::Relaxed), 3);
        assert_eq!(archive.read_verified_bundle(&files, &reference).unwrap(), verified_bytes);
        assert_eq!(archive.readback_count.load(std::sync::atomic::Ordering::Relaxed), 5);
        let mut mismatched = files.clone();
        mismatched["duplicate-nav"]["bytes"] = json!(nav.len() + 1);
        assert_eq!(archive.put_verified_tree(&source, &mismatched).unwrap_err().code,
                   "inconsistent_artifact_size");
        fs::write(&alias, vec![b'x'; nav.len()]).unwrap();
        assert_eq!(archive.put_verified_tree(&source, &files).unwrap_err().code,
                   "verified_evidence_changed");
        println!("verified_tree_bundle_reference={}", wire::canonical(&reference).unwrap());
        crate::worker_fixture::cleanup(&source, "qr-archive-tree");
    }

    #[test]
    #[ignore = "archives an existing audited tree in a new isolated engineering fixture; no account execution"]
    fn benchmark_existing_audited_tree() {
        assert_eq!(env::var("QR_RUST_ARCHIVE_BENCH").as_deref(), Ok("1"));
        let root=PathBuf::from(env::var("QR_RUST_ARCHIVE_BENCH_ROOT").unwrap());
        let source=PathBuf::from(env::var("QR_RUST_ARCHIVE_BENCH_SOURCE").unwrap());
        let inventory=fs::read(env::var("QR_RUST_ARCHIVE_BENCH_INVENTORY").unwrap()).unwrap();
        assert_eq!(wire::sha256(&inventory),env::var("QR_RUST_ARCHIVE_BENCH_INVENTORY_SHA").unwrap());
        let files=wire::parse(&inventory).unwrap();
        let prefix=env::var("QR_RUST_ARCHIVE_BENCH_PREFIX").unwrap();
        assert!(prefix.starts_with("qr_bt_eng_rust_bench_") && root.is_absolute() && source.is_absolute());
        assert!(root.components().any(|component| component.as_os_str().to_string_lossy().eq_ignore_ascii_case("tests")));
        let store=Arc::new(Store::new(&prefix,"engineering").unwrap());
        store.initialize().unwrap();
        let archive=Archive::checked(&root,store).unwrap();
        let started=std::time::Instant::now();
        let (bundle, archived_bytes)=archive.put_verified_tree(&source,&files).unwrap();
        let archived=started.elapsed().as_secs_f64();
        let final_bytes=archive.read_verified_bundle(&files,&bundle).unwrap();
        let total=started.elapsed().as_secs_f64();
        assert_eq!(archived_bytes,final_bytes);
        let members=files.as_object().unwrap();
        let distinct=members.values().chain(std::iter::once(&bundle))
            .map(|item| archive.reference(item).unwrap()).collect::<BTreeMap<_,_>>();
        println!("archive_benchmark={}",wire::canonical(&json!({
            "members":members.len(),"archive_seconds":archived,"total_seconds":total,"bundle":bundle,
            "whole_passes":1,"whole_pass_read_objects":distinct.len(),
            "whole_pass_read_bytes":distinct.values().sum::<u64>()
        })).unwrap());
    }

    #[test]
    #[ignore = "requires explicit MySQL opt-in and independently selected NAS fixture root"]
    fn isolated_mysql_nas_archive_readback_and_conflicts() {
        assert_eq!(env::var("QR_RUST_TEST_MYSQL").as_deref(), Ok("1"));
        let root = PathBuf::from(env::var("QR_RUST_TEST_ARCHIVE_ROOT").expect("explicit independent archive root required"));
        assert!(root.is_absolute() && root.components().any(|c| c.as_os_str().to_string_lossy().eq_ignore_ascii_case("tests")));
        assert!(fs::symlink_metadata(&root).is_ok_and(|m| m.is_dir() && !is_link_or_reparse(&m)));
        let id = uuid::Uuid::new_v4().simple().to_string();
        let prefix = format!("qr_bt_eng_rust_a_{}_", &id[..12]);
        println!("isolated_archive_fixture_prefix={prefix}");
        println!("isolated_archive_fixture_root={}", root.display());
        let store = Arc::new(Store::new(&prefix, "engineering").unwrap());
        store.initialize().unwrap();
        // This bypass is confined to the test build. The operator has already
        // selected and inspected a separate empty engineering NAS directory.
        let archive = Archive::checked(&root, store.clone()).unwrap();
        let barrier = Arc::new(Barrier::new(4));
        let data = b"independent-archive-fixture-v1";
        let threads: Vec<_> = (0..4).map(|_| {
            let (archive, barrier) = (archive.clone(), barrier.clone());
            std::thread::spawn(move || { barrier.wait(); archive.put_bytes(data) })
        }).collect();
        let references: Vec<_> = threads.into_iter().map(|thread| thread.join().unwrap().unwrap()).collect();
        assert!(references.iter().all(|r| r == &references[0]));
        let reference = &references[0];
        assert_eq!(archive.read(reference).unwrap(), data);
        let source_dir = crate::worker_fixture::create("qr-archive-source");
        let source = source_dir.join("input.bin");
        let mut source_file = OpenOptions::new().write(true).create_new(true).open(&source).unwrap();
        source_file.write_all(b"fixture-file-input").unwrap();
        drop(source_file);
        let file_ref = archive.put_file(&source).unwrap();
        assert_eq!(archive.read(&file_ref).unwrap(), b"fixture-file-input");
        assert_eq!(archive.put_verified_file(&source, &file_ref).unwrap(), file_ref);
        fs::write(&source, b"fixture-file-changed").unwrap();
        assert_eq!(archive.put_verified_file(&source, &file_ref).unwrap_err().code, "verified_evidence_changed");
        fs::remove_file(source).unwrap();
        crate::worker_fixture::cleanup(&source_dir, "qr-archive-source");
        let mut wrong_size = reference.clone();
        wrong_size["bytes"] = json!(data.len()+1);
        assert_eq!(archive.read(&wrong_size).unwrap_err().code, "object_catalog_conflict");
        let digest = wire::text(reference, "sha256");
        let mut conn = store.connection().unwrap();
        let mut tx = conn.start_transaction(mysql::TxOpts::default()).unwrap();
        tx.exec_drop(format!("UPDATE {} SET uri=? WHERE sha256=?", store.table("object")), ("fixture-conflict", digest)).unwrap();
        tx.commit().unwrap();
        assert_eq!(archive.read(reference).unwrap_err().code, "object_catalog_conflict");
        assert_eq!(archive.put_bytes(data).unwrap_err().code, "object_catalog_conflict");
        let (_, uri) = archive.coordinates(digest, false).unwrap();
        let mut tx = conn.start_transaction(mysql::TxOpts::default()).unwrap();
        tx.exec_drop(format!("UPDATE {} SET uri=? WHERE sha256=?", store.table("object")), (&uri, digest)).unwrap();
        tx.commit().unwrap();
        let (path, _) = archive.coordinates(digest, false).unwrap();
        fs::write(&path, b"fixture corruption").unwrap();
        assert_eq!(archive.read(reference).unwrap_err().code, "archive_readback_failed");
        assert_eq!(archive.put_bytes(data).unwrap_err().code, "archive_readback_failed");
        fs::write(&path, data).unwrap();
        assert_eq!(archive.read(reference).unwrap(), data);
        println!("isolated_archive_reference={}", wire::canonical(reference).unwrap());
    }
}
