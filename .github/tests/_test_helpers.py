import io
import json
import os
import sys
import tempfile
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path

import yaml
from jsonschema import Draft7Validator, Draft202012Validator

HERE = Path(__file__).resolve().parent


def _bootstrap_scripts_dir(start: Path) -> Path:
    for candidate in (start, *start.parents):
        scripts_dir = candidate / ".github/scripts"
        if (scripts_dir / "policy_config.py").is_file():
            if str(scripts_dir) not in sys.path:
                sys.path.insert(0, str(scripts_dir))
            return scripts_dir
    raise FileNotFoundError("Could not locate .github/scripts/policy_config.py")


SCRIPTS_DIR = _bootstrap_scripts_dir(HERE)

from checks.permissions import load_permissions  # noqa: E402
from checks.schema_validate import load_schema  # noqa: E402
from policy_config import (  # noqa: E402
    CONFIG_SUBMISSION_SCHEMA_REL_PATH,
    PERMISSIONS_REL_PATH,
    PERMISSIONS_SCHEMA_REL_PATH,
    REPO_ROOT_MARKERS,
    SCRIPTS_REL_PATH,
    SUBMISSION_SCHEMA_REL_PATH,
)


def find_repo_root(start: Path | None = None) -> Path:
    current = (start or HERE).resolve()
    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in REPO_ROOT_MARKERS):
            return candidate
    raise FileNotFoundError(
        f"Could not locate repository root ({', '.join(REPO_ROOT_MARKERS)} not found)."
    )


REPO_ROOT = find_repo_root(HERE)


def find_test_permissions_fixture() -> Path:
    rel_fixture = Path(PERMISSIONS_REL_PATH).with_suffix(".test.yml")
    candidates = [
        REPO_ROOT / ".github/tests/fixtures" / rel_fixture.name,
        REPO_ROOT / rel_fixture,
        HERE / "fixtures" / rel_fixture.name,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        f"Could not find {rel_fixture.name}. Checked: "
        + ", ".join(str(p) for p in candidates)
    )


def populate_temp_repo(
    tmp_repo: Path,
    permissions_text: str,
    perm_schema_text: str | None = None,
    sub_schema_text: str | None = None,
    config_schema_text: str | None = None,
) -> Path:
    """Populate a temporary directory with repo layout files from policy_config."""
    perm_file = tmp_repo / PERMISSIONS_REL_PATH
    perm_schema_file = tmp_repo / PERMISSIONS_SCHEMA_REL_PATH
    sub_schema_file = tmp_repo / SUBMISSION_SCHEMA_REL_PATH
    config_schema_file = tmp_repo / CONFIG_SUBMISSION_SCHEMA_REL_PATH

    perm_file.parent.mkdir(parents=True, exist_ok=True)
    perm_schema_file.parent.mkdir(parents=True, exist_ok=True)
    sub_schema_file.parent.mkdir(parents=True, exist_ok=True)
    config_schema_file.parent.mkdir(parents=True, exist_ok=True)

    perm_file.write_text(permissions_text, encoding="utf-8")

    if perm_schema_text is None:
        perm_schema_text = (REPO_ROOT / PERMISSIONS_SCHEMA_REL_PATH).read_text(encoding="utf-8")
    perm_schema_file.write_text(perm_schema_text, encoding="utf-8")

    if sub_schema_text is None:
        sub_schema_text = (REPO_ROOT / SUBMISSION_SCHEMA_REL_PATH).read_text(encoding="utf-8")
    sub_schema_file.write_text(sub_schema_text, encoding="utf-8")

    if config_schema_text is None:
        config_schema_text = (REPO_ROOT / CONFIG_SUBMISSION_SCHEMA_REL_PATH).read_text(encoding="utf-8")
    config_schema_file.write_text(config_schema_text, encoding="utf-8")

    return tmp_repo


def load_permissions_schema() -> dict:
    with (REPO_ROOT / PERMISSIONS_SCHEMA_REL_PATH).open(encoding="utf-8") as f:
        schema = json.load(f)
    Draft7Validator.check_schema(schema)
    return schema


def load_test_permissions(fixture_path: Path, perm_schema: dict) -> dict:
    """Load and schema-validate the test fixture, then normalize via load_permissions."""
    raw_text = fixture_path.read_text(encoding="utf-8")
    parsed = yaml.safe_load(raw_text)
    Draft7Validator(perm_schema).validate(parsed)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_repo = populate_temp_repo(Path(tmpdir), raw_text)
        return load_permissions(tmp_repo)


def build_submission_validator() -> Draft202012Validator:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_repo = populate_temp_repo(
            Path(tmpdir),
            (REPO_ROOT / PERMISSIONS_REL_PATH).read_text(encoding="utf-8"),
        )
        return load_schema(tmp_repo)


def make_payload(
    cpe_name="cpe:2.3:o:microsoft:windows_10:*:*:*:*:*:*:*:*",
    title="Windows 10",
):
    return {
        "products": [
            {
                "cpe": {
                    "deprecated": False,
                    "cpeName": cpe_name,
                    "titles": [{"title": title, "lang": "en-US"}],
                    "refs": [{"ref": "https://example.com", "type": "Vendor"}],
                }
            }
        ]
    }


def assert_exits(
    fn,
    *args,
    label: str = "",
    capture_output: bool = True,
    **kwargs,
) -> tuple[str, str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()

    if not capture_output:
        try:
            fn(*args, **kwargs)
        except SystemExit:
            return "", ""
        raise AssertionError(f"Expected SystemExit for {label or fn.__name__}")

    with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
        try:
            fn(*args, **kwargs)
        except SystemExit:
            return stdout_buf.getvalue(), stderr_buf.getvalue()

    raise AssertionError(f"Expected SystemExit for {label or fn.__name__}")


@contextmanager
def temporary_env(updates: dict[str, str | None]):
    previous = {k: os.environ.get(k) for k in updates}
    try:
        for key, value in updates.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def find_config_validator_script() -> Path | None:
    """Locate a standalone config/schema validator script under SCRIPTS_REL_PATH if present."""
    scripts_dir = REPO_ROOT / SCRIPTS_REL_PATH
    candidates = [
        scripts_dir / "validate_gatekeeper_config.py",
        scripts_dir / "validate_configs.py",
        scripts_dir / "validate_files.py",
        scripts_dir / "validate_schemas.py",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None