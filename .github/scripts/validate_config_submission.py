import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from jsonschema import Draft202012Validator, FormatChecker  # noqa: E402
from policy_config import (  # noqa: E402
    CONFIG_SUBMISSION_SCHEMA_REL_PATH,
)
from submission_common import collect_submission_files  # noqa: E402
from validate_cpe_submission import parse_cpe_vendor_product  # noqa: E402


def load_config_schema(repo_root: Path) -> Draft202012Validator:
    schema_path = repo_root / CONFIG_SUBMISSION_SCHEMA_REL_PATH
    try:
        with schema_path.open(encoding="utf-8") as f:
            schema = json.load(f)
        Draft202012Validator.check_schema(schema)
    except (OSError, json.JSONDecodeError, Exception) as exc:
        raise SystemExit(
            f"ERROR: Failed to load or validate config submission schema '{CONFIG_SUBMISSION_SCHEMA_REL_PATH}': {exc}"
        ) from exc
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _collect_criteria(doc) -> list[str]:
    found: list[str] = []

    def walk(obj):
        if isinstance(obj, dict):
            if isinstance(obj.get("criteria"), str):
                found.append(obj["criteria"])
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    walk(doc)
    return found


def verify_config_content(doc, folder_prefix, actor, permissions):
    """Validate a Config submission against folder vendor/product/part rules."""
    if not isinstance(doc, dict) or not isinstance(permissions, dict):
        raise SystemExit("ERROR: Invalid submission document or permissions structure.")

    rule = permissions.get(folder_prefix)
    if not isinstance(rule, dict):
        raise SystemExit(f"ERROR: No folder rule defined for '{folder_prefix}'")

    allowed_submitters = {str(s).lower() for s in (rule.get("submitters") or [])}
    if (actor or "").lower() not in allowed_submitters:
        raise SystemExit(f"ERROR: User '{actor}' not authorized for folder '{folder_prefix}'")

    raw_vendors = rule.get("allowed_vendors")
    raw_products = rule.get("allowed_products")
    raw_parts = rule.get("allowed_parts")

    if not isinstance(raw_vendors, list) or len(raw_vendors) != 1:
        raise SystemExit(f"ERROR: Folder '{folder_prefix}' must define exactly one allowed_vendor.")
    if not isinstance(raw_products, list) or len(raw_products) != 1:
        raise SystemExit(f"ERROR: Folder '{folder_prefix}' must define exactly one allowed_products entry.")
    if not isinstance(raw_parts, list) or len(raw_parts) < 1:
        raise SystemExit(f"ERROR: Folder '{folder_prefix}' must define at least one allowed_part.")

    expected_vendor = str(raw_vendors[0]).strip().lower()
    if not expected_vendor or expected_vendor in {"*", "-"}:
        raise SystemExit(f"ERROR: Invalid allowed_vendor '{raw_vendors[0]}' for folder '{folder_prefix}'.")

    expected_product = str(raw_products[0]).strip().lower()
    if not expected_product or expected_product == "-":
        raise SystemExit(f"ERROR: Invalid allowed_products entry for folder '{folder_prefix}'.")

    allowed_parts = {str(p).strip().lower() for p in raw_parts}
    if "*" in allowed_parts:
        if allowed_parts != {"*"}:
            raise SystemExit(f"ERROR: Folder '{folder_prefix}' allowed_parts cannot mix '*' with specific parts.")
        parts_allowed = None
    else:
        if not allowed_parts.issubset({"a", "h", "o"}):
            raise SystemExit(f"ERROR: Folder '{folder_prefix}' allowed_parts must be subset of a/h/o or '*' wildcard.")
        parts_allowed = allowed_parts

    criteria_list = _collect_criteria(doc)
    if not criteria_list:
        raise SystemExit("ERROR: Config submission must contain at least one cpeMatch.criteria.")

    for cpe_name in criteria_list:
        part, vendor, product = parse_cpe_vendor_product(cpe_name)
        if vendor != expected_vendor:
            raise SystemExit(
                f"ERROR: Vendor '{vendor}' does not match allowed vendor '{expected_vendor}' in folder '{folder_prefix}'."
            )
        if expected_product != "*" and product != expected_product:
            raise SystemExit(
                f"ERROR: Product '{product}' does not match allowed product '{expected_product}' in folder '{folder_prefix}'."
            )
        if parts_allowed is not None and part not in parts_allowed:
            raise SystemExit(
                f"ERROR: Part '{part}' does not match allowed parts {sorted(parts_allowed)} in folder '{folder_prefix}'."
            )

    print(f"Content permission check passed for folder {folder_prefix}")


def main(repo_root: Path | None = None) -> None:
    collected = collect_submission_files("configuration", repo_root)
    if collected is None:
        return

    root, actor, permissions, allowed_prefixes, files = collected
    if not files:
        print("No Config submission files found in PR; skipping.")
        return

    validator = load_config_schema(root)

    for filename, folder_prefix, content in files:
        try:
            decoded = content.decode("utf-8")
            doc = json.loads(decoded)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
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

        verify_config_content(doc, folder_prefix, actor, permissions)

    print("All config submission validation checks passed.")


if __name__ == "__main__":
    main()
