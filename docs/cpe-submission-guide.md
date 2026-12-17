# NIST NVD CPE Submission Repository

NIST's National Vulnerability Database (NVD) accepts Official Common Platform Enumeration (CPE) dictionary submissions from authorized vendors and maintainers through this repository.

> **Important:** Do **not** open Pull Requests against `main`. All CPE JSON submissions must target the **`working`** branch.

---

## Prerequisites & Onboarding

1. **Two-Factor Authentication (2FA):** You must have 2FA enabled on your GitHub account and accept your invitation to the NIST GitHub organization/repository so 2FA enforcement is active.
2. **Folder Authorization:** Each submitter is assigned one or more vendor/product folders under `cpe/` (for example, `cpe/microsoft/` or `cpe/oracle/`), governed by `.github/cpe-permissions.yml` on `main`.
   * To request onboarding or update authorized GitHub usernames/vendor scopes, contact the NIST NVD CPE Team at [contact-email] *(verify target alias)* with your GitHub username and target CPE vendor/product strings.

---

## Branch Architecture

* **`main` branch:** Contains documentation, JSON schemas (`.github/schemas/cpe-submission.schema.json`), and validation workflows. Kept permanently clean of user submissions.
* **`working` branch:** Transient ingestion queue. Authorized submitters open Pull Requests adding JSON files under `cpe/<assigned_folder>/`. Once validated and merged, the batch processor ingests the CPEs, deletes the processed file from `working`, and emails a processing summary to the submitter.

---

## Step-by-Step Submission Process

1. **Fork and Sync `working`:**
   Fork this repository to your GitHub account, ensure your fork's `working` branch is synced with upstream `working`, and create a new branch off `working`:
   ```bash
   git fetch upstream working
   git checkout -b your-branch upstream/working
   ```

2. **Create the CPE JSON file:**
   Add your submission under your authorized folder, e.g. `cpe/microsoft/`:
   ```bash
   mkdir -p cpe/microsoft
   # create your submission JSON file, e.g. cpe/microsoft/my-product-20261215.json
   ```
   The file must conform to `.github/schemas/cpe-submission.schema.json` and use CPE 2.3 names for your authorized vendor/product.

3. **Commit and push:**
   ```bash
   git add cpe/microsoft/my-product-20261215.json
   git commit -m "Add CPE submission for microsoft"
   git push origin your-branch
   ```

4. **Open a Pull Request to `working`:**
   Open a PR from your `your-branch` branch to `working`. The CPE Submission Path Gatekeeper will run automatically and validate:
   * Submitter folder and part permissions against `.github/cpe-permissions.yml`
   * JSON schema validity
   * CPE vendor/product/part matching

   Do not open PRs against `main`.

5. **Merge and ingestion:**
   Once checks pass, the PR can be merged to `working`. The batch processor will ingest approved CPEs, remove the processed file from `working`, and email a processing summary to the submitter.