# NIST Team Guide: CPE & CVE Config Submissions

Internal guide for NIST staff administering the submission repository.

---

## 1. Status

### In scope — implemented and tested

- **Two-layer permissions.** Layer 1: submitter → authorized folders (`submitters`). Layer 2: folder → allowed vendor/product/part (`allowed_vendors`, `allowed_products`, `allowed_parts`).
- **Validation via GitHub Actions on PRs to `working`.** Three steps validation:
  - Path authorization (`validate_submission_paths.py`) — checks the submitter is authorized and every changed file is an added `.json` under an allowed folder.
  - CPE content (`validate_cpe_submission.py`) — validates CPE JSON files against the CPE schema and folder vendor/product/part rules.
  - CVE Config content (`validate_config_submission.py`) — validates CVE Config JSON files against the CVE Config schema and folder rules using CPE strings in `cpeMatch.criteria`.
- **Schema validation.** Submitted CPE/CVE Config JSON validated against their schemas; permission configuration file validated against its schema.
- **Local test suite** (`run_all_tests.py`) covering policy checks, schema validation, and gatekeeper orchestration (CPE).
- **Shared GitHub/PR collection logic** (`submission_common.py`) — tested via CPE orchestration tests.

### In scope — work in progress / not yet implemented

- **CVE Config submission validation (schema + content permissions)** — schema unit tests exist; orchestration-level tests not yet written.
- **Branch protection verification** — confirm branch protection settings for `main` and `working` are correctly configured in GitHub.
- **Post-ingestion removal permissions** — repo may need bypass list or permission updates depending on chosen removal method (see Open item #3).
- **End-to-end testing with external (non-admin) users.**
- **Documentation** — in progress.

### Not implementable

- **2FA policy.** 2FA policy is managed at the orgnaisation level (usnistgov), not the repo.

### Out of scope/not implementable

- **Ingest batch job.** Ingestion of approved submissions.
- **Post-ingestion file removal.** Removal of processed files from `working` branch.
- **Email notifications.**  Sending email notification to submitters.

### Open items/questions

1. **Human approval for PRs to `working`**: Is manual review required in addition to the automated gatekeeper, or is the gatekeeper sufficient? If required, who approves and how is it enforced via branch protection rules?
2. **Post-ingestion removal method for processed files**: How should processed files be removed from `working`? Options:
   - **Direct deletion via GitHub API (no PR):** fast; requires the service account on the `working` bypass list. Repo setup: add app to bypass list, grant contents:write.
   - **Removal PR:** auditable but slower; requires review/merge. Repo setup: standard PR flow, no bypass needed.
   - **Move/archive:** preserve history; requires archive branch/folder and permissions. Repo setup: create archive location, grant write.
   - **Direct commit:** single commit without PR. Repo setup: grant push permission to service account.
   Trigger mechanism (webhook vs polling), deletion method, and audit logging are not yet defined.
3. **Mapping file location**: Do `submission-permissions.yml` and schemas live in this repo, or in a private config repo fetched at runtime? Affects security of submitter lists and onboarding workflow.
4. **Pre-creating folders**: Should admins pre-create submission folders (with a placeholder JSON) on `working`, or rely on documentation to guide submitters to the correct path? Affects onboarding clarity.
5. **Ingest job and `README.md`**: The batch ingest job must ignore auto-generated `README.md` files in submission folders (only process `.json`). Needs coordination with the batch team.

---

## Part 1: Overall Submission Workflow (End-to-End)

1. Submitter forks the repo and syncs their fork's `working` branch with upstream.
2. Submitter creates a feature branch and adds JSON files under their authorized folder (`cpe/...` or `configuration/...`).
3. Submitter opens a PR targeting `working` (not `main`).
4. Gatekeeper runs automatically:
   - Path authorization (submitter + folder/file rules).
   - CPE content validation (schema + vendor/product/part).
   - Config content validation (schema + `cpeMatch.criteria` rules).
5. On success, PR can be merged (auto-merge may be enabled).
6. External ingest batch job ingests approved submissions, removes processed files from `working`, and emails the submitter.

---

## Part 2: Repository Setup (Reproduce Exactly) — NIST Admins

### 1. Create Repository & Branches

```bash
git init
git checkout -b main
# create working branch
git checkout -b working
```

Keep `main` clean of submissions; `working` is the ingestion queue.

### 2. Repository Settings 

Configure these in the GitHub repository settings (Settings → Branches / Rulesets / Actions):

**Collaborators and teams** (Settings → Collaborators and teams):
- Configure roles (admin/maintain/write/moderate/triage/read) 
- Admins manage settings and merge to `main`.
- Submitters can open PRs from forks without explicit repo access and do not need to be explicitly added.

**Rulesets** (Settings →  Rulesets)
**Branch protection — `main`**
- Bypass list: admins (emergency only).
- To be completed

**Branch protection — `working`**
- Bypass list: batch processor service account (name TBD).
- To be completed

**Actions permissions** (Settings → Actions → General)
- Allow all actions and reusable workflows [to be checked]
- Require approval for first-time contributors [to be checked]
- Workflow permissions: Read and write permissions [to be checked]


### 3. Directory Layout
#### `main` branch

```
.github/
  CODEOWNERS
  README.md
  cpe-submitter-permissions.json   # legacy, to be reconciled
  submission-permissions.yml
  submission-permissions.example.json
  schemas/
    submission-permissions.schema.json
    cpe-submission.schema.json
    config-submission.schema.json
  scripts/
    policy_config.py
    submission_common.py
    validate_submission_paths.py
    validate_cpe_submission.py
    validate_config_submission.py
    validate_configs.py
    checks/
      permissions.py
      path_policy.py
      file_integrity.py
      pr_state.py
      schema_validate.py
      README.md
  tests/
    run_all_tests.py
    _test_helpers.py
    test_policy_and_checks.py
    test_config_validator.py
    test_config_submission_schema.py
    test_gatekeeper_main.py
    fixtures/
      submission-permissions.test.yml
    README.md
  workflows/
    submission-gatekeeper.yml
    path-gatekeeper.yml
  README.md
docs/
  nvd-submission-guide.md
  nist-team-guide.md
examples/
  cpe-submission-example.json
  configuration-submission-example.json
README.md
```

#### `working` branch

```
.github/
  workflows/
    submission-gatekeeper.yml
cpe/
  <vendor>/ or <vendor_product>/
    *.json
configuration/
  <vendor>/
    *.json
```


### 4. Content (create on `main` unless noted)

Files listed here are created on `main`; the `working` branch only carries `.github/workflows/submission-gatekeeper.yml` plus `cpe/` and `configuration/` submission folders.

`README.md` files inside submission folders are auto-generated by `.github/scripts/generate_folder_readmes.py` and are admin-controlled (see CODEOWNERS). Do not edit them manually.

#### 4.1 Submission Permissions File

Create `.github/submission-permissions.yml`. The `submission_root_folders` section maps submission types to root folders; the `submission_folders` section controls per-folder permissions (`submitters`, `allowed_vendors`, `allowed_products`, `allowed_parts`).

```yaml
submission_root_folders:
  cpe_submissions:
    path: cpe/
    submission_type: cpe
  configuration_submissions:
    path: configuration/
    submission_type: configuration

submission_folders:
  cpe/microsoft/:
    allowed_parts: ["*"]
    allowed_vendors: [microsoft]
    allowed_products: ["*"]
    submitters: [carolinerosin, rdb6]
```

#### 4.2 Schemas

- Copy `submission-permissions.schema.json`, `cpe-submission.schema.json`, `config-submission.schema.json` into `.github/schemas/`.

#### 4.3 Scripts

- Copy all files from `.github/scripts/` including `checks/`.

#### 4.4 Workflow

- Create `.github/workflows/submission-gatekeeper.yml` with:
  - `pull_request_target` to `working`, `pull_request`/`push` to `main`.
  - Job `verify-submissions` with steps: checkout trusted files, setup Python, install deps, validate paths, validate CPE, validate Config, post summary.
  - Job `validate-configs` with: checkout, setup Python, install deps, validate permission config and schemas, post summary.

#### 4.5 Tests

Run:

```bash
python .github/tests/run_all_tests.py
```

All must pass.

---

## Part 3: Day-to-Day Operations

### Onboarding a Submitter

1. Invite the submitter to the organization (or add as outside collaborator); self-joining is not assumed **[to be checked with org admins]**.
2. On `main`, create a feature branch (e.g., `add-submitter-<username>`), then add the submitter's GitHub username to the target folder's `submitters` list in `.github/submission-permissions.yml`.
3. Verify `allowed_vendors`, `allowed_products`, and `allowed_parts` match the submitter's authorized CPE scope.
4. [Optional, but recommended] Locally run `python .github/scripts/validate_configs.py` to validate the permissions file.
5. [Optional, but recommended] Locally run `python .github/tests/run_all_tests.py` to confirm nothing broke.
6. Open a PR. GitHub Actions will run `.github/scripts/validate_configs.py`.
7. Confirm all checks pass and the code owner has approved, then merge the feature branch into `main` and delete the feature branch.
8. Communicate the submission workflow (fork `working`, add JSON, open PR) to the submitter.

> Note: Actors with bypass privileges on `main` can directly commit/push, but this is not recommended — validation runs after the push with no automatic revert.

### Managing Permissions

- Add folder: see "Adding a Folder" below.
- Add submission type: add root entry, create validator, add workflow step.

### Adding a new vendor and/or product folder (on `working`) 

**[to be completed — see Open item #4]**

Options:
1. **Admin pre-creates the folder** on `working` (e.g., with a placeholder/valid JSON) for discoverability.
   - Pros: submitters see the exact path; fewer "where do I put this?" questions.
   - Cons: placeholder must pass schema validation; becomes a real submission needing cleanup; extra admin work.
   - Blockers: placeholder JSON must be valid; ingest job must handle/clean it.
2. **Submitter creates the folder** by adding a valid JSON file under the registered path (folder materializes automatically).
   - Pros: no placeholder cleanup; folder only appears with real data.
   - Cons: submitters must know the exact path from docs; risk of wrong path.
   - Blockers: clear documentation and error messages required.

Note: A registered folder may have no files yet (git doesn't track empty directories). Submitters cannot create folders outside registered paths — the gatekeeper rejects files under unregistered paths. Admins only need to register the path in `submission-permissions.yml` on `main`.

### Local Testing

```bash
python .github/tests/run_all_tests.py
```

### Reviewing Submissions

- PRs target `working`. Gatekeeper runs automatically.
- All validation steps must pass before merge.

---

