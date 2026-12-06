"""Local-only admin PoC. SQLite inquiry persistence, analytics, and contract audit."""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import hmac
import json
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker, ValidationError

ROOT = Path(__file__).resolve().parent
SCHEMA = json.loads((ROOT.parents[1] / "shared/contracts/v0.1.schema.json").read_text())
FIXTURE = json.loads((ROOT / "fixture.json").read_text())
MAX_BODY = 16384
EVENTS = ("page_view", "product_view", "inquiry_click", "inquiry_success")


def validate(data, name):
    Draft202012Validator(
        {"$schema": SCHEMA["$schema"], "$defs": SCHEMA["$defs"], "$ref": f"#/$defs/{name}"},
        format_checker=FormatChecker(),
    ).validate(data)


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def result(data):
    return {"status": "success", "result": data, "error": None}


def failure(code, message):
    return {"status": "error", "result": None,
            "error": {"code": code, "message": message, "retryable": False}}


class InquiryConflict(ValueError):
    """A previously used inquiry id has different content."""


class Store:
    def __init__(self, path, blueprint):
        validate(blueprint, "WebsiteBlueprint")
        self.path = str(path)
        self.blueprint = blueprint
        self.site_id = blueprint["site_id"]
        with self.connection() as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS inquiries(
                    site_id TEXT NOT NULL, inquiry_id TEXT NOT NULL,
                    name TEXT NOT NULL, email TEXT NOT NULL, message TEXT NOT NULL,
                    product_id TEXT, created_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'new',
                    PRIMARY KEY(site_id,inquiry_id)
                );
                CREATE TABLE IF NOT EXISTS events(
                    site_id TEXT NOT NULL, event_id TEXT NOT NULL,
                    event_type TEXT NOT NULL, occurred_at TEXT NOT NULL,
                    page_id TEXT, product_id TEXT,
                    PRIMARY KEY(site_id,event_id)
                );
            """)

    @contextmanager
    def connection(self):
        c = sqlite3.connect(self.path)
        c.row_factory = sqlite3.Row
        try:
            with c:
                yield c
        finally:
            c.close()

    def check_site(self, site_id):
        if site_id != self.site_id:
            raise ValueError("Unknown site")

    def check_references(self, page_id=None, product_id=None):
        if page_id is not None and page_id not in {p["page_id"] for p in self.blueprint["pages"]}:
            raise ValueError("Unknown page")
        if product_id is not None and product_id not in {p["product_id"] for p in self.blueprint["products"]}:
            raise ValueError("Unknown product")

    def save_inquiry(self, data, *, rc=False):
        required = {"site_id", "inquiry_id", "name", "email", "message", "product_id"}
        if not isinstance(data, dict) or set(data) != required:
            raise ValueError("Invalid inquiry fields")
        self.check_site(data["site_id"])
        self.check_references(product_id=data["product_id"])
        for key, maximum in (("name", 120), ("email", 254), ("message", 2000), ("inquiry_id", 100)):
            if not isinstance(data[key], str) or not data[key].strip() or len(data[key]) > maximum:
                raise ValueError("Invalid inquiry field")
        if not re.fullmatch(r"\S+@[^\s@]+\.[^\s@]+" if rc else r"[^\s@]+@[^\s@]+\.[^\s@]+", data["email"]):
            raise ValueError("Invalid email")
        now = utcnow()
        key = (self.site_id, data["inquiry_id"])
        with self.connection() as c:
            c.execute("BEGIN IMMEDIATE")
            old = c.execute("SELECT * FROM inquiries WHERE site_id=? AND inquiry_id=?", key).fetchone()
            if old:
                if any(old[k] != data[k] for k in ("name", "email", "message", "product_id")):
                    raise InquiryConflict("Inquiry id already used")
                return {"inquiry_id": data["inquiry_id"], "duplicate": True}
            c.execute("INSERT INTO inquiries VALUES(?,?,?,?,?,?,?,?)",
                      (*key, data["name"], data["email"], data["message"], data["product_id"], now, "new"))
            # Persist success event and inquiry together; keep analytics free of contact/message.
            event_id = str(uuid.uuid4())
            c.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",
                      (self.site_id, event_id, "inquiry_success", now, None, data["product_id"]))
        return {"inquiry_id": data["inquiry_id"], "duplicate": False}

    def save_event(self, data):
        validate(data, "AnalyticsEvent")
        self.check_site(data["site_id"])
        self.check_references(data["page_id"], data["product_id"])
        if data["event_type"] == "inquiry_success":
            raise ValueError("Success events are generated server-side")
        fields = ("site_id", "event_id", "event_type", "occurred_at", "page_id", "product_id")
        if any(len(data[key]) > 200 for key in fields if isinstance(data[key], str)):
            raise ValueError("Event field too long")
        with self.connection() as c:
            c.execute("BEGIN IMMEDIATE")
            old = c.execute("SELECT * FROM events WHERE site_id=? AND event_id=?",
                            (data["site_id"], data["event_id"])).fetchone()
            if old:
                if any(old[k] != data[k] for k in fields):
                    raise ValueError("Event id already used")
                return {"duplicate": True}
            c.execute("INSERT INTO events VALUES(?,?,?,?,?,?)", tuple(data[k] for k in fields))
        return {"duplicate": False}

    def inquiries(self, limit=None):
        query = "SELECT * FROM inquiries WHERE site_id=? ORDER BY created_at DESC, rowid DESC"
        params = (self.site_id,)
        if limit is not None:
            query += " LIMIT ?"
            params += (limit,)
        with self.connection() as c:
            return [dict(row) for row in c.execute(query, params)]

    def mark_read(self, inquiry_id):
        with self.connection() as c:
            changed = c.execute("UPDATE inquiries SET status='read' WHERE site_id=? AND inquiry_id=?", (self.site_id, inquiry_id))
            if changed.rowcount == 0:
                raise ValueError("Unknown inquiry")
        return {"inquiry_id": inquiry_id, "status": "read"}

    def stats(self):
        with self.connection() as c:
            counts = dict(c.execute("SELECT event_type, COUNT(*) FROM events WHERE site_id=? GROUP BY event_type", (self.site_id,)))
            unread = c.execute("SELECT COUNT(*) FROM inquiries WHERE site_id=? AND status='new'", (self.site_id,)).fetchone()[0]
        stats = {event: counts.get(event, 0) for event in EVENTS}
        stats["new_inquiries"] = unread
        stats["inquiry_conversion_per_click"] = (
            stats["inquiry_success"] / stats["inquiry_click"] if stats["inquiry_click"] else None
        )
        return stats


def audit(blueprint, revision="draft"):
    validate(blueprint, "WebsiteBlueprint")
    issues = []

    def add(page, check, severity, evidence, suggestion):
        issues.append({"page": page, "check_id": check, "severity": severity,
                       "evidence": evidence, "owner": "quality",
                       "suggestion": suggestion, "recheck_status": "pending"})

    page_ids = [p["page_id"] for p in blueprint["pages"]]
    types = {p["type"] for p in blueprint["pages"]}
    slugs = [p["slug"] for p in blueprint["pages"]]
    products = {p["product_id"] for p in blueprint["products"]}
    if len(set(page_ids)) != len(page_ids) or len(set(slugs)) != len(slugs):
        add(None, "unique-page", "error", "Page identifiers or slugs are duplicated.", "Assign unique page IDs and slugs.")
    for required in ("home", "products", "product_detail", "about", "contact"):
        if required not in types:
            add(None, "required-page:" + required, "error", "Required page absent: " + required, "Generate the missing page.")
    if not blueprint["company"]["contact"]:
        add(None, "company-contact", "warning", "No verified company contact supplied.", "Request verified contact information.")
    for link in blueprint["navigation"]:
        if link["page_id"] not in page_ids:
            add(None, "navigation-target", "error", "Navigation points to missing page.", "Reference an existing page.")
    for p in blueprint["pages"]:
        if not p["seo"]["title"]:
            add(p["page_id"], "seo-title", "error", "SEO title missing.", "Supply a grounded page title.")
        if not p["seo"]["description"]:
            add(p["page_id"], "seo-description", "warning", "SEO description missing.", "Write a factual description.")
        if not set(p["product_ids"]).issubset(products):
            add(p["page_id"], "product-reference", "error", "Unknown product reference.", "Reference an existing product.")
    report = {"schema_version": "0.1", "site_id": blueprint["site_id"], "revision": revision,
              "status": "failed" if any(i["severity"] == "error" for i in issues) else "passed", "issues": issues}
    validate(report, "AuditReport")
    return report


def make_server(store, token, port=8765):
    if not isinstance(token, str) or len(token) < 24:
        raise ValueError("Set a local admin token of at least 24 characters")
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            # No PII in local request logs.
            pass

        def render(self, status, payload):
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def authenticated(self):
            return hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + token)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/":
                html = (ROOT / "index.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(html)
                return
            if not self.authenticated():
                self.render(401, failure("unauthorized", "Admin authorization required"))
                return
            methods = {"/api/admin/inquiries": store.inquiries,
                       "/api/admin/stats": store.stats,
                       "/api/admin/audit": lambda: audit(store.blueprint)}
            if path not in methods:
                self.render(404, failure("not_found", "Unknown endpoint"))
                return
            self.render(200, result(methods[path]()))

        def do_POST(self):
            path = urlsplit(self.path).path
            if path.startswith("/api/admin/") and not self.authenticated():
                self.render(401, failure("unauthorized", "Admin authorization required"))
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > MAX_BODY:
                    self.render(413, failure("invalid_size", "Invalid body length"))
                    return
                if self.headers.get_content_type() != "application/json":
                    self.render(415, failure("invalid_type", "JSON required"))
                    return
                data = json.loads(self.rfile.read(length))
                if path == "/api/inquiries":
                    response = store.save_inquiry(data)
                elif path == "/api/events":
                    response = store.save_event(data)
                elif path == "/api/admin/read":
                    if not isinstance(data, dict) or set(data) != {"inquiry_id"} or not isinstance(data["inquiry_id"], str):
                        raise ValueError("Invalid inquiry identifier")
                    response = store.mark_read(data["inquiry_id"])
                else:
                    self.render(404, failure("not_found", "Unknown endpoint"))
                    return
                self.render(200, result(response))
            except (ValueError, ValidationError, TypeError):
                self.render(400, failure("invalid_input", "Invalid input or unknown reference"))
    # Local-only server, never binds a network interface.
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    token = os.environ.get("GROWX_ADMIN_TOKEN", "")
    server = make_server(Store(ROOT / "admin.local.sqlite", FIXTURE), token)
    print("Local demo: http://127.0.0.1:8765")
    server.serve_forever()
