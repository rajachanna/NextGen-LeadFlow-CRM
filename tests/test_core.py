import hashlib
import hmac
import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer

from leadflow.store import Store, InvalidInput, NotFound
from leadflow.scoring import score_lead, parse_budget, followup_draft
from leadflow.api import valid_signature, handler_factory
from leadflow.ai import extract

ADMIN="test-only-admin-secret-keep-out-123456789"
INGEST="test-only-ingestion-secret-123456789"

def sample(**overrides):
    return dict({"name":"Avery Mitchell","email":"avery@example.test",
        "company":"Example Studio","service":"CRM integration","budget":5000,
        "timeline":"Immediately","source":"test form"},**overrides)

class ScoringTests(unittest.TestCase):
    def test_score_reasons(self):
        result=score_lead(sample())
        self.assertEqual(result["score"],100)
        self.assertEqual(result["segment"],"High intent")
        self.assertFalse(result["predictive"])
        self.assertEqual(len(result["reasons"]),5)
    def test_low_score(self):
        row=score_lead({"budget":0,"timeline":"Exploring","service":"Other","email":""})
        self.assertEqual(row["score"],20)
        self.assertEqual(row["segment"],"Nurture")
    def test_bad_budgets(self):
        for amount in [-1,"bad","NaN","Infinity",10000001]:
            with self.subTest(amount=amount),self.assertRaises(ValueError):
                parse_budget(amount)
    def test_draft_never_sent(self):
        d=followup_draft({**sample(),"id":"aaa","stage":"proposal"})
        self.assertFalse(d["sent"])
        self.assertEqual(d["delivery"],"draft_only")
        self.assertIn("proposal",d["subject"])
    def test_ai_response_extraction(self):
        self.assertEqual(extract({"output":[{"type":"message","content":[{"type":"output_text","text":"Hello"}]}]}),"Hello")
        self.assertEqual(extract({}),"")

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.temp.name)/"test.sqlite3")
    def tearDown(self):self.temp.cleanup()
    def test_create_and_persist(self):
        value=self.store.create(sample())
        self.assertTrue(value["created"])
        self.assertEqual(self.store.metrics()["total_leads"],1)
        self.assertEqual(self.store.one(value["id"])["score"],100)
        new=Store(Path(self.temp.name)/"test.sqlite3")
        self.assertEqual(len(new.all()),1)
    def test_duplicate_webhook_id(self):
        first=self.store.create(sample(),external_id="form-event-01")
        second=self.store.create(sample(),external_id="form-event-01")
        self.assertFalse(second["created"])
        self.assertEqual(first["id"],second["id"])
        self.assertEqual(len(self.store.all()),1)
    def test_invalid_input(self):
        for bad in [{"name":"","email":"a@example.test"},
                    {"name":"A","email":"invalid"},
                    {"name":"A","email":"a@example.test","budget":-1},
                    {"name":"A","email":"a@example.test","timeline":"unknown"},
                    {"name":"A","email":"a@example.test","service":"unknown"}]:
            with self.subTest(bad=bad),self.assertRaises(InvalidInput):
                self.store.create(bad)
    def test_stage_event(self):
        lead=self.store.create(sample())["id"]
        record=self.store.update_stage(lead,"proposal")
        self.assertEqual(record["stage"],"proposal")
        self.assertTrue(any(x["event_type"]=="stage_changed" for x in self.store.events()))
        with self.assertRaises(InvalidInput):self.store.update_stage(lead,"hacked")
        with self.assertRaises(NotFound):self.store.one("missing")
    def test_preview(self):
        lead=self.store.create(sample())["id"]
        self.assertIn("Avery",self.store.preview(lead)["body"])
        self.assertFalse(self.store.preview(lead)["sent"])

class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.store=Store(Path(cls.temp.name)/"api.sqlite3")
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),handler_factory(cls.store,ADMIN,INGEST))
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.temp.cleanup()

    def call(self,method,path,body=None,auth=True,headers=None):
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        h=dict(headers or {})
        if auth:h["Authorization"]="Bearer "+ADMIN
        if isinstance(body,dict):
            body=json.dumps(body)
            h["Content-Type"]="application/json"
        conn.request(method,path,body=body,headers=h)
        response=conn.getresponse()
        raw=response.read()
        status=response.status
        ct=response.getheader("Content-Type","")
        content=json.loads(raw) if ct.startswith("application/json") else raw.decode()
        conn.close()
        return status,content

    def test_health_and_static(self):
        status,obj=self.call("GET","/api/health",auth=False)
        self.assertEqual(status,200)
        self.assertFalse(obj["outbound_delivery"])
        self.assertEqual(self.call("GET","/",auth=False)[0],200)
        self.assertEqual(self.call("GET","/app.js",auth=False)[0],200)
        self.assertEqual(self.call("GET","/.env",auth=False)[0],404)
    def test_admin_auth(self):
        self.assertEqual(self.call("GET","/api/leads",auth=False)[0],401)
        self.assertEqual(self.call("POST","/api/leads",sample(),auth=False)[0],401)
        self.assertEqual(self.call("PATCH","/api/leads/abcdefabcdefabcdefabcdefabcdefab/stage",{"stage":"won"},auth=False)[0],401)
    def test_admin_crud_and_draft(self):
        status,obj=self.call("POST","/api/leads",sample())
        self.assertEqual(status,201)
        lid=obj["id"]
        self.assertEqual(self.call("GET","/api/leads")[0],200)
        self.assertEqual(self.call("GET","/api/metrics")[0],200)
        self.assertEqual(self.call("GET","/api/events")[0],200)
        self.assertEqual(self.call("GET","/api/leads/"+lid)[0],200)
        status,draft=self.call("POST","/api/followups/preview",{"lead_id":lid,"use_ai":False})
        self.assertEqual(status,200)
        self.assertEqual(draft["mode"],"template")
        self.assertFalse(draft["sent"])
        status,record=self.call("PATCH","/api/leads/"+lid+"/stage",{"stage":"proposal"})
        self.assertEqual(status,200)
        self.assertEqual(record["stage"],"proposal")
    def test_invalid_requests(self):
        self.assertEqual(self.call("POST","/api/leads",body="bad",headers={"Content-Type":"text/plain"})[0],400)
        self.assertEqual(self.call("POST","/api/leads",body="[]",headers={"Content-Type":"application/json"})[0],400)
        self.assertEqual(self.call("POST","/api/leads",body="z"*13000,headers={"Content-Type":"application/json"})[0],400)
        self.assertEqual(self.call("GET","/api/leads/not-here")[0],404)
    def test_hmac_reject_and_idempotency(self):
        raw=json.dumps({**sample(),"external_id":"submission-900"}).encode()
        timestamp=str(int(time.time()))
        signature=hmac.new(INGEST.encode(),timestamp.encode()+b"."+raw,hashlib.sha256).hexdigest()
        self.assertTrue(valid_signature(INGEST,timestamp,signature,raw))
        self.assertFalse(valid_signature(INGEST,str(int(time.time())-400),signature,raw))
        self.assertFalse(valid_signature(INGEST,timestamp,"0"*64,raw))
        headers={"Content-Type":"application/json","X-LeadFlow-Timestamp":timestamp,"X-LeadFlow-Signature":"0"*64}
        self.assertEqual(self.call("POST","/api/ingest",body=raw,auth=False,headers=headers)[0],403)
        headers["X-LeadFlow-Signature"]=signature
        s1,first=self.call("POST","/api/ingest",body=raw,auth=False,headers=headers)
        s2,second=self.call("POST","/api/ingest",body=raw,auth=False,headers=headers)
        self.assertEqual((s1,s2),(201,200))
        self.assertEqual(first["id"],second["id"])
        self.assertTrue(second["duplicate"])

if __name__=="__main__":unittest.main()
