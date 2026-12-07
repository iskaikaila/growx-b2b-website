---
name: growx-local-site
description: Build and run an English B2B supplier website and local inquiry inbox from a merchant's product brochure, PDF catalog, or product sheet. Use when asked to turn product materials into a local GrowX site, preview its catalog, or check that a buyer inquiry reaches the merchant.
---

# GrowX local site

Run the following on the machine hosting the preview. Use the delivered skill and the merchant's source material. Do the extraction, data preparation and launch yourself; the merchant need only supply the brochure. Buyer and merchant access work on the same machine while the server runs. The inbox uses SQLite.

## 1. Read the brochure

Read the actual pages and tables using your document reader, or extract a searchable PDF with `pdftotext -layout`. Check page images/OCR if the text is missing or columns are ambiguous. Create a writable project directory outside the installed skill for merchant data and generated files. Keep the original source available for checks.

Identify the supplier, representative products, printed model codes, and specifications. Preserve units, decimal points and ranges. Write the buyer-facing text in English, retain brand names and product codes exactly, and cite the original filename and page for each product. If two sources disagree about a field, omit that value and record both references. Ask only if the supplier or all representative products are unidentifiable. An unprovided contact, logo, case study, article, certification, price, lead time or MOQ may be left empty.

## 2. Prepare merchant.json

Write the UTF-8 intake file in the merchant's project. For field names, types and an example of a product row, read [the intake format](references/intake.md). On rebuild, reuse the existing site, company and product IDs. Put any authorized product image files beside the intake or in a subdirectory, with relative paths. Do not introduce example products or guessed specifications.

Before building, apply the [storefront design and visual acceptance rules](references/storefront.md) to the representative model, home scene, layout and mobile presentation.

## 3. Build and serve

The unpacked package contains `scripts/localhost/start.py` and `scripts/localhost/requirements.txt`. In a source checkout the same files live under `examples/localhost/` at repository root; use that path instead. Use Python 3.9+ with the dependencies listed in requirements.txt. If jsonschema is missing, create a virtual environment in the merchant's project and install the requirements using that environment's Python. A first-time install may need package-index access.

Run the following with actual absolute paths (quote paths containing spaces). Use a managed background process or persistent terminal. Choose port 0 for an available loopback port.

    python "/path/to/skill/scripts/localhost/start.py" 0 --merchant "/project/merchant.json" --output "/project/builds" --no-browser

The launcher prints the version directory, the buyer URL and a private local merchant login link. Use the URLs it actually prints. Keep the login link private and out of public pages, shared reports and version control. To generate files only, add `--build-only`; this mode does not start the inbox. The version directory contains `blueprint.json`, `audit.json` and the buyer site. The merchant database is shared across that merchant's revisions under the chosen output directory. Rerun with the same input IDs and output path after edits.

## 4. Operate the six-menu local merchant studio

Open the private merchant URL printed by the launcher. Use 摘要 for current version, local traffic and inquiry totals; 网站管理 for product specifications, supplemental content, home heading, preview, apply and restore; 客户管理 for received inquiries and read state; 搜索优化 for HTML metadata checks and edits; 数据分析 for period and model/page breakdowns; 系统设置 for merchant display name and local connection status. Local traffic includes test visits. GA4, mail and public publishing require separate integrations.

Save edits as a draft, open the protected preview, and separately check the ordinary buyer URL still shows the previous value. Apply the saved draft to the local site. In a separate buyer context verify the new value and submit a model inquiry. In the merchant inbox match the returned reference, product ID and message. Reopen the same database to verify persistence. Restoring a site revision preserves inquiry history.

The bundled renderer binds displayed product specification values via workspace.spec_slot. For a custom merchant theme, bind each use of a specification (detail, cards and editorial comparisons) to the same product ID and field. Keep pages at their blueprint routes and serve the existing inquiry API. Put merchant data and the private database outside the reusable Skill.

## 5. Check the handoff

Open the running buyer site. Check the top navigation in order: Home, Products, Applications, Knowledge Center, About Us, Contact. Applications and Knowledge Center must open their own pages even with empty content. Open a model and compare its displayed specifications and units with the brochure.

When asked to verify receiving inquiries, use clearly marked synthetic buyer details. Follow the contact link from a model page, verify the selected model, submit the form and record its reference. Open the merchant login link in a separate browser context. Match the reference, selected model and buyer message in the inbox. Mark the record read and refresh to check it persists. If browser access is unavailable, use the local service to verify the record and state which UI steps remain untested.

Hand off the verified preview, the merchant's local access instructions, the build directory and any unresolved source gaps. Describe the result as a local preview. Receiving a record in the local inbox does not deliver email or publish a public website.
