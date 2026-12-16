import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker, SchemaError

from policy_config import SUBMISSION_SCHEMA_REL_PATH


def load_schema(repo_root: Path) -> Draft202012Validator:
    """Load CPE submission JSON Schema and return validator."""
    root = Path(repo_root)
    schema_path = root / SUBMISSION_SCHEMA_REL_PATH

    try:
        with schema_path.open(encoding="utf-8") as f:
            schema = json.load(f)
        Draft202012Validator.check_schema(schema)
    except (OSError, json.JSONDecodeError, SchemaError) as exc:
        raise SystemExit(
            f"ERROR: Failed to load or validate submission schema '{SUBMISSION_SCHEMA_REL_PATH}': {exc}"
        ) from exc

    return Draft202012Validator(schema, format_checker=FormatChecker())


def reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Object pairs hook to reject duplicate JSON keys."""
    result: dict[str, object] = {}
    for k, v in pairs:
        if k in result:
            raise ValueError(f"Duplicate JSON key: {k}")
        result[k] = v
    return result


def validate_content(
    content_bytes: bytes,
    validator: Draft202012Validator,
    filename: str,
) -> dict:
    """Validate JSON content against CPE submission schema and return parsed dict."""
    if not isinstance(content_bytes, (bytes, bytearray)):
        raise SystemExit(f"ERROR: Invalid raw content type for {filename}.")

    try:
        decoded = bytes(content_bytes).decode("utf-8")
        doc = json.loads(decoded, object_pairs_hook=reject_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise SystemExit(f"ERROR: Invalid JSON in {filename}: {exc}") from exc

    if not isinstance(doc, dict):
        raise SystemExit(f"ERROR: Submission JSON in {filename} must be a JSON object.")

    errors = list(validator.iter_errors(doc))
    if errors:
        print(f"Schema validation failed for {filename}:", flush=True)
        for e in errors:
            path = "/".join(map(str, e.absolute_path)) or "/"
            print(f"  {path}: {e.message}", flush=True)
        raise SystemExit(1)

    print(f"JSON schema validation passed: {filename}", flush=True)
    return doc