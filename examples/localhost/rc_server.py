"""Loopback adapter for inquiry API v0.1.0-rc.1 (not a production host)."""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import hmac
import json
import os
import re
import sqlite3

from app import Store, InquiryConflict, FIXTURE, MAX_BODY

# RC shape: nonempty hexadecimal UUID-like reference as accepted by the worker.
UUID = re.compile(r"[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}", re.IGNORECASE)
EMAIL = re.compile(r"\S+@[^\s@]+\.[^\s@]+")
ROOT = Path(__file__).resolve().parent
POST_PATHS = {"/api/inquiries", "/api/admin/read"}


def wire_record(row):
    timestamp = datetime.fromisoformat(row["created_at"])
    return {
        "id": row["inquiry_id"],
        "name": row["name"],
        "email": row["email"],
        "product": row["product_id"] or "",
        "message": row["message"],
        "is_read": int(row["status"] == "read"),
        "created_at": timestamp.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
    }


def make_rc_server(store, token, port=8765):
    """Explicit separate HTTP entry point. Origin fixed at bound server, not request Host."""
    if not isinstance(token, str) or len(token) < 24:
        raise ValueError("Set a local admin token of at least 24 characters")
    products = {p["product_id"] for p in store.blueprint["products"]}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def authenticated(self):
            return hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + token)

        def render(self, status, payload):
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def error(self, status, message):
            self.render(status, {"error": message})

        def authorized(self, path):
            if path.startswith("/api/admin/") and not self.authenticated():
                self.error(403, "Merchant sign-in required")
                return False
            return True

        def do_GET(self):
            path = urlsplit(self.path).path
            if not self.authorized(path):
                return
            if path != "/api/admin/inquiries":
                self.error(404, "Not found")
                return
            try:
                self.render(200, [wire_record(row) for row in store.inquiries(limit=100)])
            except (sqlite3.Error, ValueError):
                self.error(503, "Temporarily unavailable")

        def do_POST(self):
            path = urlsplit(self.path).path
            if not self.authorized(path):
                return
            if path not in POST_PATHS:
                self.error(404, "Unknown operation")
                return
            origin = f"http://127.0.0.1:{self.server.server_address[1]}"
            if self.headers.get("Origin") != origin or not self.headers.get("Content-Type", "").startswith("application/json"):
                self.error(403, "Invalid request origin or format")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self.error(400, "Invalid JSON")
                return
            if length > MAX_BODY:
                self.error(413, "Request too large")
                return
            if length <= 0:
                self.error(400, "Invalid JSON")
                return
            try:
                data = json.loads(self.rfile.read(length))
            except (UnicodeError, ValueError):
                self.error(400, "Invalid JSON")
                return
            if not isinstance(data, dict) or not isinstance(data.get("id"), str) or not UUID.fullmatch(data["id"]):
                self.error(400, "Invalid reference")
                return
            ident = data["id"]
            if path == "/api/admin/read":
                try:
                    store.mark_read(ident)
                    self.render(200, {"id": ident})
                except ValueError:
                    self.error(404, "Unknown reference")
                except sqlite3.Error:
                    self.error(503, "Temporarily unavailable")
                return
            for key, maximum in (("name", 120), ("email", 254), ("message", 2000)):
                value = data.get(key)
                if not isinstance(value, str) or not value.strip() or len(value.encode("utf-16-le", errors="surrogatepass")) // 2 > maximum:
                    self.error(400, "Invalid field")
                    return
                data[key] = value.strip()
            product = data.get("product")
            if not EMAIL.fullmatch(data["email"]) or not isinstance(product, str) or product not in products | {""}:
                self.error(400, "Invalid email or product")
                return
            try:
                receipt = store.save_inquiry({
                    "site_id": store.site_id,
                    "inquiry_id": ident,
                    "name": data["name"],
                    "email": data["email"],
                    "message": data["message"],
                    "product_id": product or None,
                }, rc=True)
                self.render(200 if receipt["duplicate"] else 201, {"id": ident})
            except InquiryConflict:
                self.error(409, "Reference already used")
            except (sqlite3.Error, UnicodeError):
                self.error(503, "Temporarily unavailable")
            except ValueError:
                self.error(400, "Invalid field")

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    token = os.environ.get("GROWX_ADMIN_TOKEN", "")
    port = int(os.environ.get("GROWX_ADMIN_PORT", "8765"))
    server = make_rc_server(Store(ROOT / "rc.local.sqlite", FIXTURE), token, port)
    print(f"RC API listening locally: http://127.0.0.1:{server.server_address[1]}")
    server.serve_forever()
