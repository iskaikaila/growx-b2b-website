# Merchant intake format

Input has four top-level keys: `site_id`, `company`, `products`, and optional `assets`. Do not add evidence objects or comments inside the JSON. Record evidence in source_refs strings. The builder rejects unknown enterprise/product fields.

| Object | Fields |
| --- | --- |
| Site | site_id: stable nonempty string. products: at least one product. |
| Company | company_id, name: required strings. industry, business_type: optional strings. contact: object with string values, e.g. email and phone, or null. capabilities, certifications, source_refs, missing_fields: optional string arrays. |
| Product | product_id, name: required strings. Use the printed model code as ID when available and include it in the display name. Without a printed code, assign a stable internal ID without presenting it as a manufacturer model. category, description: optional English strings. specs: named values, strings with original units or numeric values or null. images, applications, source_refs: optional string arrays. |
| Assets | Optional array of asset_id, uri (relative file path) and alt. Product images may reference asset_id or a relative image path. Supported formats: PNG, JPEG, GIF and WebP. |

Example row structure only. Replace every value with actual brochure facts. Omit optional unknown values or use null for scalars and empty arrays for lists.

    {
      "site_id": "supplier-site",
      "company": {
        "company_id": "supplier",
        "name": "<printed name>",
        "source_refs": ["<filename>, p. 1"]
      },
      "products": [{
        "product_id": "<model>",
        "name": "<English product name and model>",
        "specs": {"<parameter>": "<value and unit>"},
        "source_refs": ["<filename>, p. 2, model row"]
      }]
    }

Only use product-level applications for documented uses of that model. Keep Applications and Knowledge Center accessible and empty in this local edition. Do not turn typical uses into customer stories.

For confirmed merchant accounts, supply optional `company.social_links` with HTTPS URLs keyed by `linkedin`, `facebook`, `youtube`, or `whatsapp`. Only use links provided or confirmed by the merchant. Omit unknown accounts and ask about ambiguous ownership. Profiles appear in the footer and on Contact; WhatsApp appears beside the inquiry form.
