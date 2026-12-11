"""Campaign side tables in the injected research authority. One locked row serializes admissions."""
from contextlib import contextmanager, closing, nullcontext
from hashlib import sha256
import json
import re
import sqlite3
from uuid import uuid4

from .schema import require


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def identity(value):
    return sha256(encode(value).encode()).hexdigest()


class Ledger:
    def __init__(self, store):
        self.store = store
        prefix = getattr(store, "prefix", "qr_")
        require(re.fullmatch("qr_[a-z0-9_]*", prefix), "INVALID_NAMESPACE")
        self.campaign, self.trial = (prefix+"blind_"+table for table in ("campaign", "trial"))

    @contextmanager
    def transaction(self, *, write=False):
        central = hasattr(self.store, "connection") and callable(self.store.connection)
        with self.store.connection() if central else nullcontext(self.store) as con:
            sqlite = isinstance(con, sqlite3.Connection)
            try:
                with closing(con.cursor()) as cursor:
                    if sqlite:
                        cursor.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                    elif not sqlite and not central:
                        con.begin()
                    def execute(sql, args=()):
                        cursor.execute(sql if sqlite else sql.replace("?", "%s"), args)
                        return cursor
                    yield execute, "" if sqlite else " FOR UPDATE"
                if not central:
                    con.commit()
            except BaseException:
                if not central:
                    con.rollback()
                raise

    def initialize(self, cid, config):
        require(isinstance(cid, str) and re.fullmatch("[a-z0-9_-]{1,64}", cid), "INVALID_CAMPAIGN")
        with self.transaction(write=True) as (sql, lock):
            engine = " ENGINE=InnoDB" if lock else ""
            sql(f"CREATE TABLE IF NOT EXISTS {self.campaign} (cid VARCHAR(64) PRIMARY KEY, body LONGTEXT NOT NULL)"+engine)
            sql(f"CREATE TABLE IF NOT EXISTS {self.trial} (cid VARCHAR(64), id CHAR(32), body LONGTEXT NOT NULL, PRIMARY KEY(cid,id))"+engine)
            state = dict(config=config, counts={"V1": 0, "V2": 0, "V3": 0}, phase="open",
                         finalists=[], contamination=[])
            sql(f"INSERT INTO {self.campaign} (cid,body) VALUES (?,?)", (cid, encode(state)))

    @contextmanager
    def locked(self, cid):
        with self.transaction(write=True) as (sql, lock):
            row = sql(f"SELECT body FROM {self.campaign} WHERE cid=?"+lock, (cid,)).fetchone()
            require(row, "UNKNOWN_CAMPAIGN")
            state = json.loads(row[0])
            yield state, sql
            sql(f"UPDATE {self.campaign} SET body=? WHERE cid=?", (encode(state), cid))

    def state(self, cid):
        with self.transaction() as (sql, _):
            row = sql(f"SELECT body FROM {self.campaign} WHERE cid=?", (cid,)).fetchone()
            require(row, "UNKNOWN_CAMPAIGN")
            return json.loads(row[0])

    def _insert(self, sql, cid, vault, spec, **metadata):
        tid = uuid4().hex
        trial = dict(id=tid, vault=vault, spec=spec, definition=identity(spec), status="pending", **metadata)
        sql(f"INSERT INTO {self.trial} (cid,id,body) VALUES (?,?,?)", (cid, tid, encode(trial)))
        return tid

    def reserve(self, cid, vault, spec):
        require(vault in ("V0", "V1", "V2"), "VAULT_SEALED")
        with self.locked(cid) as (s, sql):
            require(s["phase"] == "open", "CAMPAIGN_SEALED")
            if vault != "V0":
                require(s["counts"][vault] < s["config"]["budgets"][vault], "BUDGET_EXHAUSTED")
                s["counts"][vault] += 1
            return self._insert(sql, cid, vault, spec)

    def get(self, cid, tid):
        with self.transaction() as (sql, _):
            row = sql(f"SELECT body FROM {self.trial} WHERE cid=? AND id=?", (cid, tid)).fetchone()
            require(row, "UNKNOWN_TRIAL")
            return json.loads(row[0])

    def finish(self, cid, tid, **result):
        with self.locked(cid) as (_, sql):
            body = sql(f"SELECT body FROM {self.trial} WHERE cid=? AND id=?", (cid, tid)).fetchone()
            require(body, "UNKNOWN_TRIAL")
            trial = json.loads(body[0])
            require(trial["status"] == "pending", "TRIAL_FINISHED")
            trial.update(result)
            sql(f"UPDATE {self.trial} SET body=? WHERE cid=? AND id=?", (encode(trial), cid, tid))

    def _trials(self, sql, cid):
        return [json.loads(row[0]) for row in sql(f"SELECT body FROM {self.trial} WHERE cid=? ORDER BY id", (cid,)).fetchall()]

    def disqualify_definition(self, cid, definition, reason, evidence_ref):
        """Operator-only technical exclusion; trial history and query counts are immutable here."""
        require(isinstance(definition, str) and re.fullmatch("[0-9a-f]{64}", definition), "INVALID_DEFINITION")
        require(isinstance(reason, str) and reason.strip(), "REASON_REQUIRED")
        require(isinstance(evidence_ref, str) and evidence_ref.strip(), "EVIDENCE_REQUIRED")
        record = dict(reason=reason, evidence_ref=evidence_ref)
        with self.locked(cid) as (s, sql):
            require(s["phase"] == "open", "CAMPAIGN_SEALED")
            require(any(t["definition"] == definition for t in self._trials(sql, cid)), "UNKNOWN_DEFINITION")
            exclusions = s.setdefault("qualification_exclusions", {})
            require(definition not in exclusions or exclusions[definition] == record, "QUALIFICATION_CONFLICT")
            exclusions[definition] = record
        return record

    def seal(self, cid):
        with self.locked(cid) as (s, sql):
            require(s["phase"] == "open", "CAMPAIGN_SEALED")
            trials = self._trials(sql, cid)
            require(all(t["status"] != "pending" for t in trials), "TRIAL_PENDING")
            passed = {t["definition"] for t in trials if t["vault"] == "V2" and t["status"] == "done"
                      and t.get("feedback") == {"threshold": "pass"}}
            passed.difference_update(s.get("qualification_exclusions", {}))
            def rank(t):
                metrics = t["feedback"]["metrics"]
                tie = (-metrics["excess_sharpe"][0], t["definition"], t["id"])
                if s["config"].get("finalist_rank_by", "excess_sharpe") == "excess_cagr_band":
                    return (-metrics["excess_cagr_band"][0], *tie)
                return tie
            ranked = sorted((t for t in trials if t["vault"] == "V1" and t["status"] == "done"
                             and t["definition"] in passed and "excess_sharpe" in t["feedback"]["metrics"]),
                            key=rank)
            unique = {}
            for t in ranked:
                unique.setdefault(t["definition"], t["id"])
            s["finalists"] = list(unique.values())[:s["config"]["finalist_limit"]]
            require(s["finalists"], "NO_FINALISTS")
            s["phase"] = "sealed"
            return s["finalists"]

    def open_batch(self, cid):
        with self.locked(cid) as (s, sql):
            require(s["phase"] == "sealed", "V3_UNAUTHORIZED")
            trials = {t["id"]: t for t in self._trials(sql, cid)}
            jobs = []
            for finalist in s["finalists"]:
                for vault in s["config"]["vaults"]:
                    if vault["name"].startswith("V3"):
                        spec = trials[finalist]["spec"]
                        tid = self._insert(sql, cid, vault["name"], spec, finalist=finalist, view=vault["view"])
                        jobs.append((tid, vault, spec))
            s["phase"] = "unsealed"
            s["counts"]["V3"] += len(jobs)
            return jobs

    def break_glass(self, cid, reason):
        require(isinstance(reason, str) and reason.strip(), "REASON_REQUIRED")
        with self.locked(cid) as (s, _):
            s["contamination"].append(reason)

    def audit(self, cid):
        with self.transaction() as (sql, _):
            row = sql(f"SELECT body FROM {self.campaign} WHERE cid=?", (cid,)).fetchone()
            require(row, "UNKNOWN_CAMPAIGN")
            state = json.loads(row[0])
            return {"campaign": state, "contamination_count": len(state["contamination"]),
                    "trials": self._trials(sql, cid)}
