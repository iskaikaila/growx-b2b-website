"""Buyer-facing storefront components built from verified merchant fields."""
from html import escape
from workspace import spec_slot


def key_specs(product):
    identity_fields = {"model", "model number", "model code", "sku", "product id"}
    return {
        key: value for key, value in product["specs"].items()
        if value is not None and key.replace("_", " ").lower() not in identity_fields
    }


def specs_table(values, limit=None, product=None):
    rows = list(values.items())[:limit]
    if not rows:
        return ""
    return "<dl>" + "".join(
        f"<dt>{escape(label.replace('_', ' '))}</dt><dd>{spec_slot(product,label,value)}</dd>"
        for label, value in rows
    ) + "</dl>"


def product_card(product, url, photos, featured=False):
    picture = ""
    if photos:
        src, alt = photos[0]
        picture = f'<img class="product-photo" src="{src}" alt="{escape(alt)}">'
    name = escape(product["name"])
    heading = "h2" if featured else "h3"
    category = escape(product["category"] or "")
    description = escape(product["description"] or "")
    card_class = "card featured" if featured else "card"
    return (
        f'<article class="{card_class}">{picture}<div class="card-body">'
        + (f'<p class="category">{category}</p>' if category else "")
        + f'<{heading}><a href="{url}">{name}</a></{heading}>'
        + (f'<p>{description}</p>' if description and not featured else "")
        + specs_table(key_specs(product), 3, product["product_id"])
        + '</div></article>'
    )


def home_hero(company, products, urls, images, scene):
    first = products[0]
    category = first["category"] if all(p["category"] == first["category"] for p in products) else None
    title = category or company["industry"] or company["name"]
    shared_description = first["description"] if all(p["description"] == first["description"] for p in products) else None
    description = company["business_type"] or shared_description or ""
    background = f'<img class="scene" src="{scene}" alt="">' if scene else ""
    return (
        f'<section class="hero">{background}<div class="hero-inner"><div class="hero-copy">'
        + f'<h1>{escape(title)}</h1>'
        + (f'<p>{escape(description)}</p>' if description else "")
        + '<div class="actions"><a class="button" href="/products/">Explore products</a>'
        + '<a class="secondary" href="/contact/">Request a quote</a></div></div>'
        + product_card(first, urls[first["product_id"]], images[first["product_id"]], featured=True)
        + '</div></section>'
    )


def supplier_section(company):
    facts = company["capabilities"] + company["certifications"]
    if not facts:
        return ""
    items = "".join(f"<li>{escape(fact)}</li>" for fact in facts)
    return f'<section><h2>Supplier capabilities</h2><ul>{items}</ul><a href="/about/">About the supplier</a></section>'
