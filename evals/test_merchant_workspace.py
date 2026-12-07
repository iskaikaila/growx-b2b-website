"""Protect the draft/public boundary, shared specification references and local history."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples/localhost"))
from app import Store
from build_site import build_site
from workspace import Workspace, Conflict


class MerchantStudioTests(unittest.TestCase):
    def test_stale_edits_preview_public_restore_and_restart(self):
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d)
            intake = json.loads((ROOT / "examples/merchants/harbor-filtration.json").read_text())
            bp, rev, db = build_site(intake, directory, directory)
            files = {p["slug"].rstrip("/")+"/":rev/"site"/p["slug"].strip("/")/"index.html" for p in bp["pages"]}
            studio = Workspace(Store(db,bp),files)
            key = "product:HF-B25"
            studio.edit("save",dict(seq=0,kind="product",product="HF-B25",specs={"filtration_rating":"31 µm"}))
            with self.assertRaises(Conflict):
                studio.edit("publish",dict(seq=0))
            for page in ("home","products",key):
                self.assertIn("31 µm",studio.render(page,studio.snapshot(True)))
                self.assertNotIn("31 µm",studio.render(page,studio.snapshot(False)))
            studio.edit("publish",dict(seq=1))
            reopened = Workspace(Store(db,bp),files)
            self.assertIn("31 µm",reopened.render(key,reopened.snapshot(False)))
            reopened.edit("restore",dict(seq=2,version=1))
            self.assertIn("25 µm",reopened.render(key,reopened.snapshot(False)))
            self.assertEqual(reopened.view(30)["version"],3)
