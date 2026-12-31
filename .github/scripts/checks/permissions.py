import json
from pathlib import Path

import yaml
from jsonschema import ValidationError, validate

from policy_config import (
    PERMISSIONS_REL_PATH,
    PERMISSIONS_SCHEMA_REL_PATH,
)


def load_permissions(repo_root: Path) -> dict:
    """Load and validate folder-centric permissions from YAML."""
    root = Path(repo_root)
    path = root / PERMISSIONS_REL_PATH
    schema_path = root / PERMISSIONS_SCHEMA_REL_PATH

    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise SystemExit(f"ERROR: Failed to load permissions YAML '{PERMISSIONS_REL_PATH}': {exc}") from exc

    try:
        with schema_path.open(encoding="utf-8") as f:
            schema = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"ERROR: Failed to load permissions schema '{PERMISSIONS_SCHEMA_REL_PATH}': {exc}") from exc

    try:
        validate(instance=data, schema=schema)
    except ValidationError as exc:
        raise SystemExit(f"ERROR: Permissions YAML failed schema validation: {exc.message}") from exc

    if not isinstance(data, dict):
        return {}

    folders = data.get("submission_folders")
    return folders if isinstance(folders, dict) else {}


def verify_author(actor: str, permissions: dict) -> list[str]:
    """Find folders the actor is authorized to submit to (case-insensitive username)."""
    actor_clean = (actor or "").strip()
    actor_lower = actor_clean.lower()

    if not actor_lower or not isinstance(permissions, dict):
        raise SystemExit(f"ERROR: User '{actor}' is not registered or has no folder access.")

    allowed = [
        folder
        for folder, rule in permissions.items()
        if isinstance(folder, str)
        and isinstance(rule, dict)
        and actor_lower in {str(s).lower() for s in (rule.get("submitters") or [])}
    ]

    if not allowed:
        raise SystemExit(f"ERROR: User '{actor}' is not registered or has no folder access.")

    print(f"Submitter: {actor}", flush=True)
    print(f"Allowed paths: {allowed}", flush=True)
    return allowed