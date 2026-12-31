import json
import sys
from pathlib import Path

import yaml
from jsonschema import Draft7Validator, Draft202012Validator, SchemaError, ValidationError

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from policy_config import (  # noqa: E402
    CONFIG_SUBMISSION_SCHEMA_REL_PATH,
    PERMISSIONS_REL_PATH,
    PERMISSIONS_SCHEMA_REL_PATH,
    REPO_ROOT_MARKERS,
    SUBMISSION_SCHEMA_REL_PATH,
)


def find_repo_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in REPO_ROOT_MARKERS):
            return candidate
    raise FileNotFoundError(
        f"Could not locate repository root ({', '.join(REPO_ROOT_MARKERS)} not found)."
    )


def fail(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def main(repo_root: Path | None = None) -> None:
    root = (repo_root or find_repo_root(SCRIPTS_DIR)).resolve()
    perm_schema_path = root / PERMISSIONS_SCHEMA_REL_PATH
    permissions_path = root / PERMISSIONS_REL_PATH
    sub_schema_path = root / SUBMISSION_SCHEMA_REL_PATH
    config_schema_path = root / CONFIG_SUBMISSION_SCHEMA_REL_PATH

    try:
        perm_schema = json.loads(perm_schema_path.read_text(encoding="utf-8"))
        Draft7Validator.check_schema(perm_schema)
    except (OSError, json.JSONDecodeError, SchemaError) as exc:
        fail(f"Invalid permissions schema ({PERMISSIONS_SCHEMA_REL_PATH}): {exc}")

    try:
        permissions = yaml.safe_load(permissions_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        fail(f"Failed to parse permissions YAML ({PERMISSIONS_REL_PATH}): {exc}")

    try:
        Draft7Validator(perm_schema).validate(permissions)
    except ValidationError as exc:
        loc = ".".join(str(p) for p in exc.path) or "<root>"
        fail(f"Permissions config failed schema validation at '{loc}': {exc.message}")

    # Folder names are independent of submission_type; no path/type consistency enforced.

    try:
        sub_schema = json.loads(sub_schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(sub_schema)
    except (OSError, json.JSONDecodeError, SchemaError) as exc:
        fail(f"Invalid submission schema ({SUBMISSION_SCHEMA_REL_PATH}): {exc}")

    try:
        config_schema = json.loads(config_schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(config_schema)
    except (OSError, json.JSONDecodeError, SchemaError) as exc:
        fail(f"Invalid config submission schema ({CONFIG_SUBMISSION_SCHEMA_REL_PATH}): {exc}")

    print("Permission config, submission, and config submission schemas are valid.")


if __name__ == "__main__":
    main()