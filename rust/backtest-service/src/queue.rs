//! MySQL remains the authority for job state and result disclosure.
use crate::{
    error::{Error, Result},
    wire, worker_isolation::EngineeringRoot,
};
use chrono::{SecondsFormat, Utc};
use mysql::{prelude::Queryable, OptsBuilder, Params, Pool, PooledConn, TxOpts};
use serde_json::{json, Value};
use std::{env, time::{Duration, Instant}};
use std::path::Path;

const FAILED: &[&str] = &["replay_failed", "verification_failed", "seal_failed"];
const ACTIVE: &[&str] = &["queued", "replaying", "verifying", "sealing"];
type Row = (String, String, String, u64, String, String);

pub struct Store {
    pub pool: Pool,
    prefix: String,
    environment: String,
    engineering_root: Option<EngineeringRoot>,
}

impl Store {
    pub fn new(prefix: &str, environment: &str) -> Result<Self> {
        if !prefix.starts_with("qr_")
            || prefix.len() > 44
            || !prefix
                .bytes()
                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_')
            || !wire::token(environment)
        {
            return Err(Error::bad("invalid_service_namespace"));
        }
        fn required(name: &str) -> Result<String> {
            env::var(name)
                .ok()
                .filter(|s| !s.is_empty())
                .ok_or_else(|| Error::new("missing_mysql_settings", 503))
        }
        let port = env::var("MYSQL_PORT")
            .unwrap_or_else(|_| "3306".to_owned())
            .parse::<u16>()
            .map_err(|_| Error::bad("invalid_mysql_port"))?;
        let opts = OptsBuilder::default()
            .ip_or_hostname(Some(required("MYSQL_HOST")?))
            .tcp_port(port)
            .user(Some(required("MYSQL_USER")?))
            .pass(Some(required("MYSQL_PASSWORD")?))
            .db_name(Some(required("MYSQL_DATABASE")?))
            .prefer_socket(false)
            .tcp_connect_timeout(Some(Duration::from_secs(10)))
            .read_timeout(Some(Duration::from_secs(90)))
            .write_timeout(Some(Duration::from_secs(90)))
            .init(vec!["SET NAMES utf8mb4"]);
        Ok(Self {
            pool: Pool::new(opts)?,
            prefix: prefix.into(),
            environment: environment.into(),
            engineering_root: None,
        })
    }

    pub fn table(&self, suffix: &str) -> String {
        format!("{}{}", self.prefix, suffix)
    }

    pub fn connection(&self) -> Result<PooledConn> {
        Ok(self.pool.get_conn()?)
    }

    pub(crate) fn namespace(&self) -> (&str, &str) {
        (&self.prefix, &self.environment)
    }

    pub(crate) fn bind_engineering_root(mut self, root: EngineeringRoot, path: &Path) -> Result<Self> {
        if self.environment != "engineering" { return Err(Error::bad("invalid_engineering_configuration")); }
        root.matches(&self.prefix, path)?;
        self.engineering_root = Some(root);
        Ok(self)
    }

    pub(crate) fn check_engineering_root(&self, path: &Path) -> Result<()> {
        self.engineering_root.as_ref().ok_or_else(|| Error::new("engineering_isolation_not_verified", 503))?
            .matches(&self.prefix, path)
    }

    pub fn initialize(&self) -> Result<()> {
        let mut conn = self.connection()?;
        conn.query_drop(format!(
            "CREATE TABLE IF NOT EXISTS {} (
            environment VARCHAR(128) NOT NULL, run_id CHAR(32) NOT NULL,
            principal VARCHAR(128) NOT NULL, idempotency_key VARCHAR(128) NOT NULL,
            state VARCHAR(24) NOT NULL, event_no INT UNSIGNED NOT NULL,
            created_at VARCHAR(35) NOT NULL, sha256 CHAR(64) NOT NULL, body LONGTEXT NOT NULL,
            PRIMARY KEY (environment,run_id), UNIQUE KEY (environment,principal,idempotency_key),
            KEY (environment,state,created_at,run_id)) ENGINE=InnoDB
            DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin",
            self.table("backtest_job")
        ))?;
        conn.query_drop(format!(
            "CREATE TABLE IF NOT EXISTS {} (
            environment VARCHAR(128) NOT NULL, run_id CHAR(32) NOT NULL, event_no INT UNSIGNED NOT NULL,
            sha256 CHAR(64) NOT NULL, body LONGTEXT NOT NULL,
            PRIMARY KEY (environment,run_id,event_no)) ENGINE=InnoDB
            DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin",self.table("backtest_job_event")))?;
        conn.query_drop(format!(
            "CREATE TABLE IF NOT EXISTS {} (
            sha256 CHAR(64) PRIMARY KEY, byte_size BIGINT NOT NULL, uri VARCHAR(255) NOT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin", self.table("object")))?;
        Ok(())
    }

    fn read(
        &self,
        conn: &mut impl Queryable,
        predicate: &str,
        args: Params,
    ) -> Result<Option<Value>> {
        let Params::Positional(mut args) = args else {
            return Err(Error::unavailable());
        };
        args.insert(0, self.environment.as_str().into());
        let row: Option<Row> = conn.exec_first(format!(
            "SELECT run_id,principal,state,event_no,sha256,body FROM {} WHERE environment=? AND {predicate}",
            self.table("backtest_job")), Params::Positional(args))?;
        row.map(decode_row).transpose()
    }

    pub fn find(&self, principal: &str, key: &str) -> Result<Option<Value>> {
        self.read(
            &mut self.connection()?,
            "principal=? AND idempotency_key=?",
            (principal, key).into(),
        )
    }

    pub fn get(&self, run_id: &str) -> Result<Option<Value>> {
        self.read(&mut self.connection()?, "run_id=?", (run_id,).into())
    }

    pub fn submit(&self, principal: &str, request: &Value, plan: &Value, formation: Option<bool>) -> Result<(Value, bool)> {
        let run_id = uuid::Uuid::new_v4().simple().to_string();
        let timestamp = now();
        let key = wire::text(request, "idempotency_key");
        let sha = wire::hash(request)?;
        let mut job = json!({
            "run_id":run_id,"principal":principal,"trial_id":request["trial_id"],
            "definition_sha256":request["definition_sha256"],"request_sha256":sha,"plan_sha256":wire::hash(plan)?,
            "disclosure":plan["disclosure"],"state":"queued","sequence":0,"created_at":timestamp,
            "updated_at":timestamp,"failure":null,"stage_seconds":null,"attestation":null,"exposed_at":null
        });
        if let Some(authenticated) = formation {
            job["formation_authenticated"] = json!(authenticated);
        }
        let mut conn = self.connection()?;
        let mut tx = conn.start_transaction(TxOpts::default())?;
        tx.exec_drop(
            format!(
                "INSERT INTO {} VALUES (?,?,?,?,?,?,?,?,?) ON DUPLICATE KEY UPDATE run_id=run_id",
                self.table("backtest_job")
            ),
            (
                &self.environment,
                &run_id,
                principal,
                key,
                "queued",
                0,
                &timestamp,
                wire::hash(&job)?,
                wire::canonical(&job)?,
            ),
        )?;
        let persisted = self
            .read(
                &mut tx,
                "principal=? AND idempotency_key=? FOR UPDATE",
                (principal, key).into(),
            )?
            .ok_or_else(|| Error::new("job_identity_collision", 503))?;
        check_idempotency(&persisted, &sha)?;
        let created = persisted["run_id"] == run_id;
        if created {
            self.event(&mut tx, &persisted)?;
        }
        tx.commit()?;
        Ok((persisted, created))
    }

    fn event(&self, conn: &mut impl Queryable, job: &Value) -> Result<()> {
        let mut event = json!({"sequence":job["sequence"], "state":job["state"],"updated_at":job["updated_at"],
                           "failure":job["failure"],"stage_seconds":job["stage_seconds"]});
        if let Some(spans) = job.get("archive_spans") {
            event["archive_spans"] = spans.clone();
        }
        conn.exec_drop(
            format!(
                "INSERT INTO {} VALUES (?,?,?,?,?)",
                self.table("backtest_job_event")
            ),
            (
                &self.environment,
                wire::text(job, "run_id"),
                sequence(job)?,
                wire::hash(&event)?,
                wire::canonical(&event)?,
            ),
        )?;
        Ok(())
    }

    fn update(&self, tx: &mut impl Queryable, job: &mut Value) -> Result<()> {
        let old = sequence(job)?;
        let new = old
            .checked_add(1)
            .ok_or_else(|| Error::new("job_record_integrity_error", 503))?;
        job["sequence"] = json!(new);
        job["updated_at"] = json!(now());
        let sql = format!(
            "UPDATE {} SET state=?,event_no=?,sha256=?,body=? \
            WHERE environment=? AND run_id=? AND event_no=?",
            self.table("backtest_job")
        );
        let result = tx.exec_iter(
            sql,
            (
                wire::text(job, "state"),
                new,
                wire::hash(job)?,
                wire::canonical(job)?,
                &self.environment,
                wire::text(job, "run_id"),
                old,
            ),
        )?;
        if result.affected_rows() != 1 {
            return Err(Error::new("job_state_changed", 409));
        }
        drop(result);
        self.event(tx, job)
    }

    pub fn result(&self, run_id: &str, principal: &str) -> Result<Value> {
        let mut conn = self.connection()?;
        let mut tx = conn.start_transaction(TxOpts::default())?;
        let job = self.read(&mut tx, "run_id=? FOR UPDATE", (run_id,).into())?;
        let mut job = owned(job, principal)?;
        if job["disclosure"] != "owner" {
            return Err(Error::new("result_restricted", 403));
        }
        if job["state"] != "succeeded" || job["attestation"].is_null() {
            return Err(Error::new("result_not_ready", 409));
        }
        if job["exposed_at"].is_null() {
            job["exposed_at"] = json!(now());
            job["stage_seconds"] = Value::Null;
            self.update(&mut tx, &mut job)?;
        }
        tx.commit()?;
        Ok(job["attestation"].clone())
    }

    /// Acquire exactly the lock used by the Python worker. The returned guard
    /// retains the same MySQL connection for every state transition.
    pub fn worker(&self) -> Result<Option<WorkerConnection<'_>>> {
        let lock = worker_lock(&self.prefix, &self.environment)?;
        let mut conn = self.connection()?;
        let acquired: Option<Option<u8>> = conn.exec_first("SELECT GET_LOCK(?, 0)", (&lock,))?;
        match acquired.flatten() {
            Some(1) => Ok(Some(WorkerConnection { store: self, conn, lock, owner: None, fresh_run: None })),
            Some(0) => Ok(None),
            _ => Err(Error::new("worker_lock_unavailable", 503)),
        }
    }
}

fn worker_lock(prefix: &str, environment: &str) -> Result<String> {
    let digest = wire::hash(&json!([prefix, environment]))?;
    Ok(format!("qr:backtest:{}", &digest[..48]))
}

/// The connection holding the named lock is also the transaction connection.
/// Never obtain another pooled connection when writing worker state.
pub struct WorkerConnection<'a> {
    store: &'a Store,
    conn: PooledConn,
    lock: String,
    owner: Option<Value>,
    // Set only when this connection claims a newly submitted sequence-zero
    // job; the current migration does not sign prior or interrupted work.
    fresh_run: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Owner {
    pub epoch: u64,
    pub token: String,
}

impl WorkerConnection<'_> {
    fn check_lock(conn: &mut impl Queryable, lock: &str) -> Result<()> {
        let held: Option<Option<u8>> = conn.exec_first(
            "SELECT IS_USED_LOCK(?) = CONNECTION_ID()", (lock,),
        )?;
        if held.flatten() != Some(1) {
            return Err(Error::new("worker_lock_lost", 503));
        }
        Ok(())
    }

    /// Select a newly submitted queued job after confirming the queue is idle.
    pub fn next_new(&mut self) -> Result<Option<Value>> {
        let mut tx = self.conn.start_transaction(TxOpts::default())?;
        Self::check_lock(&mut tx, &self.lock)?;
        let active = self.store.read(&mut tx,
            "state IN (?,?,?) ORDER BY created_at,run_id LIMIT 1",
            ("replaying", "verifying", "sealing").into())?;
        if active.is_some() { return Err(Error::new("prior_job_active", 409)); }
        let job = self.store.read(&mut tx, "state=? ORDER BY created_at,run_id LIMIT 1", ("queued",).into())?;
        if job.as_ref().is_some_and(|job| sequence(job).ok() != Some(0)) {
            return Err(Error::new("queued_job_not_new", 409));
        }
        tx.commit()?;
        Ok(job)
    }

    /// Claim a never-started submission on this same lock connection.
    pub(crate) fn claim_new(&mut self, build: &str, expected: &Value) -> Result<Option<Value>> {
        if !wire::digest(build) { return Err(Error::bad("invalid_worker_settings")); }
        let mut tx = self.conn.start_transaction(TxOpts::default())?;
        Self::check_lock(&mut tx, &self.lock)?;
        let active = self.store.read(&mut tx,
            "state IN (?,?,?) ORDER BY created_at,run_id LIMIT 1 FOR UPDATE",
            ("replaying", "verifying", "sealing").into())?;
        if active.is_some() { return Err(Error::new("prior_job_active", 409)); }
        let job = self.store.read(&mut tx, "state=? ORDER BY created_at,run_id LIMIT 1 FOR UPDATE", ("queued",).into())?;
        let Some(job) = job else { tx.commit()?; return Ok(None); };
        if &job != expected { return Err(Error::new("job_state_changed", 409)); }
        if sequence(&job)? != 0 || !job["failure"].is_null() || !job["attestation"].is_null()
            || !job["exposed_at"].is_null() || !job["normal_owner"].is_null() {
            return Err(Error::new("queued_job_not_new", 409));
        }
        let run = wire::text(&job, "run_id");
        let row: Option<(String, String)> = tx.exec_first(format!(
            "SELECT sha256,body FROM {} WHERE environment=? AND run_id=? AND event_no=0",
            self.store.table("backtest_job_event")), (&self.store.environment, run))?;
        let (digest, body) = row.ok_or_else(|| Error::new("job_event_integrity_error", 503))?;
        let event = wire::parse(body.as_bytes())?;
        if wire::hash(&event)? != digest || !wire::fields(&event, &["sequence", "state", "updated_at", "failure", "stage_seconds"])
            || event["sequence"] != 0 || event["state"] != "queued" || event["updated_at"] != job["updated_at"]
            || !event["failure"].is_null() || !event["stage_seconds"].is_null() {
            return Err(Error::new("job_event_integrity_error", 503));
        }
        let extra: Option<u8> = tx.exec_first(format!(
            "SELECT 1 FROM {} WHERE environment=? AND run_id=? AND event_no<>0 LIMIT 1",
            self.store.table("backtest_job_event")), (&self.store.environment, run))?;
        if extra.is_some() { return Err(Error::new("job_event_integrity_error", 503)); }
        let token = uuid::Uuid::new_v4().simple().to_string();
        let connection: u64 = tx.query_first("SELECT CONNECTION_ID()")?.ok_or_else(Error::unavailable)?;
        let owner = json!({"environment":self.store.environment,"run_id":run,"owner_epoch":1,
            "owner_token":token,"connection_id":connection,"build_sha256":build});
        // Keep the normal owner in the existing hashed job row. Claim, owner
        // and first event commit atomically on the legacy named-lock connection.
        let mut claimed = job.clone();
        claimed["normal_owner"] = owner.clone();
        claimed["state"] = json!("replaying");
        claimed["failure"] = Value::Null;
        claimed["stage_seconds"] = Value::Null;
        self.store.update(&mut tx, &mut claimed)?;
        tx.commit()?;
        self.owner = Some(owner);
        self.fresh_run = Some(run.to_owned());
        Ok(Some(claimed))
    }

    pub fn owner(&self) -> Result<Owner> {
        let value = self.owner.as_ref().ok_or_else(|| Error::new("worker_fence_not_claimed", 503))?;
        Ok(Owner { epoch: value["owner_epoch"].as_u64().ok_or_else(Error::unavailable)?,
            token: wire::text(value, "owner_token").to_owned() })
    }

    pub(crate) fn new_job_owner(&self, job: &Value) -> Result<Owner> {
        let owner = self.owner()?;
        if self.fresh_run.as_deref() != Some(wire::text(job, "run_id")) || owner.epoch != 1
            || self.owner.as_ref() != job.get("normal_owner") {
            return Err(Error::bad("normal_completion_requires_new_job"));
        }
        Ok(owner)
    }

    pub fn transition(
        &mut self,
        job: &Value,
        state: &str,
        failure: Option<&str>,
        stage_seconds: Option<f64>,
    ) -> Result<Value> {
        if !ACTIVE.contains(&wire::text(job, "state"))
            || !(ACTIVE[1..].contains(&state) || FAILED.contains(&state))
            || failure.is_some_and(|code| !wire::token(code))
            || stage_seconds.is_some_and(|n| !n.is_finite() || n < 0.0)
            || (FAILED.contains(&state) != failure.is_some())
        {
            return Err(Error::bad("invalid_worker_transition"));
        }
        let mut updated = job.clone();
        updated["state"] = json!(state);
        updated["failure"] = json!(failure);
        updated["stage_seconds"] = json!(stage_seconds);
        let mut tx = self.conn.start_transaction(TxOpts::default())?;
        Self::check_lock(&mut tx, &self.lock)?;
        let owner = self.owner.as_ref().ok_or_else(|| Error::new("worker_fence_not_claimed", 503))?;
        let run = wire::text(job, "run_id");
        let current = self.store.read(&mut tx, "run_id=? FOR UPDATE", (run,).into())?
            .ok_or_else(|| Error::new("run_not_available", 404))?;
        if &current != job { return Err(Error::new("job_state_changed", 409)); }
        if self.fresh_run.as_deref() != Some(run) || current["normal_owner"] != *owner {
            return Err(Error::new("worker_fence_lost", 503));
        }
        self.store.update(&mut tx, &mut updated)?;
        tx.commit()?;
        Ok(updated)
    }

    /// Complete one new, normally executed job. The opaque receipt binds the
    /// current job and fenced owner to the audited, read-back archive and
    /// independently audited receipt.
    pub(crate) fn complete_normal(
        &mut self,
        job: &Value,
        receipt: &crate::worker_signing::VerifiedReceipt<'_>,
        stage_started: Option<Instant>,
    ) -> Result<Value> {
        if job["state"] != "sealing" || !job["failure"].is_null()
            || !job["attestation"].is_null() || !job["exposed_at"].is_null() {
            return Err(Error::bad("invalid_normal_completion"));
        }
        let owner = self.new_job_owner(job)?;
        let mut spans = receipt.archive_spans.clone();
        let envelope = crate::worker_archive::timed(&mut spans, "order_archive_readback",
            || receipt.revalidate(self.store, job, &owner))?;
        let mut tx = self.conn.start_transaction(TxOpts::default())?;
        Self::check_lock(&mut tx, &self.lock)?;
        let run = wire::text(job, "run_id");
        let current = self.store.read(&mut tx, "run_id=? FOR UPDATE", (run,).into())?
            .ok_or_else(|| Error::new("run_not_available", 404))?;
        if &current != job { return Err(Error::new("job_state_changed", 409)); }
        let stored_owner = self.owner.as_ref().ok_or_else(|| Error::new("worker_fence_not_claimed", 503))?;
        if current["normal_owner"] != *stored_owner || stored_owner["run_id"] != job["run_id"]
            || stored_owner["build_sha256"] != envelope["manifest"]["build_sha256"] {
            return Err(Error::new("worker_fence_lost", 503));
        }
        let mut completed = current;
        completed["state"] = json!("succeeded");
        completed["attestation"] = envelope;
        completed["archive_spans"] = json!(spans);
        completed["stage_seconds"] = json!(stage_started.map(|started| started.elapsed().as_secs_f64()));
        self.store.update(&mut tx, &mut completed)?;
        tx.commit()?;
        self.fresh_run = None;
        Ok(completed)
    }
}

impl Drop for WorkerConnection<'_> {
    fn drop(&mut self) {
        // Releasing through the same connection is required because pooled
        // connections can outlive this guard. A dead connection cannot keep
        // a server-side named lock.
        let _: std::result::Result<Option<Option<u8>>, _> =
            self.conn.exec_first("SELECT RELEASE_LOCK(?)", (&self.lock,));
    }
}

fn sequence(job: &Value) -> Result<u64> {
    job["sequence"]
        .as_u64()
        .ok_or_else(|| Error::new("job_record_integrity_error", 503))
}

fn decode_row((run, owner, state, seq, sha, body): Row) -> Result<Value> {
    let parsed = wire::parse(body.as_bytes())?;
    if wire::hash(&parsed)? != sha
        || parsed["run_id"] != run
        || parsed["principal"] != owner
        || parsed["state"] != state
        || sequence(&parsed)? != seq
    {
        return Err(Error::new("job_record_integrity_error", 503));
    }
    Ok(parsed)
}

fn now() -> String {
    Utc::now().to_rfc3339_opts(SecondsFormat::Micros, false)
}

pub fn owned(job: Option<Value>, principal: &str) -> Result<Value> {
    job.filter(|job| job["principal"] == principal)
        .ok_or_else(|| Error::new("run_not_available", 404))
}

pub fn check_idempotency(job: &Value, sha: &str) -> Result<()> {
    if job["request_sha256"] == sha {
        Ok(())
    } else {
        Err(Error::new("idempotency_conflict", 409))
    }
}

pub fn status(job: &Value) -> Value {
    let failure = if job["disclosure"] == "owner" || job["failure"].is_null() {
        job["failure"].clone()
    } else {
        json!("execution_failed")
    };
    let mut receipt = json!({"run_id":job["run_id"],"trial_id":job["trial_id"],"definition_sha256":job["definition_sha256"],
           "state":job["state"],"created_at":job["created_at"],"updated_at":job["updated_at"],
           "exposed_at":job["exposed_at"],"failure":failure});
    if let Some(authenticated) = job["formation_authenticated"].as_bool() {
        let status = crate::worker_orders::formation_status(authenticated);
        receipt.as_object_mut().unwrap().extend(status.as_object().unwrap().clone());
    }
    receipt
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn identical_projection_and_conflict() {
        let job = json!({"trial_id":"one","principal":"r","disclosure":"restricted",
            "failure":"source_corrupt","request_sha256":"first","secret":"internal"});
        assert_eq!(status(&job)["failure"], "execution_failed");
        assert!(status(&job).get("secret").is_none());
        assert!(check_idempotency(&job, "first").is_ok());
        assert_eq!(check_idempotency(&job, "second").unwrap_err().status, 409);
        assert_eq!(owned(Some(job), "other").unwrap_err().status, 404);
    }

    #[test]
    fn worker_lock_uses_python_queue_identity() {
        // This expected digest is canonical_hash([prefix, environment]) as
        // calculated by the existing Python implementation.
        assert_eq!(worker_lock("qr_bt_eng_rust_fixture_", "engineering").unwrap(),
            "qr:backtest:3bdf646d26d0e328aa206226d107b346b8e6bebeaa3d8d75");
    }
}
