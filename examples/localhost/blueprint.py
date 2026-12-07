"""Convert structured merchant facts into a local WebsiteBlueprint."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import re

from app import validate
from social import normalize_links



class IntakeError(ValueError):
    """An intake field is missing or conflicts with the shared protocol."""


def required_text(record, field, where):
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise IntakeError(f"{where}.{field} is required; ask the merchant rather than invent it")
    return value.strip()


def unknown_fields(record, permitted, where):
    if not isinstance(record, dict):
        raise IntakeError(f"{where} must be an object")
    unknown = set(record) - set(permitted)
    if unknown:
        raise IntakeError(f"{where} contains unsupported fields: {sorted(unknown)}")


def note_missing(missing, path):
    if path not in missing:
        missing.append(path)


def normalize_nullable(record, field, missing, relative):
    value = deepcopy(record.get(field))
    if isinstance(value, str) and not value.strip():
        value = None
    if value is None:
        note_missing(missing, relative)
    return value


def normalize_list(record, field, missing, relative):
    value = deepcopy(record.get(field))
    if value is None:
        note_missing(missing, relative)
        return []
    if not isinstance(value, list):
        raise IntakeError(f"{relative} must be an array")
    return value


def seo(title, description=None):
    # Preview only. Indexing/canonical configuration requires a confirmed deployment.
    return {
        "title": title,
        "description": description,
        "canonical_url": None,
        "indexable": False,
    }


def block(kind, text=None, **details):
    result = {"type": kind, **details}
    if text is not None:
        result["text"] = text
    return result


def page(page_id, page_type, slug, title, blocks, product_ids=(), description=None):
    return {
        "page_id": page_id,
        "type": page_type,
        "slug": slug,
        "title": title,
        "description": description,
        "content_blocks": blocks,
        "product_ids": list(product_ids),
        "seo": seo(title, description),
    }


def product_slug(product_id):
    # Include a deterministic hash to avoid slug collisions after normalization.
    base = re.sub(r"[^a-z0-9]+", "-", product_id.lower()).strip("-")[:60] or "product"
    digest = hashlib.sha256(product_id.encode()).hexdigest()[:12]
    return f"{base}-{digest}"


def build_blueprint(raw):
    # Every business claim in the generated page comes from a supplied field.
    # Unknown facts remain null/empty and are tracked separately.
    unknown_fields(raw, {"site_id", "company", "products", "assets"}, "intake")
    site_id = required_text(raw, "site_id", "intake")
    c = raw.get("company")
    c_fields = {"social_links", "company_id", "name", "industry", "business_type", "contact",
                "capabilities", "certifications", "source_refs", "missing_fields"}
    unknown_fields(c, c_fields, "company")
    company_id = required_text(c, "company_id", "company")
    name = required_text(c, "name", "company")
    c_missing = normalize_list(c, "missing_fields", [], "company.missing_fields")
    company = {"company_id": company_id, "name": name}
    if "social_links" in c:
        company["social_links"] = normalize_links(c["social_links"])
    for key in ("industry", "business_type", "contact"):
        company[key] = normalize_nullable(c, key, c_missing, key)
    for key in ("capabilities", "certifications", "source_refs"):
        company[key] = normalize_list(c, key, c_missing, key)
    if not all(isinstance(v, str) and v.strip() for v in c_missing):
        raise IntakeError("company.missing_fields must contain nonempty strings")
    c_missing = list(dict.fromkeys(c_missing))
    company["missing_fields"] = c_missing
    missing = [f"company.{field}" for field in c_missing]
    products = []
    p_fields = {"product_id", "company_id", "name", "category", "description",
                "specs", "images", "applications", "source_refs"}
    raw_products = raw.get("products")
    if raw_products is None:
        raw_products = []
        note_missing(missing, "products")
    if not isinstance(raw_products, list):
        raise IntakeError("products must be an array")
    if not raw_products:
        raise IntakeError("products: supply at least one product with a name and product_id")
    ids = set()
    for i, p in enumerate(raw_products):
        base = f"products[{i}]"
        unknown_fields(p, p_fields, base)
        product_id = required_text(p, "product_id", base)
        if product_id in ids:
            raise IntakeError(f"duplicate product_id: {product_id}")
        ids.add(product_id)
        if p.get("company_id", company_id) != company_id:
            raise IntakeError(f"{base}.company_id does not match company")
        product = {
            "product_id": product_id,
            "company_id": company_id,
            "name": required_text(p, "name", base),
        }
        for key in ("category", "description"):
            product[key] = normalize_nullable(p, key, missing, f"{base}.{key}")
        specs = deepcopy(p.get("specs"))
        if specs is None:
            specs = {}
            note_missing(missing, f"{base}.specs")
        if not isinstance(specs, dict):
            raise IntakeError(f"{base}.specs must be an object")
        for key, val in specs.items():
            if val is None or (isinstance(val, str) and not val.strip()):
                specs[key] = None
                note_missing(missing, f"{base}.specs.{key}")
        product["specs"] = specs
        for key in ("images", "applications", "source_refs"):
            product[key] = normalize_list(p, key, missing, f"{base}.{key}")
        products.append(product)
    product_ids = [p["product_id"] for p in products]

    # Assemble basic B2B website sections from only merchant facts.
    home_blocks = [block("heading", name)]
    if company["industry"]:
        home_blocks.append(block("text", company["industry"]))
    home_blocks.append(block("product_list", product_ids=product_ids))
    home_blocks.append(block("link", "Contact us", page_id="contact"))
    pages = [page("home", "home", "/", name, home_blocks, product_ids)]
    pages.append(page("products", "products", "/products", f"Products | {name}",
                      [block("heading", "Products"), block("product_list", product_ids=product_ids)],
                      product_ids))
    for product in products:
        pid = product["product_id"]
        blocks = [block("heading", product["name"])]
        if product["description"]:
            blocks.append(block("text", product["description"]))
        known_specs = {k: v for k, v in product["specs"].items() if v is not None}
        if known_specs:
            blocks.append(block("specifications", specs=known_specs))
        if product["applications"]:
            blocks.append(block("list", items=product["applications"]))
        blocks.append(block("link", "Contact us", page_id="contact"))
        pages.append(page(f"product:{pid}", "product_detail",
                          f"/products/{product_slug(pid)}", f"{product['name']} | {name}",
                          blocks, [pid], product["description"]))
    for page_id, label, slug in (
        ("applications", "Applications", "/applications"),
        ("knowledge_center", "Knowledge Center", "/knowledge-center"),
    ):
        pages.append(page(page_id, "other", slug, f"{label} | {name}", [block("heading", label)]))
    about_blocks = [block("heading", name)]
    if company["business_type"]:
        about_blocks.append(block("text", company["business_type"]))
    if company["capabilities"]:
        about_blocks.append(block("list", items=company["capabilities"]))
    if company["certifications"]:
        about_blocks.append(block("list", items=company["certifications"]))
    pages.append(page("about", "about", "/about", f"About | {name}", about_blocks))
    pages.append(page("contact", "contact", "/contact", f"Contact | {name}",
                      [block("heading", "Contact us"), block("inquiry_form")]))
    descriptions = {
        "home": f"Explore {name} and its {company['industry'] or 'product'} catalog.",
        "products": f"Browse products and available specifications from {name}.",
        "applications": f"Applications | {name}",
        "knowledge_center": f"Knowledge Center | {name}",
        "about": f"Company profile and business information for {name}.",
        "contact": f"Send a product or general inquiry to {name}.",
    }
    for entry in pages:
        if entry["type"] == "product_detail":
            entry["seo"]["description"] = entry["description"] or f"Product information and inquiry options for {entry['title']}."
        else:
            entry["seo"]["description"] = descriptions[entry["page_id"]]
    navigation = [
        {"label": "Home", "page_id": "home"},
        {"label": "Products", "page_id": "products"},
        {"label": "Applications", "page_id": "applications"},
        {"label": "Knowledge Center", "page_id": "knowledge_center"},
        {"label": "About Us", "page_id": "about"},
        {"label": "Contact", "page_id": "contact"},
    ]
    # The optional asset manifest contains references only; no fetching or publishing.
    assets = normalize_list(raw, "assets", [], "assets")
    blueprint = {
        "schema_version": "0.1",
        "site_id": site_id,
        "company": company,
        "products": products,
        "navigation": navigation,
        "pages": pages,
        "seo": seo(name),
        "assets": assets,
        "missing_fields": missing,
    }
    validate(blueprint, "WebsiteBlueprint")
    # Schema v0.1 does not cover uniqueness or references; check our own outputs.
    page_ids = [p["page_id"] for p in pages]
    slugs = [p["slug"] for p in pages]
    if len(set(page_ids)) != len(page_ids) or len(set(slugs)) != len(slugs):
        raise IntakeError("duplicate page IDs or slugs")
    assert all(item["page_id"] in page_ids for item in navigation)
    assert all(pid in ids for p in pages for pid in p["product_ids"])
    return blueprint
