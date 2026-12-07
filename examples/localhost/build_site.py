"""Build an immutable local preview and its blueprint from one merchant intake."""
import hashlib
import json
import tempfile
from html import escape
from pathlib import Path
from urllib.parse import urlencode

from app import ROOT, audit
from blueprint import build_blueprint
from social import render_social
from storefront import home_hero, product_card, supplier_section, specs_table


def route(page):
    return page["slug"].rstrip("/") + "/"


def json_script(data):
    # A merchant string must never terminate an HTML script element.
    return json.dumps(data, ensure_ascii=True).replace("<", r"\u003c")


def product_images(blueprint, directory):
    """Copy referenced local product photos and retain merchant-provided alt text."""
    assets = {entry["asset_id"]: entry for entry in blueprint["assets"]}
    if len(assets) != len(blueprint["assets"]):
        raise ValueError("Duplicate asset_id")
    by_uri = {entry["uri"]: entry for entry in blueprint["assets"]}
    images = {}
    files = {}

    def copy_asset(asset):
        uri = Path(asset["uri"])
        if uri.is_absolute() or "://" in str(asset["uri"]):
            raise ValueError("Product images must be local paths relative to the merchant JSON")
        path = (directory / uri).resolve()
        if not path.is_relative_to(directory.resolve()) or not path.is_file():
            raise ValueError(f"Product image is missing or outside the merchant directory: {uri}")
        data = path.read_bytes()
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            ext = "png"
        elif data.startswith(b"\xff\xd8\xff"):
            ext = "jpg"
        elif data[:6] in (b"GIF87a", b"GIF89a"):
            ext = "gif"
        elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
            ext = "webp"
        else:
            raise ValueError(f"Unsupported product image format: {uri}")
        url = "/images/" + hashlib.sha256(data).hexdigest() + "." + ext
        files["site" + url] = data
        return url

    for product in blueprint["products"]:
        gallery = []
        for ref in product["images"]:
            asset = assets.get(ref) or by_uri.get(ref) or {"uri": ref, "alt": None}
            gallery.append((copy_asset(asset), asset.get("alt") or product["name"]))
        images[product["product_id"]] = gallery
    scene_asset = assets.get("home-scene")
    scene = copy_asset(scene_asset) if scene_asset else None
    return images, files, scene


def render_page(page, blueprint, images, scene=None):
    company = blueprint["company"]
    pages = {entry["page_id"]: entry for entry in blueprint["pages"]}
    products = {entry["product_id"]: entry for entry in blueprint["products"]}

    def nav_link(item):
        active = ' aria-current="page"' if page["page_id"] == item["page_id"] else ""
        return f'<a href="{route(pages[item["page_id"]])}"{active}>{escape(item["label"])}</a>'

    urls = {pid: route(pages["product:" + pid]) for pid in products}
    is_home = page["type"] == "home"
    nav = "".join(nav_link(item) for item in blueprint["navigation"])
    structured = None
    gallery = []
    if page["type"] in ("home", "about"):
        structured = {"@type": "Organization", "name": company["name"]}
    elif page["type"] == "product_detail":
        product = products[page["product_ids"][0]]
        gallery = images[product["product_id"]]
        structured = {"@type": "Product", "name": product["name"], "sku": product["product_id"]}
        if product["description"]:
            structured["description"] = product["description"]
        if gallery:
            structured["image"] = [src for src, _ in gallery]
    schema = ""
    if structured:
        structured["@context"] = "https://schema.org"
        schema = f'<script type="application/ld+json">{json_script(structured)}</script>'
    body = []
    for block in page["content_blocks"]:
        kind = block["type"]
        if is_home and kind == "heading":
            body.append(home_hero(company, list(products.values()), urls, images, scene))
        elif is_home and kind == "text":
            continue
        elif kind == "heading":
            body.append(f'<h1>{escape(block["text"])}</h1>')
            body.extend(f'<img src="{src}" alt="{escape(alt)}">' for src, alt in gallery)
        elif kind == "text":
            body.append(f'<p>{escape(block["text"])}</p>')
        elif kind == "list":
            body.append("<ul>" + "".join(f"<li>{escape(item)}</li>" for item in block["items"]) + "</ul>")
        elif kind == "specifications":
            body.append("<h2>Specifications</h2>" + specs_table(block["specs"], product=product["product_id"]))
        elif kind == "link":
            if is_home:
                body.append(supplier_section(company))
                continue
            target = route(pages[block["page_id"]])
            if page["type"] == "product_detail" and block["page_id"] == "contact":
                target += "?" + urlencode({"product": page["product_ids"][0]})
            body.append(f'<p><a href="{escape(target)}">{escape(block["text"])}</a></p>')
        elif kind == "product_list":
            cards = [product_card(products[pid], urls[pid], images[pid]) for pid in block["product_ids"]]
            body.append('<section><h2>Product catalog</h2><div class="products">' + "".join(cards) + "</div></section>")
        elif kind == "inquiry_form":
            if company["contact"]:
                body.append(definition_list(company["contact"]))
            options = "".join(f'<option value="{escape(pid)}">{escape(p["name"])}</option>' for pid, p in products.items())
            form = (ROOT / "inquiry-form.html").read_text(encoding="utf-8")
            body.append(form.replace("<!-- product options -->", options))
        else:
            raise ValueError(f"Unsupported content block: {kind}")
    seo = page["seo"]
    html = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="robots" content="noindex,nofollow">'
        f'<title>{escape(seo["title"])}</title><meta name="description" content="{escape(seo["description"])}">'
        f'{schema}<link rel="stylesheet" href="/styles.css"></head><body class="storefront">'
        f'<header><a class="brand" href="/">{escape(company["name"])}</a><nav aria-label="Main navigation">{nav}</nav></header>'
        f'<main class="{"home" if is_home else "interior"}">{"".join(body)}</main>'
        f'<footer><a class="brand" href="/">{escape(company["name"])}</a>'
        '<div><a href="/products/">Catalog</a><a href="/contact/">Sales inquiries</a></div></footer></body></html>'
    )

    return render_social(html, page["page_id"], company.get("social_links", {}))


def definition_list(values):
    return "<dl>" + "".join(
        f"<dt>{escape(k.replace('_', ' '))}</dt><dd>{escape(str(v))}</dd>"
        for k, v in values.items() if v is not None
    ) + "</dl>"


def build_site(intake, output, input_dir):
    blueprint = build_blueprint(intake)
    images, photos, scene = product_images(blueprint, input_dir)
    key = json.dumps([blueprint["site_id"], blueprint["company"]["company_id"]], ensure_ascii=False)
    merchant_dir = output / hashlib.sha256(key.encode()).hexdigest()[:24]
    merchant_dir.mkdir(parents=True, exist_ok=True)
    files = {"blueprint.json": json.dumps(blueprint, indent=2, ensure_ascii=False) + "\n"}
    for page in blueprint["pages"]:
        files["site" + route(page) + "index.html"] = render_page(page, blueprint, images, scene)
    for rel in ("admin/index.html", "studio.css", "studio.js", "admin.js", "inquiry.js", "styles.css", "robots.txt"):
        files["site/" + rel] = (ROOT / "site" / rel).read_text(encoding="utf-8")
    names = {p["product_id"]: p["name"] for p in blueprint["products"]}
    catalog = f'<script type="application/json" id="catalog">{json_script(names)}</script>'
    files["site/admin/index.html"] = files["site/admin/index.html"].replace("<!-- merchant catalog -->", catalog)
    report = audit(blueprint)
    if report["status"] == "failed":
        raise ValueError(f"Blueprint validation failed: {report['issues']}")
    files["audit.json"] = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    # Photo paths include their content digest, so their references version the build.
    fingerprint = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:24]
    revision = merchant_dir / fingerprint
    if not revision.exists():
        with tempfile.TemporaryDirectory(dir=merchant_dir) as tmp:
            staging = Path(tmp) / "build"
            for name, content in files.items():
                dest = staging / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding="utf-8")
            for name, content in photos.items():
                dest = staging / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(content)
            try:
                staging.rename(revision)
            except OSError:
                if not revision.is_dir():
                    raise
    return blueprint, revision, merchant_dir / "inquiries.sqlite"
