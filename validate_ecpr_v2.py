#!/usr/bin/env python3
"""
Standalone zero-dependency California DIR eCPR XML Version 2.0 Pre-Flight Validator.

Checks California Department of Industrial Relations (DIR) eCPR XML V2 requirements
ahead of the January 13, 2027 Version 1 retirement:
  - Top-level <version> element equals 2.0
  - <contractorPWCR> is exactly 10 numeric digits (not "NA")
  - Removed V1 fields (contractorLicense, fein) are not present
  - Employee names are split into <firstName> and <lastName> (not legacy <name>)
  - Every <craft> carries a non-empty name attribute
  - <totalDeductions> matches the sum of itemized deduction children (when present)

Browser-local checker & V1-to-V2 repair tool (zero file upload):
  https://certifiedpayrolldocs.com/california-certified-payroll#xml-v2-checker
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


def _local(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _find_all(root: ET.Element, local_name: str) -> list[ET.Element]:
    return [el for el in root.iter() if _local(el.tag) == local_name]


def _find_first(el: ET.Element, local_name: str) -> ET.Element | None:
    for child in el.iter():
        if _local(child.tag) == local_name:
            return child
    return None


def _text(el: ET.Element | None) -> str:
    return (el.text or "").strip() if el is not None else ""


def validate_xml_string(xml_text: str) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        return {
            "valid": False,
            "errors": [{"code": "XML_PARSE_ERROR", "message": f"Malformed XML: {exc}"}],
            "warnings": [],
            "employee_count": 0,
        }

    # 1. Version 2.0 check
    ver_el = _find_first(root, "version")
    ver_val = _text(ver_el)
    if ver_val != "2.0":
        errors.append({
            "code": "MISSING_OR_LEGACY_VERSION",
            "message": f"Expected <version>2.0</version> for DIR eCPR XML V2 (found: {ver_val or 'missing'}).",
        })

    # 2. 10-digit numeric contractorPWCR check
    pwcr_el = _find_first(root, "contractorPWCR")
    pwcr_val = _text(pwcr_el)
    if not re.fullmatch(r"\d{10}", pwcr_val):
        errors.append({
            "code": "INVALID_CONTRACTOR_PWCR",
            "message": f"<contractorPWCR> must be exactly 10 numeric digits (found: {pwcr_val or 'missing'}). 'NA' is rejected in V2.",
        })

    # 3. Removed V1 contractor fields
    for removed in ("contractorLicense", "fein"):
        if _find_first(root, removed) is not None:
            errors.append({
                "code": f"REMOVED_V1_FIELD_{removed.upper()}",
                "message": f"Legacy V1 field <{removed}> was removed in DIR XML V2 and should be stripped before upload.",
            })

    # 4. Non-performance check vs employee records
    np_val = _text(_find_first(root, "statementOfNP")).lower()
    is_np = np_val == "true"
    employees = _find_all(root, "employee")

    if not is_np and not employees:
        errors.append({
            "code": "NO_EMPLOYEES_AND_NOT_NP",
            "message": "No <employee> entries found while <statementOfNP> is not true.",
        })

    for idx, emp in enumerate(employees, 1):
        legacy_name = next((c for c in emp if _local(c.tag) == "name"), None)
        first_el = _find_first(emp, "firstName")
        last_el = _find_first(emp, "lastName")
        if legacy_name is not None and (not _text(first_el) or not _text(last_el)):
            errors.append({
                "code": "LEGACY_COMBINED_NAME",
                "message": f"Employee #{idx} uses legacy <name> instead of split <firstName> and <lastName>.",
            })
        elif not _text(first_el) or not _text(last_el):
            errors.append({
                "code": "MISSING_SPLIT_NAME",
                "message": f"Employee #{idx} is missing required <firstName> or <lastName>.",
            })

        crafts = _find_all(emp, "craft")
        if not crafts:
            warnings.append({
                "code": "NO_CRAFT_ELEMENT",
                "message": f"Employee #{idx} has no <craft> classification element.",
            })
        for c_idx, craft in enumerate(crafts, 1):
            cname = (craft.attrib.get("name") or "").strip()
            if not cname:
                errors.append({
                    "code": "EMPTY_CRAFT_NAME",
                    "message": f"Employee #{idx} craft #{c_idx} has an empty name attribute (DIR rejects blank craft names).",
                })

        # Check totalDeductions arithmetic tie-out if present
        ded_block = _find_first(emp, "deductions")
        if ded_block is not None:
            tot_el = next((c for c in ded_block if _local(c.tag) == "totalDeductions"), None)
            if tot_el is not None and _text(tot_el):
                item_sum = Decimal("0")
                item_count = 0
                for child in ded_block:
                    if _local(child.tag) == "totalDeductions":
                        continue
                    val_str = _text(child)
                    if not val_str:
                        continue
                    try:
                        item_sum += Decimal(val_str)
                        item_count += 1
                    except InvalidOperation:
                        pass
                if item_count > 0:
                    try:
                        declared = Decimal(_text(tot_el))
                        if abs(declared - item_sum) > Decimal("0.01"):
                            errors.append({
                                "code": "DEDUCTIONS_MISMATCH",
                                "message": f"Employee #{idx} <totalDeductions> ({declared}) does not equal sum of itemized deductions ({item_sum}).",
                            })
                    except InvalidOperation:
                        errors.append({
                            "code": "INVALID_TOTAL_DEDUCTIONS",
                            "message": f"Employee #{idx} <totalDeductions> is not numeric: {_text(tot_el)}.",
                        })

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "employee_count": len(employees),
        "statement_of_np": is_np,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate California DIR eCPR XML Version 2.0 files locally.")
    ap.add_argument("xml_file", help="Path to the eCPR .xml file to validate")
    ap.add_argument("--json", action="store_true", help="Emit structured JSON output")
    args = ap.parse_args(argv)

    text = Path(args.xml_file).read_text(encoding="utf-8")
    res = validate_xml_string(text)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        status = "PASS (DIR XML V2 Ready)" if res["valid"] else f"FAIL ({len(res['errors'])} error(s))"
        print(f"{args.xml_file}: {status} | employees={res['employee_count']}")
        for err in res["errors"]:
            print(f"  [ERROR] {err['code']}: {err['message']}")
        for warn in res["warnings"]:
            print(f"  [WARN]  {warn['code']}: {warn['message']}")
    return 0 if res["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
