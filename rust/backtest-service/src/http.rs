//! Loopback HTTP transport. Financial execution belongs to the worker.
use crate::{
    dividend_preparation::{self, InputArchive},
    error::{Error, Result},
    orders_preparation,
    plan::Registry,
    queue::{self, Store},
    wire,
    worker_archive,
};
use axum::{
    body::{to_bytes, Body},
    extract::{Request, State},
    http::{header, Method, StatusCode},
    response::Response,
    routing::any,
    Router,
};
use serde_json::{json, Value};
use std::{collections::BTreeSet, path::{Path, PathBuf}, sync::Arc, time::Duration};
use subtle::ConstantTimeEq;

pub struct Api {
    store: Arc<Store>,
    registry: Registry,
    tokens: Vec<(String, [u8; 32])>,
    build: String,
    release: PathBuf,
    dividend: Option<dividend_preparation::Service>,
    orders: Option<orders_preparation::Service>,
}

impl InputArchive for worker_archive::Archive {
    fn read(&self, reference: &Value) -> Result<Vec<u8>> {
        worker_archive::Archive::read(self, reference)
    }
    fn put_bytes(&self, bytes: &[u8]) -> Result<Value> {
        worker_archive::Archive::put_bytes(self, bytes)
    }
}

impl Api {
    pub fn new(store: Store, registry: Registry, tokens: &Value, build: &str, release: PathBuf) -> Result<Self> {
        if !wire::digest(build) {
            return Err(Error::bad("invalid_worker_installation"));
        }
        let mut values = BTreeSet::new();
        let mut hashes = Vec::new();
        let map = tokens
            .as_object()
            .filter(|t| !t.is_empty())
            .ok_or_else(|| Error::bad("invalid_authentication_settings"))?;
        for (name, value) in map {
            let hash = value.as_str().unwrap_or("");
            if !wire::token(name) || !wire::digest(hash) || !values.insert(hash) {
                return Err(Error::bad("invalid_authentication_settings"));
            }
            let mut bytes = [0; 32];
            hex::decode_to_slice(hash, &mut bytes)
                .map_err(|_| Error::bad("invalid_authentication_settings"))?;
            hashes.push((name.clone(), bytes));
        }
        Ok(Self {
            store: Arc::new(store),
            registry,
            tokens: hashes,
            build: build.to_owned(),
            release,
            dividend: None,
            orders: None,
        })
    }

    /// Enable only the operator-pinned dividend template.  Archive creation
    /// retains the native service's engineering isolation gate.
    pub fn with_dividend(mut self, settings: &Value, archive_root: &Path, build: &str) -> Result<Self> {
        let archive = Arc::new(worker_archive::Archive::new(archive_root, Arc::clone(&self.store))?);
        self.dividend = Some(dividend_preparation::Service::new(settings, &self.registry, archive, build)?);
        Ok(self)
    }

    pub fn with_orders(mut self, archive_root: &Path, build: &str) -> Result<Self> {
        let root = self.registry.plan_directory().ok_or_else(|| Error::new("unsafe_plan_directory",503))?;
        let archive = Arc::new(worker_archive::Archive::new(archive_root,Arc::clone(&self.store))?);
        self.orders = Some(orders_preparation::Service::new(root,&self.release,archive,build)?);
        Ok(self)
    }

    fn authenticate(&self, authorization: &str) -> Result<String> {
        use sha2::{Digest, Sha256};
        let bearer = authorization
            .strip_prefix("Bearer ")
            .filter(|s| {
                (32..=256).contains(&s.len())
                    && s.bytes()
                        .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_'))
            })
            .ok_or_else(authentication_error)?;
        let received: [u8; 32] = Sha256::digest(bearer.as_bytes()).into();
        let mut principal = None;
        for (name, hash) in &self.tokens {
            if bool::from(received.ct_eq(hash)) {
                principal = Some(name.clone());
            }
        }
        principal.ok_or_else(authentication_error)
    }

    fn dispatch(
        &self,
        principal: &str,
        method: &Method,
        target: &str,
        body: &[u8],
    ) -> Result<(u16, Value)> {
        if method == Method::POST && target == "/dividend-plans" {
            let preparation = self.dividend.as_ref().ok_or_else(unavailable_run)?;
            return Ok((200, preparation.prepare(body, principal)?));
        }
        if method == Method::POST && target == "/order-plans" {
            return Ok((200,self.orders.as_ref().ok_or_else(unavailable_run)?.prepare(body,principal)?));
        }
        if method == Method::POST && target == "/runs" {
            let request = wire::parse(body)?;
            if !wire::fields(
                &request,
                &["trial_id", "definition_sha256", "idempotency_key"],
            ) {
                return Err(Error::bad("invalid_submission_fields"));
            }
            let trial = wire::text(&request, "trial_id");
            let definition = wire::text(&request, "definition_sha256");
            let key = wire::text(&request, "idempotency_key");
            if !wire::token(trial) || !wire::digest(definition) || !wire::token(key) {
                return Err(Error::bad("invalid_submission_identity"));
            }
            if let Some(job) = self.store.find(principal, key)? {
                queue::check_idempotency(&job, &wire::hash(&request)?)?;
                return Ok((200, queue::status(&job)));
            }
            let plan = self.registry.get(trial, definition, principal)?;
            // A registered historical plan is not evidence that its runner,
            // independent audit, archive and signer have migrated.  Reject a
            // new submission before it can block the queue.  Existing keys
            // above still return their original job without changing history.
            crate::worker::validate_new_plan(&plan, &self.build, &self.release)?;
            let formation = if crate::worker_orders::supports(&plan) {
                let admission = crate::orders_admission::load(&self.release, &plan)?;
                Some(crate::worker_orders::formation_authenticated(&plan, admission.as_ref().map(|(_, a)| a)))
            } else { None };
            let (job, created) = self.store.submit(principal, &request, &plan, formation)?;
            return Ok((if created { 202 } else { 200 }, queue::status(&job)));
        }
        let tail = target.strip_prefix("/runs/").ok_or_else(unavailable_run)?;
        if method != Method::GET {
            return Err(unavailable_run());
        }
        if let Some(id) = tail.strip_suffix("/result").filter(|id| wire::run_id(id)) {
            return Ok((200, self.store.result(id, principal)?));
        }
        if !wire::run_id(tail) {
            return Err(unavailable_run());
        }
        let job = queue::owned(self.store.get(tail)?, principal)?;
        Ok((200, queue::status(&job)))
    }
}

fn unavailable_run() -> Error {
    Error::new("run_not_available", 404)
}

fn authentication_error() -> Error {
    Error::new("authentication_required", 401)
}

async fn receive(api: Arc<Api>, request: Request) -> Result<(u16, Value)> {
    let mut header = request.headers().get_all(header::AUTHORIZATION).iter();
    let auth = header
        .next()
        .and_then(|v| v.to_str().ok())
        .ok_or_else(authentication_error)?;
    if header.next().is_some() {
        return Err(authentication_error());
    }
    let principal = api.authenticate(auth)?;

    let method = request.method().clone();
    let uri = request.uri();
    let target = uri.path().to_owned();
    let plain_path = uri.query().is_none() && uri.authority().is_none() && uri.scheme().is_none();
    let body = if method == Method::POST {
        if request.headers().contains_key(header::TRANSFER_ENCODING) {
            return Err(Error::bad("unsupported_transfer_encoding"));
        }
        let mut lengths = request.headers().get_all(header::CONTENT_LENGTH).iter();
        let limit = if target == "/order-plans" { 256 * 1024 * 1024 } else { 8192 };
        let length = lengths
            .next()
            .and_then(|v| v.to_str().ok())
            .filter(|s| !s.is_empty() && s.len() <= 9 && s.bytes().all(|b| b.is_ascii_digit()))
            .ok_or_else(|| Error::bad("invalid_request_size"))?;
        if lengths.next().is_some() {
            return Err(Error::bad("invalid_request_size"));
        }
        let length = length
            .parse::<usize>()
            .map_err(|_| Error::bad("invalid_request_size"))?;
        if length > limit {
            return Err(Error::new("request_too_large", 413));
        }
        if !request
            .headers()
            .get(header::CONTENT_TYPE)
            .and_then(|v| v.to_str().ok())
            .is_some_and(|v| {
                v.split(';')
                    .next()
                    .unwrap()
                    .trim()
                    .eq_ignore_ascii_case("application/json")
            })
        {
            return Err(Error::new("json_required", 415));
        }
        let bytes = tokio::time::timeout(
            Duration::from_secs(10),
            to_bytes(request.into_body(), length),
        )
        .await
        .map_err(|_| Error::unavailable())?
        .map_err(|_| Error::bad("incomplete_request"))?;
        if bytes.len() != length {
            return Err(Error::bad("incomplete_request"));
        }
        bytes
    } else {
        Default::default()
    };
    if !plain_path {
        return Err(unavailable_run());
    }
    tokio::task::spawn_blocking(move || api.dispatch(&principal, &method, &target, &body))
        .await
        .map_err(|_| Error::unavailable())?
}

async fn respond(State(api): State<Arc<Api>>, req: Request) -> Response {
    let order_submission = req.method() == Method::POST && req.uri().path() == "/order-plans";
    let (status, body) = match receive(api, req).await {
        Ok((status, value)) => (status, value),
        Err(error) if (order_submission && error.status == 400) || error.code == "invalid_research_order_admission" => {
            let mut receipt = crate::worker_orders::formation_status(false);
            receipt["error"] = json!(error.code);
            (error.status, receipt)
        }
        Err(error) => (error.status, json!({"error":error.code})),
    };
    let (status, encoded) = match wire::canonical(&body) {
        Ok(encoded) => (status, encoded),
        Err(_) => (503, r#"{"error":"service_unavailable"}"#.into()),
    };
    let mut response = Response::builder()
        .status(StatusCode::from_u16(status).unwrap())
        .header(header::CONTENT_TYPE, "application/json; charset=utf-8")
        .header(header::CACHE_CONTROL, "no-store")
        .header("x-content-type-options", "nosniff");
    if status == 401 {
        response = response.header(header::WWW_AUTHENTICATE, "Bearer");
    }
    response.body(Body::from(encoded)).unwrap()
}

pub async fn serve(api: Api, port: u16) -> Result<()> {
    let server = tokio::net::TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, port))
        .await
        .map_err(|_| Error::unavailable())?;
    let router = Router::new()
        .fallback(any(respond))
        .with_state(Arc::new(api));
    axum::serve(server, router)
        .await
        .map_err(|_| Error::unavailable())
}
