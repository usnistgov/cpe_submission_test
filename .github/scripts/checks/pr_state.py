import json
import subprocess

from policy_config import DEFAULT_BASE_REF


def github_api(endpoint: str, paginate: bool = False):
    """Call GitHub API via gh CLI.

    Args:
        endpoint: API endpoint path
        paginate: If True, use --paginate --slurp

    Returns:
        Parsed JSON response
    """
    cmd = ["gh", "api"]
    if paginate:
        cmd += ["--paginate", "--slurp"]
    cmd.append(endpoint)

    try:
        output = subprocess.check_output(cmd, text=True)
        return json.loads(output)
    except (subprocess.CalledProcessError, json.JSONDecodeError, OSError) as exc:
        raise SystemExit(f"ERROR: GitHub API request failed for '{endpoint}': {exc}") from exc


def fetch_pr(repository: str, pr_number: str | int) -> dict:
    """Fetch PR metadata from GitHub API."""
    pr = github_api(f"repos/{repository}/pulls/{pr_number}")
    if not isinstance(pr, dict):
        raise SystemExit(f"ERROR: Unexpected PR response for #{pr_number}: {pr}")
    return pr


def verify_pr(pr: dict, head_sha: str, base_ref: str = DEFAULT_BASE_REF) -> dict:
    """Verify PR has not changed and targets correct branch.

    Args:
        pr: PR metadata dict
        head_sha: Expected head SHA
        base_ref: Expected base branch

    Exits if PR changed, branch invalid, or PR not open.
    """
    if not isinstance(pr, dict):
        raise SystemExit("ERROR: Invalid pull request payload.")

    head_sha_actual = ((pr.get("head") or {}).get("sha")) if isinstance(pr.get("head"), dict) else None
    base_ref_actual = ((pr.get("base") or {}).get("ref")) if isinstance(pr.get("base"), dict) else None
    state_actual = pr.get("state")

    if head_sha_actual != head_sha:
        raise SystemExit("ERROR: Pull request changed during validation.")
    if base_ref_actual != base_ref:
        raise SystemExit("ERROR: Invalid target branch.")
    if state_actual != "open":
        raise SystemExit("ERROR: Pull request is not open.")
    return pr