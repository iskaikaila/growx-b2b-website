"""Browser acceptance against a disposable localhost server and SQLite database."""
import json
import os
from contextlib import contextmanager
from pathlib import Path
import sys
import tempfile
import threading
from urllib.parse import urlsplit
from xml.etree import ElementTree

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples/localhost"))
from build_site import build_site
from start import local_site


@contextmanager
def preview(intake, workspace):
    bp, rev, db = build_site(intake, workspace, workspace)
    srv, login = local_site(db, 0, bp, rev / "site")
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{srv.server_port}", login, bp
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join()


def run():
    intake = json.loads((ROOT / "examples/merchants/harbor-filtration.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        buyer = browser.new_page()
        admin = browser.new_page()
        workspace = Path(temp)
        with preview(intake, workspace) as (origin, login, bp):
            urls = set()
            for entry in bp["pages"]:
                path = entry["slug"].rstrip("/") + "/"
                response = buyer.goto(origin + path)
                assert response.status == 200
                assert buyer.title() == entry["seo"]["title"]
                expect(buyer.locator('meta[name="description"]')).to_have_attribute("content", entry["seo"]["description"])
                expect(buyer.locator("h1")).to_have_count(1)
                expect(buyer.locator('meta[name="robots"]')).to_have_attribute("content", "noindex,nofollow")
                urls.add(origin + path)
            nav = buyer.get_by_role("navigation", name="Main navigation")
            labels = ["Home", "Products", "Applications", "Knowledge Center", "About Us", "Contact"]
            expect(nav.get_by_role("link")).to_have_text(labels)
            for label, path in (("Applications", "/applications/"), ("Knowledge Center", "/knowledge-center/")):
                nav.get_by_role("link", name=label, exact=True).click()
                expect(buyer).to_have_url(origin + path)
                expect(buyer.locator("main")).to_have_text(label)
                expect(buyer.get_by_role("heading", name=label, level=1)).to_be_visible()
            nav.get_by_role("link", name="Home", exact=True).click()
            expect(buyer).to_have_url(origin + "/")
            xml = ElementTree.fromstring(buyer.request.get(origin + "/sitemap.xml").body())
            assert {n.text for n in xml.findall(".//{*}loc")} == urls
            assert "Disallow: /" in buyer.request.get(origin + "/robots.txt").text()
            buyer.goto(origin + "/products/")
            buyer.get_by_role("link", name="Bag Filter Insert").click()
            expect(buyer.get_by_text("25 µm", exact=True)).to_be_visible()
            product_path = urlsplit(buyer.url).path
            buyer.get_by_role("link", name="Contact us").click()
            expect(buyer.get_by_label("Product")).to_have_value("HF-B25")
            buyer.get_by_label("Name", exact=True).fill("Local Test Buyer")
            buyer.get_by_label("Email", exact=True).fill("buyer@example.invalid")
            message = "Please quote 40 replacement inserts."
            buyer.get_by_label("Message").fill(message)
            buyer.get_by_role("button", name="Send inquiry").click()
            receipt = buyer.locator("#feedback")
            expect(receipt).to_contain_text("Inquiry received. Reference:")
            ref = receipt.inner_text().split("Reference: ")[1]
            assert buyer.request.get(origin + "/api/admin/inquiries").status == 403
            admin.goto(login)
            card = admin.locator("article").filter(has_text=ref)
            expect(card).to_contain_text("Bag Filter Insert (HF-B25)")
            expect(card).to_contain_text(message)
            card.get_by_role("button", name="标记已读").click()
            expect(card.get_by_text("已读", exact=True)).to_be_visible()
        intake["products"][0]["specs"]["filtration_rating"] = "50 µm"
        with preview(intake, workspace) as (origin, login, _):
            buyer.goto(origin + product_path)
            expect(buyer.get_by_text("50 µm", exact=True)).to_be_visible()
            expect(buyer.get_by_text("25 µm", exact=True)).to_have_count(0)
            buyer.get_by_role("link", name="Contact us").click()
            expect(buyer.get_by_label("Product")).to_have_value("HF-B25")
            admin.goto(login)
            admin.reload()
            card = admin.locator("article").filter(has_text=ref)
            expect(card.get_by_text("已读", exact=True)).to_be_visible()
            expect(card).to_contain_text(message)
            expect(admin.locator("article")).to_have_count(1)
            buyer.get_by_label("Name", exact=True).fill("Second Test Buyer")
            buyer.get_by_label("Email", exact=True).fill("second@example.invalid")
            buyer.get_by_label("Message").fill("Please quote the 50 µm specification.")
            buyer.get_by_role("button", name="Send inquiry").click()
            expect(buyer.locator("#feedback")).to_contain_text("Inquiry received. Reference:")
            new_ref = buyer.locator("#feedback").inner_text().split("Reference: ")[1]
            assert new_ref != ref
            admin.reload()
            new_card = admin.locator("article").filter(has_text=new_ref)
            expect(new_card).to_contain_text("Bag Filter Insert (HF-B25)")
            expect(new_card).to_contain_text("Please quote the 50 µm specification.")
            expect(admin.locator("article")).to_have_count(2)
        browser.close()
    print("PASS: six navigation links, both empty sections clickable, local SEO, product inquiry, matching receipt, 25 to 50 µm rebuild, retained read status.")


if __name__ == "__main__":
    run()
