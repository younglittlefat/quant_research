//! MySQL remains the authority for job state and result disclosure.
use crate::{
    error::{Error, Result},
    wire,
};
use chrono::{SecondsFormat, Utc};
use mysql::{prelude::Queryable, OptsBuilder, Params, Pool, PooledConn, TxOpts};
use serde_json::{json, Value};
use std::{env, time::Duration};

const FAILED: &[&str] = &["replay_failed", "verification_failed", "seal_failed"];
type Row = (String, String, String, u64, String, String);

pub struct Store {
    pub pool: Pool,
    prefix: String,
    environment: String,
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
        })
    }

    pub fn table(&self, suffix: &str) -> String {
        format!("{}{}", self.prefix, suffix)
    }

    pub fn connection(&self) -> Result<PooledConn> {
        Ok(self.pool.get_conn()?)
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

    pub fn submit(&self, principal: &str, request: &Value, plan: &Value) -> Result<(Value, bool)> {
        let run_id = uuid::Uuid::new_v4().simple().to_string();
        let timestamp = now();
        let key = wire::text(request, "idempotency_key");
        let sha = wire::hash(request)?;
        let job = json!({
            "run_id":run_id,"principal":principal,"trial_id":request["trial_id"],
            "definition_sha256":request["definition_sha256"],"request_sha256":sha,"plan_sha256":wire::hash(plan)?,
            "disclosure":plan["disclosure"],"state":"queued","sequence":0,"created_at":timestamp,
            "updated_at":timestamp,"failure":null,"stage_seconds":null,"attestation":null,"exposed_at":null
        });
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
        let event = json!({"sequence":job["sequence"], "state":job["state"],"updated_at":job["updated_at"],
                           "failure":job["failure"],"stage_seconds":job["stage_seconds"]});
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

    pub fn retry(&self, run_id: &str) -> Result<Value> {
        let mut conn = self.connection()?;
        let mut tx = conn.start_transaction(TxOpts::default())?;
        let mut job = self
            .read(&mut tx, "run_id=? FOR UPDATE", (run_id,).into())?
            .ok_or_else(|| Error::new("run_not_available", 404))?;
        if !FAILED.contains(&wire::text(&job, "state")) {
            return Err(Error::new("run_not_failed", 409));
        }
        job["state"] = json!("queued");
        job["failure"] = Value::Null;
        job["stage_seconds"] = Value::Null;
        self.update(&mut tx, &mut job)?;
        tx.commit()?;
        Ok(status(&job))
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
    json!({"run_id":job["run_id"],"trial_id":job["trial_id"],"definition_sha256":job["definition_sha256"],
           "state":job["state"],"created_at":job["created_at"],"updated_at":job["updated_at"],
           "exposed_at":job["exposed_at"],"failure":failure})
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
}
