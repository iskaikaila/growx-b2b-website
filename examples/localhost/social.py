"""Confirmed merchant profiles shared by static pages and versioned studio renders."""
from html import escape
import re
from urllib.parse import parse_qs, urlsplit

PLATFORMS = {
    "linkedin": ("LinkedIn", ("linkedin.com", "www.linkedin.com"), "in"),
    "facebook": ("Facebook", ("facebook.com", "www.facebook.com"), "f"),
    "youtube": ("YouTube", ("youtube.com", "www.youtube.com"), "▶"),
    "whatsapp": ("WhatsApp", ("wa.me", "api.whatsapp.com", "web.whatsapp.com"), "☎"),
}


def normalize_links(values):
    if not isinstance(values, dict) or set(values) - PLATFORMS.keys():
        raise ValueError("社媒链接须按支持的平台填写")
    links = {}
    for key, (name, hosts, _) in PLATFORMS.items():
        url = values.get(key, "")
        if not isinstance(url, str):
            raise ValueError(f"请为 {name} 填写网址")
        url = url.strip()
        if not url:
            continue
        parts = urlsplit(url)
        if (len(url) > 2048 or any(c.isspace() or ord(c) < 32 or c == chr(92) for c in url)
                or parts.scheme != "https" or parts.netloc.lower() not in hosts
                or not parts.path.strip("/")):
            raise ValueError(f"请使用 {name} 的官方 HTTPS 账号链接")
        if key == "whatsapp":
            phone = ""
            if parts.hostname == "wa.me":
                phone = parts.path.strip("/")
            elif parts.path.rstrip("/") == "/send":
                phone = parse_qs(parts.query).get("phone", [""])[0]
            if not re.fullmatch(r"[1-9][0-9]{5,14}", phone) and not (
                parts.hostname == "wa.me" and re.fullmatch(r"/message/[A-Za-z0-9]+/?", parts.path)
            ):
                raise ValueError("请填写带国际号码或商家消息代码的 WhatsApp 联系链接")
        links[key] = url
    return links


def platform_link(key, url):
    name, _, mark = PLATFORMS[key]
    return (f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'<span aria-hidden="true">{mark}</span> {name}</a>')


def render_social(html, page, values):
    links = normalize_links(values)
    profiles = " · ".join(platform_link(k, url) for k, url in links.items() if k != "whatsapp")
    follow = f'<div class="social-profiles"><strong>Follow us</strong> {profiles}</div>' if profiles else ""
    contact = follow
    if "whatsapp" in links:
        contact = '<p>Message us on ' + platform_link("whatsapp", links["whatsapp"]) + '</p>' + contact
    # Replace regions in newly generated pages; older storefronts have only the HTML anchors.
    def region(source, name, content, anchor):
        start, end = f"<!--social-{name}-->", f"<!--/social-{name}-->"
        block = start + content + end
        left, found, rest = source.partition(start)
        if found and end in rest:
            return left + block + rest.partition(end)[2]
        return source.replace(anchor, block + anchor, 1)
    html = region(html, "footer", follow, "</footer>")
    if page == "contact":
        html = region(html, "contact", contact, "<form")
    return html
