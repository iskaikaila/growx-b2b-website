import copy
import json
from pathlib import Path
import unittest
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "shared/contracts/v0.1.schema.json").read_text())
FIXTURE = json.loads((ROOT / "examples/blueprint.synthetic.json").read_text())
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())

class ContractTests(unittest.TestCase):
    def test_schema(self):
        Draft202012Validator.check_schema(SCHEMA)

    def test_fixture(self):
        VALIDATOR.validate(FIXTURE)

    def test_missing_id(self):
        data = copy.deepcopy(FIXTURE)
        del data["site_id"]
        self.assertFalse(VALIDATOR.is_valid(data))

    def test_wrong_version(self):
        data = copy.deepcopy(FIXTURE)
        data["schema_version"] = "2"
        self.assertFalse(VALIDATOR.is_valid(data))

if __name__ == "__main__":
    unittest.main()
