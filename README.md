# CPE Submissions

> **⚠️ Development / Testing Repository – Not for Public Use**
>
> This is a test implementation for CPE ingestion capabilities. It is not the official NIST CPE submissions repository. 
>
> This repo is under active development. Repo visibility may be changed temporarily to allow review of GitHub settings. Do not use for production CPE submissions.

Repository for submitting and validating Common Platform Enumeration (CPE 2.3) JSON entries.

## How Submissions Work

1. Add one or more `.json` files directly under an allowed folder prefix (for example, `cpe/<vendor>/` or `cpe/<vendor>_<product>/`).
2. Ensure each file conforms to `.github/schemas/cpe-submission.schema.json` and matches the folder's configured `allowed_vendors`, `allowed_products`, and `submitters` rules in `.github/submission-permissions.yml`.
3. Open a pull request against the target branch. The gatekeeper workflow (`.github/workflows/submission-gatekeeper.yml`) validates file paths, blob integrity, JSON schema, and submitter/content permissions automatically. Both CPE and CVE configuration submissions are supported (see `docs/nvd-submission-guide.md`).

## Key Files & Documentation

- **Submission guide:** `docs/nvd-submission-guide.md`
- **NIST team guide:** `docs/nist-team-guide.md`
- **Test suite guide:** `.github/tests/README.md`
- **Permissions & schemas:** `.github/submission-permissions.yml`, `.github/schemas/submission-permissions.schema.json`, and `.github/schemas/cpe-submission.schema.json`
- **Validation script & tests:** `.github/scripts/validate_cpe_submission.py` and `.github/tests/run_all_tests.py`

## Running Local Tests

From the repository root:

```bash
python .github/tests/run_all_tests.py
```
