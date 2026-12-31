# CPE Submission Gatekeeper

This directory contains the GitHub Actions gatekeeper for CPE submissions.

## Files

* `workflows/submission-gatekeeper.yml` – Validates PRs to `working` (CPE and Config submissions; config schema checks on `main`)
* `scripts/validate_cpe_submission.py` – Main validation orchestrator
* `scripts/validate_configs.py` – Validates `submission-permissions.yml` and JSON schemas
* `scripts/checks/` – Individual checks for CPE submissions: permissions, path policy, file integrity, schema validation, and folder content rules
* `submission-permissions.yml` – Folder-centric permissions with allowed vendors/products and submitters
* `submission-permissions.example.json` – Example permissions structure
* `schemas/` – JSON Schemas for permission mappings, CPE submissions, and Config (CVE configuration) submissions
* `tests/test_gatekeeper_local.py` – Local unit/integration test suite

## How It Works

1. A pull request is opened (including from a fork) targeting `working`.
2. The workflow checks out `main` for trusted validation scripts, schemas, and permission rules.
3. Validates that the PR author is permitted and that changed files are added `.json` files under allowed folder prefixes with matching blob metadata.
4. Validates file contents against `schemas/cpe-submission.schema.json` and enforces folder vendor/product rules.
5. Passing checks allow the PR to be merged once branch protections/rulesets are enforced.

## Updating Mappings

Edit `.github/submission-permissions.yml` to grant or revoke folder access and update `allowed_vendors`, `allowed_products`, and `submitters`.

Permission config changes are validated against `schemas/submission-permissions.schema.json`.

## Local Testing

From the repository root, run:

```powershell
python .github/tests/test_gatekeeper_local.py
```