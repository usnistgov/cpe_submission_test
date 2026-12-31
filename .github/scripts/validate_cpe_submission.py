import os
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from checks.schema_validate import load_schema, validate_content  # noqa: E402
from policy_config import REPO_ROOT_MARKERS  # noqa: E402
from submission_common import collect_submission_files, find_repo_root  # noqa: E402

# Re-export for tests/back-compat
__all__ = ["parse_cpe_vendor_product", "verify_cpe_content", "main"]


def parse_cpe_vendor_product(cpe_name: str) -> tuple[str, str, str]:
    """Parse part, vendor and product from CPE 2.3 formatted string."""
    from policy_config import CPE_NAME_PREFIX_PATTERN

    if not isinstance(cpe_name, str):
        raise SystemExit(f"ERROR: Invalid CPE 2.3 name format: {cpe_name}")

    m = CPE_NAME_PREFIX_PATTERN.match(cpe_name)
    if not m:
        raise SystemExit(f"ERROR: Invalid CPE 2.3 name format: {cpe_name}")

    raw_part, raw_vendor, raw_product = m.group(1), m.group(2), m.group(3)
    for label, raw_val in (("vendor", raw_vendor), ("product", raw_product)):
        trailing_slashes = len(raw_val) - len(raw_val.rstrip("\\"))
        if trailing_slashes % 2 == 1:
            raise SystemExit(f"ERROR: Malformed trailing escape in CPE {label}: {cpe_name}")

    part = raw_part.lower()
    vendor, product = raw_vendor.lower(), raw_product.lower()
    if vendor in {"*", "-"} or product in {"*", "-"}:
        raise SystemExit(f"ERROR: Wildcard/NA vendor or product not allowed in submission: {cpe_name}")
    return part, vendor, product


def verify_cpe_content(doc, folder_prefix, actor, permissions):
    """Validate parsed CPE JSON document against single-vendor and single-product folder rules."""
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

    products = doc.get("products")
    if not isinstance(products, list) or not products:
        raise SystemExit("ERROR: Submission must contain a non-empty 'products' list.")

    for prod in products:
        cpe_obj = prod.get("cpe") if isinstance(prod, dict) else None
        cpe_name = cpe_obj.get("cpeName") if isinstance(cpe_obj, dict) else None
        if not cpe_name or not isinstance(cpe_name, str):
            raise SystemExit("ERROR: cpeName missing or invalid in submission.")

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
    collected = collect_submission_files("cpe", repo_root)
    if collected is None:
        return

    root, actor, permissions, allowed_prefixes, files = collected
    if not files:
        print("No CPE submission files found in PR; skipping.")
        return

    validator = load_schema(root)

    for filename, folder_prefix, content in files:
        doc = validate_content(content, validator, filename)
        verify_cpe_content(doc, folder_prefix, actor, permissions)

    print("All submission validation checks passed.")


if __name__ == "__main__":
    main()
