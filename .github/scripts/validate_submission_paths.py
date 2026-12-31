import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from submission_common import collect_submission_files  # noqa: E402

# Reuse lower-level helpers directly for a path-only check.
from checks.permissions import load_permissions, verify_author  # noqa: E402
from checks.path_policy import verify_changed_files  # noqa: E402
from checks.pr_state import fetch_pr, verify_pr, github_api  # noqa: E402
from policy_config import REPO_ROOT_MARKERS  # noqa: E402


def find_repo_root(start=None):
    from submission_common import find_repo_root as f
    return f(start)


def main(repo_root=None):
    import os
    actor = os.environ.get("PR_AUTHOR")
    pr_number = os.environ.get("PR_NUMBER")
    repository = os.environ.get("GITHUB_REPOSITORY")
    head_sha = os.environ.get("PR_HEAD_SHA")
    if not all([actor, pr_number, repository, head_sha]):
        raise SystemExit(
            "ERROR: Missing required environment variables: PR_AUTHOR, PR_NUMBER, GITHUB_REPOSITORY, PR_HEAD_SHA"
        )

    root = (repo_root or find_repo_root()).resolve()
    permissions = load_permissions(root)
    allowed = verify_author(actor, permissions)

    pr = fetch_pr(repository, pr_number)
    verify_pr(pr, head_sha)

    files_response = github_api(f"repos/{repository}/pulls/{pr_number}/files", paginate=True)
    if isinstance(files_response, list) and files_response and isinstance(files_response[0], list):
        changed_files = [item for page in files_response for item in page]
    else:
        changed_files = files_response if isinstance(files_response, list) else []
    if not all(isinstance(x, dict) for x in changed_files):
        raise SystemExit(f"ERROR: Malformed PR file entries: {changed_files}")

    pr_changed_count = pr.get("changed_files")
    verify_changed_files(changed_files, allowed, pr_changed_count, submitter=actor)

    pr2 = fetch_pr(repository, pr_number)
    verify_pr(pr2, head_sha)
    print("Path policy check passed.")


if __name__ == "__main__":
    main()
