//! Content-addressed objects and catalog readback for registered engineering
//! instances. Production deployment still requires protected permissions.
use crate::{error::{Error, Result}, queue::Store, wire, worker_isolation::is_link_or_reparse};
use mysql::prelude::Queryable;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use chrono::{SecondsFormat, Utc};
use std::time::Instant;
use std::{collections::BTreeMap, fs::{self, File, OpenOptions}, io::{self, Read, Write}, path::{Path, PathBuf}, sync::Arc};

#[derive(Clone)]
pub struct Archive {
    root: PathBuf,
    store: Arc<Store>,
    #[cfg(test)]
    readback_count: Arc<std::sync::atomic::AtomicUsize>,
}

pub(crate) fn timed<T>(spans: &mut Vec<Value>, phase: &str, op: impl FnOnce() -> Result<T>) -> Result<T> {
    let utc = Utc::now();
    let start = Instant::now();
    let result = op();
    spans.push(json!({"phase":phase,"started_at":utc.to_rfc3339_opts(SecondsFormat::Micros,false),
        "finished_at":Utc::now().to_rfc3339_opts(SecondsFormat::Micros,false),"wall_seconds":start.elapsed().as_secs_f64()}));
    result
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
        let mut objects = root.canonicalize().map_err(|_| Error::bad("invalid_worker_archive_root"))?;
        for part in ["quant_research", "objects", "sha256"] {
            objects.push(part);
            checked_directory(&objects, true)?;
        }
        Ok(Self { root: objects, store,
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

    pub fn put_verified_file(&self, path: &Path, expected: &Value) -> Result<Value> {
        let (digest, size) = self.reference(expected)?;
        let mut source = File::open(path).map_err(|_| Error::bad("verified_evidence_changed"))?;
        self.store_object(digest, size, &mut source)
    }

    #[cfg(test)]
    pub fn put_verified_tree(&self, root: &Path, expected: &Value) -> Result<(Value, Vec<u8>)> {
        self.put_audited_tree(root, expected, |_| false, &mut Vec::new())
    }

    pub fn put_audited_tree(&self, root: &Path, expected: &Value,
        in_archive: impl Fn(&str) -> bool, spans: &mut Vec<Value>) -> Result<(Value, Vec<u8>)> {
        let bundle = crate::native_sealing::bundle(expected)?;
        let wanted = expected.as_object().ok_or_else(|| Error::bad("invalid_verified_inventory"))?;
        let sources = tree_paths(root)?;
        if wanted.keys().any(|name| !sources.contains_key(name) && !in_archive(name))
            || sources.keys().any(|name| !wanted.contains_key(name)) {
            return Err(Error::bad("verified_evidence_changed"));
        }
        // Stage each digest once and validate any remaining physical aliases once.
        let mut staged = std::collections::BTreeSet::new();
        let jobs = sources.iter().map(|(name,path)| {
            let (digest, size) = self.reference(&wanted[name])?;
            Ok((path, digest, size, staged.insert(digest)))
        }).collect::<Result<Vec<_>>>()?;
        timed(spans, "order_archive_files", || for_each_bounded(&jobs, |(path,digest,size,first)| {
            if !first { return verify_source(path, digest, *size); }
            let mut file = File::open(path).map_err(|_| Error::bad("verified_evidence_changed"))?;
            self.stage(digest, *size, &mut file)
        }))?;
        // References reused from CAS already have a catalog entry. Only publish entries
        // for physical sources staged by this operation.
        let written: BTreeMap<_,_> = sources.keys().map(|name| self.reference(&wanted[name])).collect::<Result<_>>()?;
        timed(spans, "order_archive_catalog", || self.catalog(&written, true))?;
        let reference = timed(spans, "order_archive_bundle", || self.put_bytes(&bundle))?;
        Ok((reference, bundle))
    }

    pub fn read_verified_bundle(&self, expected: &Value, bundle_ref: &Value) -> Result<Vec<u8>> {
        let bundle = self.read(bundle_ref)?;
        if bundle != crate::native_sealing::bundle(expected)? { return Err(Error::bad("verified_evidence_changed")); }
        let wanted = expected.as_object().ok_or_else(|| Error::bad("invalid_verified_inventory"))?;
        let objects: BTreeMap<_,_> = wanted.values().map(|item| self.reference(item)).collect::<Result<_>>()?;
        self.catalog(&objects, false)?;
        let items: Vec<_> = objects.into_iter().collect();
        for_each_bounded(&items, |(digest,size)| {
            #[cfg(test)]
            self.readback_count.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            verify_file(&self.coordinates(digest, false)?.0, digest, *size)
        })?;
        Ok(bundle)
    }

    fn stage(&self, digest: &str, size: u64, source: &mut impl Read) -> Result<()> {
        let (target, _) = self.coordinates(digest, true)?;
        match fs::symlink_metadata(&target) {
            Ok(m) if m.is_file() && !is_link_or_reparse(&m) => copy_checked(source, &mut io::sink(), digest, size),
            Err(e) if e.kind() == io::ErrorKind::NotFound => {
                let partial = target.with_file_name(format!("{digest}.{}.partial", uuid::Uuid::new_v4().simple()));
                let mut staged = OpenOptions::new().write(true).create_new(true).open(&partial)
                    .map_err(|_| Error::bad("archive_write_unavailable"))?;
                let result = (|| {
                    copy_checked(source, &mut staged, digest, size)?;
                    staged.sync_all().map_err(|_| Error::bad("archive_write_unavailable"))?;
                    drop(staged);
                    match fs::hard_link(&partial, &target) {
                        Ok(()) => Ok(()),
                        Err(e) if e.kind() == io::ErrorKind::AlreadyExists => Ok(()),
                        Err(_) => Err(Error::bad("archive_publish_unavailable")),
                    }
                })();
                let removed = fs::remove_file(&partial);
                result?;
                removed.map_err(|_| Error::bad("archive_write_unavailable"))
            }
            _ => Err(Error::bad("archive_write_unavailable")),
        }
    }

    fn store_object(&self, digest: &str, size: u64, source: &mut impl Read) -> Result<Value> {
        self.stage(digest, size, source)?;
        verify_file(&self.coordinates(digest, false)?.0, digest, size)?;
        self.catalog(&BTreeMap::from([(digest, size)]), true)?;
        Ok(json!({"sha256":digest,"bytes":size}))
    }

    fn catalog(&self, objects: &BTreeMap<&str,u64>, register: bool) -> Result<()> {
        let mut conn = self.store.connection().map_err(|_| Error::new("archive_catalog_connection_unavailable", 503))?;
        let table = self.store.table("object");
        let rows = objects.iter().map(|(&digest,&size)| (digest,size,object_uri(digest))).collect::<Vec<_>>();
        for part in rows.chunks(200) {
            let mut tx = conn.start_transaction(mysql::TxOpts::default()).map_err(catalog_error)?;
            if register {
                let values = part.iter().flat_map(|(d,n,u)| [(*d).into(), (*n).into(), u.as_str().into()]).collect();
                let groups = vec!["(?,?,?)"; part.len()].join(",");
                tx.exec_drop(format!("INSERT IGNORE INTO {table} (sha256,byte_size,uri) VALUES {groups}"),
                    mysql::Params::Positional(values)).map_err(catalog_error)?;
            }
            let marks = vec!["?"; part.len()].join(",");
            let keys = part.iter().map(|(d,_,_)| (*d).into()).collect();
            let found: Vec<(String,u64,String)> = tx.exec(format!(
                "SELECT sha256,byte_size,uri FROM {table} WHERE sha256 IN ({marks}) ORDER BY sha256"),
                mysql::Params::Positional(keys)).map_err(catalog_error)?;
            if found.len() != part.len() || found.iter().zip(part).any(|((d,n,u),(ed,en,eu))| d != ed || n != en || u != eu) {
                return Err(Error::bad("object_catalog_conflict"));
            }
            tx.commit().map_err(catalog_error)?;
        }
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
        for part in [&digest[..2], &digest[2..4]] {
            path.push(part);
            checked_directory(&path, create)?;
        }
        path.push(digest);
        let uri = object_uri(digest);
        Ok((path, uri))
    }
}

// Match the existing archive client's four-worker I/O ceiling. Each operation
// still performs all source, catalog, digest and byte-count checks. Completion
// is returned only after every worker has joined successfully.
fn for_each_bounded<T: Sync>(items: &[T], operation: impl Fn(&T) -> Result<()> + Sync) -> Result<()> {
    if items.is_empty() { return Ok(()); }
    let workers = crate::resource_governor::archive_io_workers(items.len());
    if workers == 1 { return items.iter().try_for_each(operation); }
    let chunk = items.len().div_ceil(workers);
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

fn object_uri(digest: &str) -> String {
    format!("bt-archive://quant_research/sha256/{}/{}/{}", &digest[..2], &digest[2..4], digest)
}

fn checked_directory(path: &Path, create: bool) -> Result<()> {
    if create {
        match fs::create_dir(path) {
            Ok(()) => return Ok(()),
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists => (),
            Err(_) => return Err(Error::bad("archive_write_unavailable")),
        }
    }
    if fs::symlink_metadata(path).is_ok_and(|m| m.is_dir() && !is_link_or_reparse(&m)) { Ok(()) }
    else { Err(Error::bad("unsafe_archive_path")) }
}

fn copy_checked(source: &mut impl Read, target: &mut impl Write, digest: &str, size: u64) -> Result<()> {
    let mut hash = Sha256::new();
    let mut bytes = 0u64;
    let mut block = [0; 65536];
    loop {
        let n = source.read(&mut block).map_err(|_| Error::bad("verified_evidence_changed"))?;
        if n == 0 { break; }
        target.write_all(&block[..n]).map_err(|_| Error::bad("archive_write_unavailable"))?;
        hash.update(&block[..n]);
        bytes += n as u64;
    }
    if bytes != size || hex::encode(hash.finalize()) != digest { return Err(Error::bad("verified_evidence_changed")); }
    Ok(())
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
        assert_eq!(archive.readback_count.load(std::sync::atomic::Ordering::Relaxed), 0);
        assert_eq!(archive.read_verified_bundle(&files, &reference).unwrap(), verified_bytes);
        assert_eq!(archive.readback_count.load(std::sync::atomic::Ordering::Relaxed), 2);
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
