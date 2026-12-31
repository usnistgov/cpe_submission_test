# CPE Gatekeeper Test Suite

Local tests for the CPE submission gatekeeper and configuration validator. Tests use `policy_config.py` constants, `REPO_ROOT_MARKERS`, temporary `repo_root` fixtures, and `temporary_env` so runs stay isolated from local state.

## Running Tests

Run the full suite from the repository root:

```bash
python .github/tests/run_all_tests.py
```

Run a single test module:

```bash
python .github/tests/test_policy_and_checks.py
python .github/tests/test_config_validator.py
python .github/tests/test_gatekeeper_main.py
```

## File Layout

* `_test_helpers.py` — Bootstraps `sys.path` to `.github/scripts`, locates `REPO_ROOT`, finds test fixtures, builds temporary `repo_root` directories via `populate_temp_repo`, manages environment variables via `temporary_env`, and captures `stdout`/`stderr` in `assert_exits`.
* `test_policy_and_checks.py` — Tests submitter lookup, path/basename rules, CPE 2.3 parsing, blob integrity checks, JSON duplicate-key rejection, and content permission rules.
* `test_config_validator.py` — Tests permissions schema rules, standalone config validator execution, and broken YAML/JSON/schema fixtures in a temporary `repo_root`.
* `test_gatekeeper_main.py` — Tests `gatekeeper.main(repo_root=...)` orchestration with mocked GitHub helpers, blob size mismatches, missing environment variables, and broken repo fixtures.
* `run_all_tests.py` — Runs all three test modules in sequence.
* `fixtures/submission-permissions.test.yml` — Test fixture for folder permissions and submitter mappings.

## Adding New Test Cases

* **Check or policy logic:** Add assertions to `test_policy_and_checks.py` using `make_payload` and `assert_exits`.
* **Permissions or schema validation:** Add schema cases or broken fixture scenarios to `test_config_validator.py` using `populate_temp_repo`.
* **End-to-end `main(repo_root=...)` behavior:** Add orchestration or negative fixture cases to `test_gatekeeper_main.py` inside `temporary_env` and `populate_temp_repo`.
* **Negative exit checks:** Wrap expected `SystemExit` failures in `assert_exits(..., label="...")` so expected validation or parse errors are captured rather than printed to the console.