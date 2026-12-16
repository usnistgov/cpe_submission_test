import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml
from jsonschema import ValidationError, validate

from _test_helpers import (
    REPO_ROOT,
    assert_exits,
    find_config_validator_script,
    find_test_permissions_fixture,
    load_permissions_schema,
    populate_temp_repo,
)
from policy_config import (  # noqa: E402
    PERMISSIONS_REL_PATH,
    PERMISSIONS_SCHEMA_REL_PATH,
    SUBMISSION_SCHEMA_REL_PATH,
)


def run_tests():
    perm_schema = load_permissions_schema()
    fixture_path = find_test_permissions_fixture()
    valid_perms_text = fixture_path.read_text(encoding="utf-8")

    with (REPO_ROOT / PERMISSIONS_REL_PATH).open(encoding="utf-8") as f:
        validate(instance=yaml.safe_load(f), schema=perm_schema)

    invalid_perms_cases = [
        {"folders": {"cpe/bad/": {"allowed_vendors": "not-a-list", "allowed_products": [], "submitters": []}}},
        {"folders": {"cpe/bad/": {"allowed_vendors": ["*"], "allowed_products": ["*"], "submitters": ["janedoe"]}}},
        {"folders": {"cpe/bad/": {"allowed_vendors": ["-"], "allowed_products": ["*"], "submitters": ["janedoe"]}}},
        {"folders": {"cpe/bad/": {"allowed_vendors": ["oracle"], "allowed_products": ["-"], "submitters": ["janedoe"]}}},
        {
            "folders": {
                "cpe/bad/": {
                    "allowed_vendors": ["oracle", "microsoft"],
                    "allowed_products": ["*"],
                    "submitters": ["janedoe"],
                }
            }
        },
        {
            "folders": {
                "cpe/bad/": {
                    "allowed_vendors": ["oracle"],
                    "allowed_products": ["mysql", "database"],
                    "submitters": ["janedoe"],
                }
            }
        },
    ]
    for invalid_perms in invalid_perms_cases:
        try:
            validate(instance=invalid_perms, schema=perm_schema)
            raise AssertionError(f"Expected ValidationError for invalid permissions schema: {invalid_perms}")
        except ValidationError:
            pass

    config_script = find_config_validator_script()
    if config_script is not None:
        res = subprocess.run(
            [sys.executable, str(config_script)],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0, f"Config script failed: {res.stderr}"

        spec = importlib.util.spec_from_file_location("config_validator_mod", config_script)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)

        if hasattr(mod, "main"):
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_repo = populate_temp_repo(Path(tmpdir), valid_perms_text)
                mod.main(repo_root=tmp_repo)
                
        if hasattr(mod, "fail"):
            _, fail_err = assert_exits(
                mod.fail,
                "synthetic failure",
                label="fail helper",
            )
            assert "ERROR: synthetic failure" in fail_err

        if hasattr(mod, "main"):
            broken_cases = [
                (
                    "broken permissions YAML syntax",
                    "folders:\n  cpe/microsoft/:\n    submitters: [unclosed\n",
                    None,
                    None,
                    PERMISSIONS_REL_PATH,
                ),
                (
                    "broken permissions schema violation",
                    "folders:\n  cpe/microsoft/:\n    allowed_vendors: ['*']\n    allowed_products: ['*']\n    submitters: ['janedoe']\n",
                    None,
                    None,
                    PERMISSIONS_REL_PATH,
                ),
                (
                    "broken permissions schema JSON",
                    valid_perms_text,
                    "{not valid json",
                    None,
                    PERMISSIONS_SCHEMA_REL_PATH,
                ),
                (
                    "broken submission schema JSON",
                    valid_perms_text,
                    None,
                    "{not valid json",
                    SUBMISSION_SCHEMA_REL_PATH,
                ),
            ]
            for label, perms_txt, perm_schema_txt, sub_schema_txt, target_rel_path in broken_cases:
                with tempfile.TemporaryDirectory() as tmpdir:
                    tmp_repo = populate_temp_repo(
                        Path(tmpdir),
                        permissions_text=perms_txt,
                        perm_schema_text=perm_schema_txt,
                        sub_schema_text=sub_schema_txt,
                    )
                    assert_exits(
                        mod.main,
                        repo_root=tmp_repo,
                        label=f"config validator with {label} ({target_rel_path})",
                    )

    print("Config validator tests passed.")


if __name__ == "__main__":
    run_tests()