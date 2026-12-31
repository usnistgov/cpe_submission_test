import os
import sys
from pathlib import Path

import yaml

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from checks.file_integrity import fetch_blob, get_tree, verify_entry  # noqa: E402
from checks.path_policy import verify_changed_files  # noqa: E402
from checks.permissions import load_permissions, verify_author  # noqa: E402
from checks.pr_state import fetch_pr, github_api, verify_pr  # noqa: E402
from policy_config import PERMISSIONS_REL_PATH, REPO_ROOT_MARKERS  # noqa: E402


def find_repo_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in REPO_ROOT_MARKERS):
            return candidate
    raise FileNotFoundError("Could not locate repository root.")


def require_env() -> dict:
    actor = os.environ.get("PR_AUTHOR")
    pr_number = os.environ.get("PR_NUMBER")
    repository = os.environ.get("GITHUB_REPOSITORY")
    head_sha = os.environ.get("PR_HEAD_SHA")
    if not all([actor, pr_number, repository, head_sha]):
        raise SystemExit(
            "ERROR: Missing required environment variables: PR_AUTHOR, PR_NUMBER, GITHUB_REPOSITORY, PR_HEAD_SHA"
        )
    return {
        "actor": actor,
        "pr_number": pr_number,
        "repository": repository,
        "head_sha": head_sha,
    }


def collect_submission_files(submission_type: str, repo_root: Path | None = None):
    """Common PR/file collection for a submission type.

    Submission type is determined by the ``submission_type`` field on each
    permission folder entry, not by a hardcoded folder name. Returns
    (root, actor, permissions, allowed_prefixes, files) where files is a list
    of (filename, folder_prefix, content_bytes). Returns None if there are no
    authorized folders of the requested type.
    """
    env = require_env()
    actor = env["actor"]
    pr_number = env["pr_number"]
    repository = env["repository"]
    head_sha = env["head_sha"]

    root = (repo_root or find_repo_root(SCRIPTS_DIR)).resolve()
    permissions = load_permissions(root)
    allowed_all = verify_author(actor, permissions)

    # Determine configured root folders for this submission type.
    try:
        raw = yaml.safe_load((root / PERMISSIONS_REL_PATH).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise SystemExit(f"ERROR: Failed to load permissions YAML: {exc}") from exc
    roots = raw.get("submission_root_folders") if isinstance(raw, dict) else None
    if not isinstance(roots, dict):
        roots = {}
    target_roots = set()
    for label, info in roots.items():
        if isinstance(info, dict) and info.get("submission_type") == submission_type:
            path = info.get("path")
            if isinstance(path, str) and path.strip():
                target_roots.add(path.strip().strip("/").split("/", 1)[0])
    if not target_roots:
        # Backward-compatible defaults
        defaults = {"cpe": "cpe", "configuration": "configuration"}
        if submission_type in defaults:
            target_roots.add(defaults[submission_type])

    allowed_prefixes = []
    for folder in allowed_all:
        top = folder.strip("/").split("/", 1)[0] if isinstance(folder, str) else ""
        if top in target_roots:
            allowed_prefixes.append(folder)

    if not allowed_prefixes:
        print(f"No authorized folders for submission type '{submission_type}'; skipping.")
        return None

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
    if files_response and isinstance(files_response[0], list):
        changed_files = [item for page in files_response for item in page]
    else:
        changed_files = files_response
    if not all(isinstance(item, dict) for item in changed_files):
        raise SystemExit(f"ERROR: Malformed PR file entries returned: {changed_files}")

    relevant = [
        cf for cf in changed_files
        if isinstance(cf, dict)
        and isinstance(cf.get("filename"), str)
        and any(cf["filename"].startswith(p) for p in allowed_prefixes)
    ]

    if relevant:
        verify_changed_files(relevant, allowed_prefixes, len(relevant), submitter=actor)

    tree_map = get_tree(head_repo, head_sha)
    collected = []
    for file_item in relevant:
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

        collected.append((filename, folder_prefix, content))

    pr2 = fetch_pr(repository, pr_number)
    verify_pr(pr2, head_sha)

    return root, actor, permissions, allowed_prefixes, collected
