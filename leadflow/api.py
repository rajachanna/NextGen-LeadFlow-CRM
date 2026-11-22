"""LeadFlow localhost API. Explicit authentication and signed form ingestion."""
import argparse
import hashlib
import hmac
import json
import mimetypes
import os
import re
import time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .store import Store,InvalidInput,NotFound
from .ai import configured,write_draft

WEB=Path(__file__).resolve().parents[1]/"web"
ALLOWED={"/":"index.html","/index.html":"index.html","/styles.css":"styles.css",
         "/app.js":"app.js","/favicon.svg":"favicon.svg"}
BODY_LIMIT=12000

def valid_signature(key,timestamp,signature,raw,clock=None):
    """HMAC-SHA256 of timestamp followed by dot and raw bytes, TTL 300s."""
    if not key or not timestamp or not signature: return False
    if not re.fullmatch(r"\d{10}",timestamp): return False
    if abs((time.time() if clock is None else clock)-int(timestamp))>300: return False
    if not re.fullmatch(r"[a-fA-F0-9]{64}",signature): return False
    expected=hmac.new(key.encode(),timestamp.encode()+b"."+raw,hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected,signature.lower())

def handler_factory(store,admin_key="",ingest_key=""):
    class Handler(BaseHTTPRequestHandler):
        server_version="NextGenLeadFlow/1.0"
        def log_message(self,*args): pass
        def send_bytes(self,status,body,mime="application/json; charset=utf-8"):
            payload=body if isinstance(body,bytes) else body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(payload)))
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self'; "
                "img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def json(self,status,value):
            self.send_bytes(status,json.dumps(value,ensure_ascii=False))
        def error(self,status,msg):
            self.json(status,{"error":msg})
        def admin(self):
            if len(admin_key)<24:
                self.error(503,"Admin API is not configured")
                return False
            if not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+admin_key):
                self.error(401,"Unauthorized")
                return False
            return True

        def body(self):
            if self.headers.get("Transfer-Encoding"):
                raise InvalidInput("Transfer-Encoding is not supported")
            try: length=int(self.headers.get("Content-Length","-1"))
            except ValueError: raise InvalidInput("Invalid Content-Length")
            if length<0 or length>BODY_LIMIT:
                raise InvalidInput("Request body is too large or missing")
            if self.headers.get("Content-Type","").split(";")[0].strip().lower()!="application/json":
                raise InvalidInput("Content-Type must be application/json")
            return self.rfile.read(length)

        def parse_json(self,raw):
            try: data=json.loads(raw)
            except (ValueError,UnicodeDecodeError): raise InvalidInput("Invalid JSON")
            if not isinstance(data,dict): raise InvalidInput("Expected JSON object")
            return data

        def do_GET(self):
            path=urlsplit(self.path).path
            if path=="/api/health":
                self.json(200,{"status":"ok","product":"NextGen LeadFlow CRM",
                               "scoring":"transparent_rules_v1","ai_available":configured(),
                               "outbound_delivery":False})
                return
            if path in ("/api/leads","/api/metrics","/api/events"):
                if not self.admin(): return
                if path=="/api/leads": self.json(200,{"items":store.all()})
                elif path=="/api/metrics": self.json(200,store.metrics())
                else: self.json(200,{"items":store.events()})
                return
            if path.startswith("/api/leads/"):
                if not self.admin(): return
                lead_id=path.split("/")[-1]
                try: self.json(200,store.one(lead_id))
                except NotFound: self.error(404,"Lead not found")
                return
            if path in ALLOWED:
                file=WEB/ALLOWED[path]
                if not file.is_file(): self.error(404,"Not found");return
                mime=mimetypes.guess_type(file.name)[0] or "application/octet-stream"
                self.send_bytes(200,file.read_bytes(),mime)
                return
            self.error(404,"Not found")

        def do_POST(self):
            path=urlsplit(self.path).path
            if path not in ("/api/leads","/api/followups/preview","/api/ingest"):
                self.error(404,"Not found");return
            if path=="/api/ingest":
                if len(ingest_key)<24:
                    self.error(503,"Webhook ingestion disabled");return
            elif not self.admin(): return
            try:
                raw=self.body()
                if path=="/api/ingest":
                    if not valid_signature(ingest_key,self.headers.get("X-LeadFlow-Timestamp",""),
                                           self.headers.get("X-LeadFlow-Signature",""),raw):
                        self.error(403,"Invalid or expired signature");return
                payload=self.parse_json(raw)
                if path=="/api/leads":
                    self.json(201,store.create(payload))
                elif path=="/api/ingest":
                    external=payload.get("external_id")
                    if not external: raise InvalidInput("external_id is required for idempotency")
                    result=store.create(payload,external_id=external)
                    self.json(201 if result["created"] else 200,result)
                else:
                    lead_id=payload.get("lead_id")
                    if not isinstance(lead_id,str) or not re.fullmatch(r"[a-f0-9]{32}",lead_id):
                        raise InvalidInput("Valid lead_id required")
                    draft=store.preview(lead_id)
                    if payload.get("use_ai") is True:
                        draft,mode=write_draft(store.one(lead_id),draft)
                        draft["mode"]=mode
                    else:
                        draft["mode"]="template"
                    self.json(200,draft)
            except InvalidInput as exc: self.error(400,str(exc))
            except NotFound: self.error(404,"Lead not found")

        def do_PATCH(self):
            path=urlsplit(self.path).path
            match=re.fullmatch(r"/api/leads/([a-f0-9]{32})/stage",path)
            if not match: self.error(404,"Not found");return
            if not self.admin(): return
            try:
                obj=self.parse_json(self.body())
                self.json(200,store.update_stage(match.group(1),obj.get("stage")))
            except InvalidInput as exc: self.error(400,str(exc))
            except NotFound: self.error(404,"Lead not found")

    return Handler

def run():
    parser=argparse.ArgumentParser(description="NextGen LeadFlow CRM reference API")
    parser.add_argument("--host",default=os.environ.get("HOST","127.0.0.1"))
    parser.add_argument("--port",type=int,default=int(os.environ.get("PORT","8995")))
    parser.add_argument("--db",default=os.environ.get("LEADFLOW_DB","./data/leadflow.sqlite3"))
    args=parser.parse_args()
    store=Store(args.db)
    httpd=ThreadingHTTPServer((args.host,args.port),handler_factory(store,
         os.environ.get("LEADFLOW_ADMIN_KEY",""),os.environ.get("LEADFLOW_INGEST_KEY","")))
    print(f"NextGen LeadFlow CRM listening http://{args.host}:{args.port} (outbound disabled)",flush=True)
    try: httpd.serve_forever()
    finally: httpd.server_close()

if __name__=="__main__":run()
