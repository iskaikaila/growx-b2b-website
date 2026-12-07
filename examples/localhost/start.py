"""Launch the GrowX 独立站 desktop demo on loopback with a private local database."""
from http.cookies import SimpleCookie, CookieError
import mimetypes
import secrets
import re
import sqlite3
import uuid
from workspace import Workspace, Conflict
import argparse
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from jsonschema import ValidationError

from build_site import build_site
import webbrowser
from urllib.parse import urlsplit, parse_qs

from rc_server import ROOT, FIXTURE, Store, make_rc_server

def local_site(database, port, blueprint=FIXTURE, site=None):
    token = secrets.token_urlsafe(32)
    ticket = secrets.token_urlsafe(32)
    store = Store(database, blueprint)
    server = make_rc_server(store, token, port)
    port = server.server_port
    host = f"127.0.0.1:{port}"
    site = site or ROOT / "site"
    cookie_name = f"growx_local_{port}"
    assets = {}
    for asset in site.rglob("*"):
        if asset.is_file():
            route = "/" + asset.relative_to(site).as_posix()
            if route.endswith("/index.html"):
                route = route[:-len("index.html")]
            assets[route] = asset
    # Use the current admin UI even when opening an older branded site bundle.
    for asset in ("studio.css", "studio.js", "admin.js"):
        assets["/"+asset] = ROOT / "site" / asset
    studio = Workspace(store, assets)
    class LocalUI(server.RequestHandlerClass):
        def authenticated(self):
            cookie = SimpleCookie()
            try:
                cookie.load(self.headers.get("Cookie", ""))
            except CookieError:
                return False
            value = cookie.get(cookie_name)
            return bool(value and secrets.compare_digest(value.value.encode(), token.encode()))

        def redirect(self, path, cookie=False):
            self.send_response(303)
            self.send_header("Location", path)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            if cookie:
                self.send_header("Set-Cookie", f"{cookie_name}={token}; Path=/; HttpOnly; SameSite=Strict")
            self.end_headers()

        def do_GET(self):
            if self.headers.get("Host") == f"localhost:{port}":
                return self.redirect(f"http://{host}{self.path}")
            if self.headers.get("Host") != host:
                return self.error(403, "Invalid host")
            request = urlsplit(self.path)
            path = request.path
            if path == "/local-login":
                keys = parse_qs(request.query).get("key", [])
                if len(keys) != 1 or not secrets.compare_digest(keys[0].encode(), ticket.encode()):
                    return self.error(403, "Invalid local sign-in")
                return self.redirect("/admin/", cookie=True)
            if path == "/api/admin/studio":
                if not self.authorized(path):
                    return
                try:
                    days = int(parse_qs(request.query).get("days", ["30"])[0])
                    if days not in (1, 7, 30, 90):
                        raise ValueError()
                    return self.render(200, studio.view(days))
                except ValueError:
                    return self.error(400, "周期无效")
            preview = path.startswith("/__preview/")
            buyer_path = path[len("/__preview"):] if preview else path
            if preview and not self.authenticated():
                return self.error(403, "请先登录后台")
            if buyer_path in studio.by_route:
                page = studio.by_route[buyer_path]
                html = studio.render(page, studio.snapshot(preview))
                if preview:
                    html = re.sub(r'href="(/[^"]*)"', lambda m: 'href="/__preview'+m[1]+'"' if urlsplit(m[1]).path in studio.by_route else m[0], html)
                    html = html.replace('<script src="/inquiry.js" defer></script>', '')
                    html = html.replace('<form id="inquiry">', '<form id="inquiry" onsubmit="return false"><fieldset disabled>').replace('</form>', '</fieldset></form>')
                    html = html.replace('<main', '<aside style="padding:8px;text-align:center;background:#fff0c7;color:#513600">草稿预览 · 仅商家可见</aside><main', 1)
                else:
                    with store.connection() as c:
                        c.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",(store.site_id,str(uuid.uuid4()),"page_view",studio.now(),page,None))
                return self.html(html)
            if path == "/sitemap.xml":
                urls = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
                for public_route in sorted(r for r in assets if r.endswith("/") and r != "/admin/"):
                    ET.SubElement(ET.SubElement(urls, "url"), "loc").text = f"http://{host}{public_route}"
                body = ET.tostring(urls, encoding="utf-8", xml_declaration=True)
                self.send_response(200)
                self.send_header("Content-Type", "application/xml; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path.startswith("/api/"):
                return super().do_GET()
            if path in ("/admin", "/admin/") and not self.authenticated():
                return self.error(403, "Open the local sign-in link printed by start.py")
            if path == "/admin/":
                html = (ROOT / "site/admin/index.html").read_text(encoding="utf-8")
                catalog = json.dumps({p["product_id"]: p["name"] for p in blueprint["products"]}).replace("<", r"\u003c")
                return self.html(html.replace("<!-- merchant catalog -->", '<script type="application/json" id="catalog">'+catalog+'</script>'))
            if path not in assets:
                if path + "/" in assets:
                    return self.redirect(path + "/")
                return self.error(404, "Not found")
            body = assets[path].read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", (mimetypes.guess_type(path)[0] or "text/html") + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(body)

        def html(self, html):
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if self.headers.get("Host") != host:
                return self.error(403, "Invalid host")
            path = urlsplit(self.path).path
            if path.startswith("/api/admin/studio/"):
                if not self.authorized(path):
                    return
                if self.headers.get("Origin") != "http://"+host or self.headers.get_content_type() != "application/json":
                    return self.error(403, "请求来源或格式无效")
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 150000:
                        return self.error(413, "请求长度无效")
                    data = json.loads(self.rfile.read(length))
                    if not isinstance(data, dict):
                        raise ValueError("请求格式无效")
                    return self.render(200, studio.edit(path.rsplit("/",1)[-1],data))
                except Conflict as err:
                    return self.error(409,str(err))
                except (TypeError, ValueError) as err:
                    return self.error(400,str(err))
                except sqlite3.Error:
                    return self.error(503,"数据库暂时不可用")
            return super().do_POST()
    server.RequestHandlerClass = LocalUI
    return server, f"http://{host}/local-login?key={ticket}"

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="GrowX 独立站本地建站与预览")
    parser.add_argument("port", nargs="?", type=int, default=8765)
    parser.add_argument("--merchant", type=Path, help="企业与产品资料 JSON")
    parser.add_argument("--build-only", action="store_true", help="只生成蓝图和页面")
    parser.add_argument("--output", type=Path, default=ROOT / "local-builds",
                        help="生成站点和商家询盘数据库的存放目录")
    parser.add_argument("--no-browser", action="store_true", help="只打印本机链接")
    args = parser.parse_args()
    try:
        if args.merchant:
            intake = json.loads(args.merchant.read_text(encoding="utf-8"))
        else:
            intake = {key: FIXTURE[key] for key in ("site_id", "company", "products")}
        blueprint, revision, database = build_site(intake, args.output, args.merchant.parent if args.merchant else ROOT)
    except (OSError, ValueError, ValidationError) as exc:
        parser.exit(2, f"建站资料或输出有误：{exc}\n")
    print(f"已生成 {len(blueprint['pages'])} 页，蓝图与站点：{revision}", flush=True)
    if args.build_only:
        raise SystemExit(0)
    if not args.merchant:
        database = ROOT / "growx-local.sqlite"  # Preserve inquiries from the original desktop demo.
    server, login = local_site(database, args.port, blueprint, revision / "site")
    print("商家后台本机登录链接（仅供商家使用）：", flush=True)
    print(login, flush=True)
    print(f"买家前台 http://127.0.0.1:{server.server_port}/   结束服务按 Ctrl+C", flush=True)
    if not args.no_browser:
        webbrowser.open(login)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
