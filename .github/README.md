# CPE Submission Gatekeeper

This directory contains the GitHub Actions gatekeeper for CPE submissions.

## Files

* `workflows/cpe-submission-gatekeeper.yml` – Validates PRs to `working` (and config schema checks on `main`)
* `scripts/validate_cpe_submission.py` – Main validation orchestrator
* `scripts/validate_configs.py` – Validates `cpe-permissions.yml` and JSON schemas
* `scripts/checks/` – Individual checks for CPE submissions: permissions, path policy, file integrity, schema validation, and folder content rules
* `cpe-permissions.yml` – Folder-centric permissions with allowed vendors/products and submitters
* `cpe-permissions.example.json` – Example permissions structure
* `schemas/` – JSON Schemas for permission mappings and CPE submissions
* `tests/test_gatekeeper_local.py` – Local unit/integration test suite

## How It Works

1. A pull request is opened (including from a fork) targeting `working`.
2. The workflow checks out `main` for trusted validation scripts, schemas, and permission rules.
3. Validates that the PR author is permitted and that changed files are added `.json` files under allowed folder prefixes with matching blob metadata.
4. Validates file contents against `schemas/cpe-submission.schema.json` and enforces folder vendor/product rules.
5. Passing checks allow the PR to be merged once branch protections/rulesets are enforced.

## Updating Mappings

Edit `.github/cpe-permissions.yml` to grant or revoke folder access and update `allowed_vendors`, `allowed_products`, and `submitters`.

Permission config changes are validated against `schemas/cpe-permissions.schema.json`.

## Local Testing

From the repository root, run:

```powershell
python .github/tests/test_gatekeeper_local.py
```