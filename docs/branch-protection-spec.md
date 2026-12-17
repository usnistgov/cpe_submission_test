# Repository Ruleset & Branch Protection Specification

## Repository: `nvd_submissions` (and test repos `nvd_submissions_test_e1a`, `nvd_submissions_test_e1c`)

> **Implementation Note:** Use **GitHub Repository Rulesets** rather than legacy Branch Protection Rules so a dedicated NVD Batch Service GitHub App can be added to the `working` branch bypass list for post-ingestion file cleanup.

### Branch: `main` (Authoritative Docs, Schemas & Gatekeeper Code)
* **Target branch:** `main`
* **Restrict creations / updates / deletions:** Enabled (NIST NVD Admins only via PR)
* **Block force pushes:** Enabled
* **Require a pull request before merging:** Enabled
  * **Required approvals:** 2
  * **Dismiss stale pull request approvals when new commits are pushed:** Enabled
  * **Require review from Code Owners:** Enabled (`.github/**` and `docs/**` owned by `@<nist-org>/nvd-cpe-admins` in `.github/CODEOWNERS`)
* **Require status checks to pass:** Enabled
  * **Require branches to be up to date before merging:** Enabled
  * **Required check:** `Validate Internal Permission Config Schema` *(Note: Remove `paths:` filter on `pull_request` targeting `main` in the workflow so docs-only PRs also report a passing check)*

### Branch: `working` (Transient CPE Submission Queue)
* **Target branch:** `working`
* **Bypass list:** `nvd-cpe-batch-ingestion-app` (GitHub App / Service Account **only** — required to delete processed JSON files via GitHub API without opening cleanup PRs)
* **Block branch deletion:** Enabled
* **Block force pushes:** Enabled
* **Require a pull request before merging:** Enabled
  * **Required approvals:** 0 (enforced automatically by GitHub Actions gatekeeper)
* **Require status checks to pass:** Enabled
  * **Require branches to be up to date before merging:** **Disabled** *(Prevents unrelated vendor merges or batch cleanups from invalidating other open vendor PRs)*
  * **Required check:** `Validate Submitter Folder & CPE JSON Schema`
* **PR Merge Automation:** Enable repository **Allow auto-merge** (and configure an automated merge step/app once `Validate Submitter Folder & CPE JSON Schema` passes, as external fork submitters lack direct `Write` permission to click Merge).

### Organization & Repository Security Settings
* **Organization 2FA:** *Require two-factor authentication for everyone in the organization* = **Enabled** (Submitters must be onboarded as Org members or Outside Collaborators with Read/Triage access so GitHub enforces 2FA natively).
* **Actions Permissions:** Allow `actions/checkout` and `actions/setup-python` (pinned to full commit SHAs); set Default `GITHUB_TOKEN` workflow permissions to **Read repository contents and packages** (or restricted via workflow `permissions: {}`).
* **Require signed commits:** Recommended for `main` (optional on `working` unless required for external vendors).