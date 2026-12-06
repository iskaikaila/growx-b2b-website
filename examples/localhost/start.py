"""Launch the GrowX 独立站 desktop demo on loopback with a private local database."""
from http.cookies import SimpleCookie, CookieError
import mimetypes
import secrets
import sys
import webbrowser
from urllib.parse import urlsplit, parse_qs

from rc_server import ROOT, FIXTURE, Store, make_rc_server

def local_site(database, port):
    token = secrets.token_urlsafe(32)
    ticket = secrets.token_urlsafe(32)
    server = make_rc_server(Store(database, FIXTURE), token, port)
    port = server.server_port
    host = f"127.0.0.1:{port}"
    site = ROOT / "site"
    assets = {}
    for asset in site.rglob("*"):
        if asset.is_file():
            route = "/" + asset.relative_to(site).as_posix()
            if route.endswith("/index.html"):
                route = route[:-len("index.html")]
            assets[route] = asset
    class LocalUI(server.RequestHandlerClass):
        def authenticated(self):
            cookie = SimpleCookie()
            try:
                cookie.load(self.headers.get("Cookie", ""))
            except CookieError:
                return False
            value = cookie.get("growx_local")
            return bool(value and secrets.compare_digest(value.value.encode(), token.encode()))

        def redirect(self, path, cookie=False):
            self.send_response(303)
            self.send_header("Location", path)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            if cookie:
                self.send_header("Set-Cookie", f"growx_local={token}; Path=/; HttpOnly; SameSite=Strict")
            self.end_headers()

        def do_GET(self):
            if self.headers.get("Host") == f"localhost:{port}":
                return self.redirect(f"http://{host}/admin/")
            if self.headers.get("Host") != host:
                return self.error(403, "Invalid host")
            request = urlsplit(self.path)
            path = request.path
            if path == "/local-login":
                keys = parse_qs(request.query).get("key", [])
                if len(keys) != 1 or not secrets.compare_digest(keys[0].encode(), ticket.encode()):
                    return self.error(403, "Invalid local sign-in")
                return self.redirect("/admin/", cookie=True)
            if path.startswith("/api/"):
                return super().do_GET()
            if path in ("/admin", "/admin/") and not self.authenticated():
                return self.error(403, "Open the local sign-in link printed by start.py")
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

        def do_POST(self):
            if self.headers.get("Host") != host:
                return self.error(403, "Invalid host")
            return super().do_POST()
    server.RequestHandlerClass = LocalUI
    return server, f"http://{host}/local-login?key={ticket}"

if __name__ == "__main__":
    server, login = local_site(ROOT / "growx-local.sqlite", int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
    print("商家后台会自动打开。如果没有打开，请在本机浏览器打开下面的本地登录链接。", flush=True)
    print(login, flush=True)
    print(f"买家前台 http://127.0.0.1:{server.server_port}/   结束服务按 Ctrl+C", flush=True)
    webbrowser.open(login)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
