# California DIR eCPR XML V2 Pre-Flight Validator (CLI)

Zero-dependency Python 3 CLI for pre-flight checking California Department of Industrial Relations (DIR) **eCPR XML Version 2.0** payroll files locally ahead of the **January 13, 2027** Version 1 retirement.

- Runs 100% locally (no payroll SSNs or employee data ever leave your machine).
- Want a browser-based GUI with 1-click V1-to-V2 XML repair, Gusto/QuickBooks CSV conversion, and Rev. Jan 2025 WH-347 PDF generation? Use the free browser-local tool at [CertifiedPayrollDocs California DIR XML V2 Checker](https://certifiedpayrolldocs.com/california-certified-payroll#xml-v2-checker).
- Want to embed the zero-upload checker on a CPA or contractor resource page? Preview the free iframe widget at [certifiedpayrolldocs.com/embed/ca-dir-xml-checker/](https://certifiedpayrolldocs.com/embed/ca-dir-xml-checker/).

## What It Checks

1. `<version>2.0</version>` is present.
2. `<contractorPWCR>` is exactly 10 numeric digits (`NA` is rejected in Version 2).
3. Legacy Version 1 fields (`<contractorLicense>`, `<fein>`) have been removed.
4. Employee records use split `<firstName>` and `<lastName>` elements rather than legacy `<name>`.
5. Every `<craft>` element includes a non-empty `name` attribute.
6. `<totalDeductions>` ties out to the sum of itemized deduction child elements when present.

## Quick Start

```bash
python3 validate_ecpr_v2.py samples/sample_v2_valid.xml
python3 validate_ecpr_v2.py samples/sample_v1_failing.xml --json
```

## Run Tests

```bash
python3 -m unittest discover -s tests -v
```

## Disclaimer

Independent open-source pre-flight utility (MIT License). Not affiliated with or endorsed by the California Department of Industrial Relations (DIR). Always verify final draft uploads directly in the official DIR Public Works Portal.
