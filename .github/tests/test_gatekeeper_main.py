import json
import tempfile
from pathlib import Path
from unittest import mock

from _test_helpers import (
    assert_exits,
    find_test_permissions_fixture,
    make_payload,
    populate_temp_repo,
    temporary_env,
)
from policy_config import (  # noqa: E402
    PERMISSIONS_REL_PATH,
    PERMISSIONS_SCHEMA_REL_PATH,
    SUBMISSION_SCHEMA_REL_PATH,
)
import submission_common  # noqa: E402
import validate_cpe_submission as gatekeeper  # noqa: E402


def run_tests():
    fixture_path = find_test_permissions_fixture()
    valid_perms_text = fixture_path.read_text(encoding="utf-8")

    head_sha = "1" * 40
    blob_sha = "2" * 40
    filename = "cpe/microsoft/2026-12-16-win11.json"
    blob_bytes = json.dumps(
        make_payload(
            cpe_name="cpe:2.3:o:microsoft:windows_11:24h2:*:*:*:*:*:*:*",
            title="Windows 11",
        )
    ).encode("utf-8")

    pr_payload = {
        "head": {"sha": head_sha, "repo": {"full_name": "acme/nvd_submissions_test_e1a"}},
        "changed_files": 1,
    }
    tree_map = {
        filename: {"type": "blob", "mode": "100644", "sha": blob_sha, "size": len(blob_bytes)}
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_repo = populate_temp_repo(Path(tmpdir), valid_perms_text)

        with temporary_env(
            {
                "PR_AUTHOR": "JaneDoe",
                "PR_NUMBER": "42",
                "GITHUB_REPOSITORY": "acme/nvd_submissions_test_e1a",
                "PR_HEAD_SHA": head_sha,
            }
        ):
            with (
                mock.patch.object(submission_common, "verify_author", return_value=["cpe/microsoft/"]),
                mock.patch.object(submission_common, "fetch_pr", return_value=pr_payload),
                mock.patch.object(submission_common, "verify_pr"),
                mock.patch.object(
                    submission_common,
                    "github_api",
                    return_value=[[{"filename": filename, "status": "added", "sha": blob_sha}]],
                ),
                mock.patch.object(submission_common, "get_tree", return_value=tree_map),
                mock.patch.object(submission_common, "fetch_blob", return_value=blob_bytes),
            ):
                gatekeeper.main(repo_root=tmp_repo)

            short_tree = {
                filename: {"type": "blob", "mode": "100644", "sha": blob_sha, "size": len(blob_bytes) + 10}
            }
            with (
                mock.patch.object(submission_common, "verify_author", return_value=["cpe/microsoft/"]),
                mock.patch.object(submission_common, "fetch_pr", return_value=pr_payload),
                mock.patch.object(submission_common, "verify_pr"),
                mock.patch.object(
                    submission_common,
                    "github_api",
                    return_value=[{"filename": filename, "status": "added", "sha": blob_sha}],
                ),
                mock.patch.object(submission_common, "get_tree", return_value=short_tree),
                mock.patch.object(submission_common, "fetch_blob", return_value=blob_bytes),
            ):
                assert_exits(gatekeeper.main, repo_root=tmp_repo, label="file size mismatch in main()")

    broken_cases = [
        (
            "broken permissions YAML syntax",
            "folders:\n  cpe/microsoft/:\n    submitters: [unclosed\n",
            None,
            None,
            PERMISSIONS_REL_PATH,
        ),
        (
            "broken permissions schema violation",
            "folders:\n  cpe/microsoft/:\n    allowed_vendors: ['*']\n    allowed_products: ['*']\n    submitters: ['janedoe']\n",
            None,
            None,
            PERMISSIONS_REL_PATH,
        ),
        (
            "broken permissions schema JSON",
            valid_perms_text,
            "{not valid json",
            None,
            PERMISSIONS_SCHEMA_REL_PATH,
        ),
        (
            "broken submission schema JSON",
            valid_perms_text,
            None,
            "{not valid json",
            SUBMISSION_SCHEMA_REL_PATH,
        ),
    ]

    with temporary_env(
        {
            "PR_AUTHOR": "JaneDoe",
            "PR_NUMBER": "42",
            "GITHUB_REPOSITORY": "acme/nvd_submissions_test_e1a",
            "PR_HEAD_SHA": head_sha,
        }
    ):
        for label, perms_txt, perm_schema_txt, sub_schema_txt, target_rel_path in broken_cases:
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_repo = populate_temp_repo(
                    Path(tmpdir),
                    permissions_text=perms_txt,
                    perm_schema_text=perm_schema_txt,
                    sub_schema_text=sub_schema_txt,
                )
                with (
                    mock.patch.object(submission_common, "verify_author", return_value=["cpe/microsoft/"]),
                    mock.patch.object(submission_common, "fetch_pr", return_value=pr_payload),
                    mock.patch.object(submission_common, "verify_pr"),
                    mock.patch.object(
                        submission_common,
                        "github_api",
                        return_value=[[{"filename": filename, "status": "added", "sha": blob_sha}]],
                    ),
                    mock.patch.object(submission_common, "get_tree", return_value=tree_map),
                    mock.patch.object(submission_common, "fetch_blob", return_value=blob_bytes),
                ):
                    assert_exits(
                        gatekeeper.main,
                        repo_root=tmp_repo,
                        label=f"gatekeeper.main with {label} ({target_rel_path})",
                    )

    with temporary_env({"PR_AUTHOR": None}):
        assert_exits(gatekeeper.main, label="missing required env var")

    print("Gatekeeper main orchestration tests passed.")


if __name__ == "__main__":
    run_tests()