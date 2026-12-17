# NIST NVD CPE Submission Repository (`nvd_submissions`)

NIST's National Vulnerability Database (NVD) accepts Official Common Platform Enumeration (CPE) dictionary submissions from authorized vendors and maintainers through this repository.

> **Important:** Do **not** open Pull Requests against `main`. All CPE JSON submissions must target the **`working`** branch.

---

## Prerequisites & Onboarding

1. **Two-Factor Authentication (2FA):** You must have 2FA enabled on your GitHub account and accept your invitation to the NIST GitHub organization/repository so 2FA enforcement is active.
2. **Folder Authorization:** Each submitter is assigned one or more vendor/product folders under `cpe/` (for example, `cpe/microsoft/` or `cpe/oracle/`), governed by `.github/cpe-permissions.yml` on `main`.
   * To request onboarding or update authorized GitHub usernames/vendor scopes, contact the NIST NVD CPE Team at `cpe_dictionary@nist.gov` *(verify target alias)* with your GitHub username and target CPE vendor/product strings.

---

## Branch Architecture

* **`main` branch:** Contains documentation, JSON schemas (`.github/schemas/cpe-submission.schema.json`), and validation workflows. Kept permanently clean of user submissions.
* **`working` branch:** Transient ingestion queue. Authorized submitters open Pull Requests adding JSON files under `cpe/<assigned_folder>/`. Once validated and merged, the NVD batch processor ingests the CPEs, deletes the processed file from `working`, and emails a processing summary to the submitter.

---

## Step-by-Step Submission Process

1. **Fork and Sync `working`:**
   Fork this repository to your GitHub account, ensure your fork's `working` branch is synced with upstream `working`, and create a new branch off `working`:
   ```bash
   git fetch upstream working
   git checkout -b cpe-submission-20261215 upstream/working