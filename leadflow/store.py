"""Persistent CRM reference store. All contact data belongs to the configured deployment."""
import datetime as dt
import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

from .scoring import SERVICES, TIMELINES, STAGES, parse_budget, score_lead, followup_draft

class InvalidInput(ValueError): pass
class DuplicateInput(ValueError): pass
class NotFound(KeyError): pass

def required_text(data, key, limit=120):
    val = data.get(key, "")
    if not isinstance(val, str):
        raise InvalidInput(f"{key} must be text")
    val = val.strip()
    if not val or len(val) > limit:
        raise InvalidInput(f"{key} is required (max {limit} characters)")
    return val

def optional_text(data, key, limit=150):
    val = data.get(key, "")
    if not isinstance(val, str):
        raise InvalidInput(f"{key} must be text")
    val=val.strip()
    if len(val)>limit:
        raise InvalidInput(f"{key} is too long")
    return val

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

class Store:
    def __init__(self, db_path):
        self.db_path=str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connect(self):
        conn=sqlite3.connect(self.db_path,timeout=8)
        conn.row_factory=sqlite3.Row
        conn.execute("PRAGMA busy_timeout=8000")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def initialize(self):
        with self.connect() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
             CREATE TABLE IF NOT EXISTS leads (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                company TEXT NOT NULL,
                service TEXT NOT NULL,
                budget INTEGER NOT NULL,
                timeline TEXT NOT NULL,
                source TEXT NOT NULL,
                notes TEXT NOT NULL,
                stage TEXT NOT NULL,
                score INTEGER NOT NULL,
                segment TEXT NOT NULL,
                score_reasons TEXT NOT NULL,
                external_id TEXT UNIQUE
             );
             CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                lead_id TEXT,
                event_type TEXT NOT NULL,
                detail TEXT NOT NULL
             );
             CREATE INDEX IF NOT EXISTS lead_stage_idx ON leads(stage);
             CREATE INDEX IF NOT EXISTS lead_created_idx ON leads(created_at DESC);
             CREATE INDEX IF NOT EXISTS event_created_idx ON events(created_at DESC);
            """)

    def create(self, data, external_id=None):
        if not isinstance(data, dict):
            raise InvalidInput("Expected a JSON object")
        name=required_text(data,"name")
        email=required_text(data,"email",160)
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email):
            raise InvalidInput("A valid email address is required")
        company=optional_text(data,"company")
        notes=optional_text(data,"notes",800)
        source=optional_text(data,"source",60) or "Website form"
        service=data.get("service","Other")
        timeline=data.get("timeline","Exploring")
        if service not in SERVICES or timeline not in TIMELINES:
            raise InvalidInput("Unsupported service or timeline")
        try:
            budget=parse_budget(data.get("budget",0))
            details=score_lead({"budget":budget,"timeline":timeline,"service":service,"email":email})
        except ValueError as exc:
            raise InvalidInput(str(exc)) from exc
        if external_id is not None:
            if not isinstance(external_id,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", external_id):
                raise InvalidInput("Invalid external_id")
        lid=uuid.uuid4().hex
        stamp=now()
        record=(lid,stamp,stamp,name,email,company,service,budget,timeline,source,notes,"new",
                details["score"],details["segment"],json.dumps(details["reasons"]),external_id)
        try:
            with self.connect() as c:
                if external_id:
                    previous=c.execute("SELECT id FROM leads WHERE external_id=?",(external_id,)).fetchone()
                    if previous:
                        return {"id":previous["id"],"created":False,"duplicate":True}
                c.execute("INSERT INTO leads VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",record)
                c.execute("INSERT INTO events VALUES (?,?,?,?,?)",
                          (uuid.uuid4().hex,stamp,lid,"lead_created","Lead captured from "+source))
        except sqlite3.IntegrityError:
            if external_id:
                with self.connect() as c:
                    prior=c.execute("SELECT id FROM leads WHERE external_id=?",(external_id,)).fetchone()
                if prior: return {"id":prior["id"],"created":False,"duplicate":True}
            raise DuplicateInput("Could not create record")
        return {"id":lid,"created":True,"score":details["score"],"segment":details["segment"],
                "score_reasons":details["reasons"],"model":"rules-v1"}

    def all(self,limit=200):
        with self.connect() as c:
            rows=c.execute("SELECT * FROM leads ORDER BY created_at DESC,id DESC LIMIT ?",(min(int(limit),500),)).fetchall()
        return [self.convert(r) for r in rows]

    @staticmethod
    def convert(row):
        result=dict(row)
        result["score_reasons"]=json.loads(result["score_reasons"])
        return result

    def one(self,lead_id):
        with self.connect() as c:
            row=c.execute("SELECT * FROM leads WHERE id=?",(lead_id,)).fetchone()
        if not row:
            raise NotFound("Lead not found")
        return self.convert(row)

    def update_stage(self,lead_id,stage):
        if stage not in STAGES:
            raise InvalidInput("Invalid pipeline stage")
        with self.connect() as c:
            row=c.execute("SELECT stage FROM leads WHERE id=?",(lead_id,)).fetchone()
            if row is None:
                raise NotFound("Lead not found")
            if row["stage"] == stage:
                return self.one(lead_id)
            stamp=now()
            c.execute("UPDATE leads SET stage=?, updated_at=? WHERE id=?",(stage,stamp,lead_id))
            c.execute("INSERT INTO events VALUES (?,?,?,?,?)",
                     (uuid.uuid4().hex,stamp,lead_id,"stage_changed",row["stage"]+" → "+stage))
        return self.one(lead_id)

    def metrics(self):
        with self.connect() as c:
            total=c.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
            rows=c.execute("SELECT stage,COUNT(*) AS n FROM leads GROUP BY stage").fetchall()
            high=c.execute("SELECT COUNT(*) FROM leads WHERE score>=75").fetchone()[0]
            avg=c.execute("SELECT COALESCE(ROUND(AVG(score),1),0) FROM leads").fetchone()[0]
        stages={stage:0 for stage in STAGES}
        stages.update({r["stage"]:r["n"] for r in rows})
        return {"total_leads":total,"high_intent":high,"avg_heuristic_score":avg,"stage_counts":stages,
                "source":"sqlite","revenue_tracked":False}

    def events(self,limit=50):
        with self.connect() as c:
            rows=c.execute("SELECT * FROM events ORDER BY created_at DESC,id DESC LIMIT ?",(min(int(limit),200),)).fetchall()
        return [dict(r) for r in rows]

    def preview(self,lead_id):
        return followup_draft(self.one(lead_id))
