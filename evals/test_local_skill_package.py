"""Exercise the same standalone ZIP delivered to a new agent."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


class LocalSkillPackageTests(unittest.TestCase):
    def test_packaged_runtime_builds_without_a_checkout(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            package = work / "local.zip"
            subprocess.run(
                [sys.executable, str(ROOT / "tools/package_local_skill.py"), str(package)],
                cwd=work, check=True, capture_output=True,
            )
            self.assertEqual(package.read_bytes(), (ROOT / "packages/growx-local-site.zip").read_bytes())
            with ZipFile(package) as archive:
                archive.extractall(work)
            skill = work / "growx-local-site"
            self.assertTrue((skill / "SKILL.md").is_file())
            source = ROOT / "examples/merchants/harbor-filtration.json"
            merchant = work / "merchant.json"
            merchant.write_bytes(source.read_bytes())
            output = work / "merchant builds"
            subprocess.run(
                [sys.executable, str(skill / "scripts/localhost/start.py"), "--build-only",
                 "--merchant", str(merchant), "--output", str(output)],
                cwd=work, check=True, capture_output=True,
            )
            [blueprint_file] = output.glob("*/*/blueprint.json")
            blueprint = json.loads(blueprint_file.read_text(encoding="utf-8"))
            self.assertEqual(blueprint["company"]["name"], json.loads(merchant.read_text())["company"]["name"])
            self.assertEqual([item["page_id"] for item in blueprint["navigation"]],
                             ["home", "products", "applications", "knowledge_center", "about", "contact"])
            self.assertTrue((blueprint_file.parent / "site/admin/index.html").is_file())
            self.assertFalse((skill / "scripts/localhost/local-builds").exists())
