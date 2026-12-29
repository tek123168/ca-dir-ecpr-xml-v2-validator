import unittest
from pathlib import Path
from validate_ecpr_v2 import validate_xml_string

ROOT = Path(__file__).resolve().parent.parent


class TestCaDirXmlV2Validator(unittest.TestCase):
    def test_sample_v2_passes(self):
        res = validate_xml_string((ROOT / "samples/sample_v2_valid.xml").read_text())
        self.assertTrue(res["valid"], res)
        self.assertEqual(res["employee_count"], 1)

    def test_sample_v1_catches_all_cutover_errors(self):
        res = validate_xml_string((ROOT / "samples/sample_v1_failing.xml").read_text())
        self.assertFalse(res["valid"])
        codes = {e["code"] for e in res["errors"]}
        self.assertIn("MISSING_OR_LEGACY_VERSION", codes)
        self.assertIn("INVALID_CONTRACTOR_PWCR", codes)
        self.assertIn("REMOVED_V1_FIELD_CONTRACTORLICENSE", codes)
        self.assertIn("REMOVED_V1_FIELD_FEIN", codes)
        self.assertIn("LEGACY_COMBINED_NAME", codes)
        self.assertIn("EMPTY_CRAFT_NAME", codes)

    def test_deductions_mismatch_flagged(self):
        xml = (ROOT / "samples/sample_v2_valid.xml").read_text().replace("295.50", "999.00")
        res = validate_xml_string(xml)
        self.assertFalse(res["valid"])
        self.assertIn("DEDUCTIONS_MISMATCH", {e["code"] for e in res["errors"]})


if __name__ == "__main__":
    unittest.main()
