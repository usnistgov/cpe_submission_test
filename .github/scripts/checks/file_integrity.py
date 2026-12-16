import base64
import binascii
import json
import subprocess

from policy_config import MAX_FILE_SIZE


def github_api(endpoint: str):
    """Call GitHub API via gh CLI and return parsed JSON."""
    try:
        output = subprocess.check_output(["gh", "api", endpoint], text=True)
        return json.loads(output)
    except (subprocess.CalledProcessError, json.JSONDecodeError, OSError) as exc:
        raise SystemExit(f"ERROR: GitHub API request failed for '{endpoint}': {exc}") from exc


def get_tree(repository: str, head_sha: str) -> dict[str, dict]:
    """Fetch recursive tree for head SHA and return path-to-entry map."""
    tree = github_api(f"repos/{repository}/git/trees/{head_sha}?recursive=1")
    if not isinstance(tree, dict):
        raise SystemExit(f"ERROR: Unexpected tree response for {head_sha}.")
    if tree.get("truncated"):
        raise SystemExit("ERROR: Incomplete PR head tree.")

    entries = tree.get("tree")
    if not isinstance(entries, list):
        raise SystemExit(f"ERROR: Malformed tree entries for {head_sha}.")

    result: dict[str, dict] = {}
    for entry in entries:
        if isinstance(entry, dict) and isinstance(entry.get("path"), str):
            result[entry["path"]] = entry
    return result


def fetch_blob(repository: str, sha: str) -> bytes:
    """Fetch blob content and decode from base64."""
    blob = github_api(f"repos/{repository}/git/blobs/{sha}")
    if not isinstance(blob, dict):
        raise SystemExit(f"ERROR: Unexpected blob response for {sha}.")
    if blob.get("encoding") != "base64":
        raise SystemExit(f"ERROR: Unsupported file encoding for {sha}")

    raw_content = blob.get("content")
    if not isinstance(raw_content, str):
        raise SystemExit(f"ERROR: Missing or invalid base64 content for {sha}")

    try:
        # GitHub API often inserts newlines into base64 strings; validate=True after stripping newlines
        cleaned = "".join(raw_content.splitlines())
        return base64.b64decode(cleaned, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise SystemExit(f"ERROR: Failed to decode base64 blob for {sha}: {exc}") from exc


def verify_entry(filename: str, entry: dict, file_sha: str | None) -> dict:
    """Verify tree entry is a regular file, SHA matches, and size is within limit."""
    if not isinstance(entry, dict):
        raise SystemExit(f"ERROR: Invalid tree entry for {filename}")
    if entry.get("type") != "blob" or entry.get("mode") != "100644":
        raise SystemExit(f"ERROR: Not a regular non-executable file: {filename}")
    if not file_sha or entry.get("sha") != file_sha:
        raise SystemExit(f"ERROR: File SHA mismatch: {filename}")

    size = entry.get("size")
    if isinstance(size, bool) or not isinstance(size, int) or size < 0:
        raise SystemExit(f"ERROR: Invalid file size in tree entry for {filename}")
    if size > MAX_FILE_SIZE:
        raise SystemExit(f"ERROR: File exceeds size limit: {filename}")

    return entry