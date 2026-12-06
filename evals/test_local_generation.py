"""Local merchant build acceptance. Run with python -m unittest discover -s evals."""
import base64
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples/localhost"))
from app import FIXTURE
from build_site import build_site
from blueprint import IntakeError

MERCHANT = ROOT / "examples/merchants/harbor-filtration.json"


class LocalGenerationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.intake = json.loads(MERCHANT.read_text(encoding="utf-8"))

    def build(self, intake):
        return build_site(intake, self.root / "output", self.root)

    def test_two_merchants_and_rebuild(self):
        source = deepcopy(self.intake)
        blueprint, v1, db = self.build(source)
        self.assertEqual(source, self.intake)
        self.assertEqual(self.build(source)[1], v1)
        self.assertIn("products[0].specs.lead_time", blueprint["missing_fields"])
        self.assertEqual(blueprint["products"][0]["source_refs"], ["Synthetic catalog row HF-B25"])
        first = {k: FIXTURE[k] for k in ("company", "products", "site_id")}
        self.assertNotEqual(self.build(first)[2], db)
        detail = next(p for p in blueprint["pages"] if p["page_id"] == "product:HF-B25")
        path = Path("site") / detail["slug"].strip("/") / "index.html"
        self.assertIn("25 µm", (v1 / path).read_text(encoding="utf-8"))
        source["products"][0]["specs"]["filtration_rating"] = "50 µm"
        source["products"].pop()
        _, v2, db2 = self.build(source)
        self.assertEqual(db, db2)
        self.assertNotEqual(v1, v2)
        self.assertIn("50 µm", (v2 / path).read_text(encoding="utf-8"))
        self.assertNotIn("HF-S10", (v2 / "site/contact/index.html").read_text(encoding="utf-8"))
        self.assertEqual(len(list((v2 / "site/products").glob("*/index.html"))), 1)

    def test_required_input(self):
        for field, bad in (("products", []), ("company", {"company_id": "missing-name"})):
            with self.subTest(field=field), self.assertRaises(IntakeError):
                self.build(dict(self.intake, **{field: bad}))
        self.intake["products"].append(self.intake["products"][0])
        with self.assertRaisesRegex(IntakeError, "duplicate product_id"):
            self.build(self.intake)

    def test_image_alt_escaping_and_structured_data(self):
        image = self.root / "sample.png"
        image.write_bytes(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aR1kAAAAASUVORK5CYII="))
        self.intake["assets"] = [{"asset_id": "filter", "uri":"sample.png", "alt":"Housing & seal"}]
        self.intake["products"][0]["images"] = ["filter"]
        self.intake["products"][0]["name"] = "Model <A> & B"
        bp, rev, _ = self.build(self.intake)
        detail = next(p for p in bp["pages"] if p["page_id"] == "product:HF-B25")
        html = (rev / "site" / detail["slug"].strip("/") / "index.html").read_text(encoding="utf-8")
        self.assertIn('alt="Housing &amp; seal"', html)
        self.assertIn('Model &lt;A&gt; &amp; B', html)
        self.assertIn('application/ld+json', html)
        self.assertEqual(next((rev / "site/images").iterdir()).read_bytes(), image.read_bytes())


if __name__ == "__main__":
    unittest.main()
