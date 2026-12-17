import os
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from checks.file_integrity import fetch_blob, get_tree, verify_entry  # noqa: E402
from checks.path_policy import verify_changed_files  # noqa: E402
from checks.permissions import load_permissions, verify_author  # noqa: E402
from checks.pr_state import fetch_pr, github_api, verify_pr  # noqa: E402
from checks.schema_validate import load_schema, validate_content  # noqa: E402
from policy_config import CPE_PATTERN, REPO_ROOT_MARKERS  # noqa: E402


def find_repo_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in REPO_ROOT_MARKERS):
            return candidate
    raise FileNotFoundError(
        f"Could not locate repository root ({', '.join(REPO_ROOT_MARKERS)} not found)."
    )


def parse_cpe_vendor_product(cpe_name: str) -> tuple[str, str, str]:
    """Parse part, vendor and product from CPE 2.3 formatted string."""
    if not isinstance(cpe_name, str):
        raise SystemExit(f"ERROR: Invalid CPE 2.3 name format: {cpe_name}")

    m = CPE_PATTERN.match(cpe_name)
    if not m:
        raise SystemExit(f"ERROR: Invalid CPE 2.3 name format: {cpe_name}")

    raw_part, raw_vendor, raw_product = m.group(1), m.group(2), m.group(3)
    for label, raw_val in (("vendor", raw_vendor), ("product", raw_product)):
        # Reject an unescaped trailing backslash (odd number of trailing backslashes)
        trailing_slashes = len(raw_val) - len(raw_val.rstrip("\\"))
        if trailing_slashes % 2 == 1:
            raise SystemExit(f"ERROR: Malformed trailing escape in CPE {label}: {cpe_name}")

    part = raw_part.lower()
    vendor, product = raw_vendor.lower(), raw_product.lower()
    if vendor in {"*", "-"} or product in {"*", "-"}:
        raise SystemExit(f"ERROR: Wildcard/NA vendor or product not allowed in submission: {cpe_name}")
    return part, vendor, product


def verify_cpe_content(
    doc: dict,
    folder_prefix: str,
    actor: str,
    permissions: dict,
) -> None:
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
    # Validate allowed_parts: either '*' alone or subset of a/h/o, not mixed
    if "*" in allowed_parts:
        if allowed_parts != {"*"}:
            raise SystemExit(f"ERROR: Folder '{folder_prefix}' allowed_parts cannot mix '*' with specific parts.")
        parts_allowed = None  # wildcard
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
    actor = os.environ.get("PR_AUTHOR")
    pr_number = os.environ.get("PR_NUMBER")
    repository = os.environ.get("GITHUB_REPOSITORY")
    head_sha = os.environ.get("PR_HEAD_SHA")
    if not all([actor, pr_number, repository, head_sha]):
        raise SystemExit(
            "ERROR: Missing required environment variables: PR_AUTHOR, PR_NUMBER, GITHUB_REPOSITORY, PR_HEAD_SHA"
        )

    root = (repo_root or find_repo_root(SCRIPTS_DIR)).resolve()
    permissions = load_permissions(root)
    allowed_prefixes = verify_author(actor, permissions)

    pr = fetch_pr(repository, pr_number)
    verify_pr(pr, head_sha)

    head_repo_info = (pr.get("head") or {}).get("repo") or {}
    head_repo = head_repo_info.get("full_name")
    if not head_repo:
        raise SystemExit("ERROR: PR head repository is unavailable (fork may have been deleted).")

    pr_changed_count = pr.get("changed_files")
    if isinstance(pr_changed_count, bool) or not isinstance(pr_changed_count, int):
        raise SystemExit("ERROR: Invalid or missing 'changed_files' count on PR.")

    files_response = github_api(f"repos/{repository}/pulls/{pr_number}/files", paginate=True)
    if not isinstance(files_response, list):
        raise SystemExit(f"ERROR: Unexpected response when listing PR files: {files_response}")

    # `gh api --paginate --slurp` returns a list of pages (list of lists)
    if files_response and isinstance(files_response[0], list):
        changed_files = [item for page in files_response for item in page]
    else:
        changed_files = files_response

    if not all(isinstance(item, dict) for item in changed_files):
        raise SystemExit(f"ERROR: Malformed PR file entries returned: {changed_files}")

    verify_changed_files(changed_files, allowed_prefixes, pr_changed_count, submitter=actor)

    tree_map = get_tree(head_repo, head_sha)
    validator = load_schema(root)

    for file_item in changed_files:
        filename = file_item.get("filename")
        if not isinstance(filename, str) or not filename:
            raise SystemExit(f"ERROR: Missing filename in PR file entry: {file_item}")

        matching = [pref for pref in allowed_prefixes if filename.startswith(pref)]
        if not matching:
            raise SystemExit(f"ERROR: File {filename} not under allowed prefix")
        folder_prefix = max(matching, key=len)

        entry = tree_map.get(filename)
        if not entry:
            raise SystemExit(f"ERROR: File missing from PR head: {filename}")

        verify_entry(filename, entry, file_item.get("sha"))
        content = fetch_blob(head_repo, entry["sha"])
        if len(content) != entry["size"]:
            raise SystemExit(f"ERROR: File size mismatch: {filename}")

        doc = validate_content(content, validator, filename)
        verify_cpe_content(doc, folder_prefix, actor, permissions)

    pr2 = fetch_pr(repository, pr_number)
    verify_pr(pr2, head_sha)

    print("All submission validation checks passed.")


if __name__ == "__main__":
    main()