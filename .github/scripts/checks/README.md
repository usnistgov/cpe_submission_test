# Checks Module Documentation

This directory contains individual validation checks used by `validate_cpe_submission.py`.

## Scripts

### `permissions.py`
Loads and validates folder-centric permissions from `.github/submission-permissions.yml`.
- `load_permissions(repo_root)`: Loads YAML, validates against the permissions JSON Schema, and returns the `folders` mapping
- `verify_author(actor, permissions)`: Returns the list of allowed folder prefixes for the PR author

### `pr_state.py`
Pull request metadata and GitHub API helpers.
- `github_api(endpoint, paginate)`: Queries the GitHub API via `gh` CLI
- `fetch_pr(repository, pr_number)`: Fetches pull request metadata
- `verify_pr(pr, head_sha)`: Verifies PR state, head SHA, and target branch rules

### `path_policy.py`
Validates changed file paths and operations.
- `verify_changed_files(changed_files, allowed_prefixes, pr_changed_files_count)`: Ensures changed files are added `.json` files under allowed prefixes and match the PR file count

### `file_integrity.py`
Git object integrity checks.
- `get_tree(repository, head_sha)`: Fetches the repository/head tree
- `fetch_blob(repository, sha)`: Fetches blob content by SHA
- `verify_entry(filename, entry, file_sha)`: Verifies entry type (`blob`), mode, SHA, size limit (`MAX_FILE_SIZE`), and expected SHA

### `schema_validate.py`
JSON Schema validation and duplicate-key protection.
- `load_schema(repo_root)`: Loads and compiles the CPE submission schema validator
- `reject_duplicate_keys(pairs)`: Object pairs hook that rejects duplicate JSON keys
- `validate_content(content_bytes, validator, filename)`: Parses JSON safely and validates against the submission schema
