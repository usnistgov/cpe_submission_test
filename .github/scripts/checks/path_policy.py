from policy_config import MAX_FILES_PER_PR, SAFE_BASENAME_RE


def verify_changed_files(
    changed_files: list[dict],
    allowed_prefixes: list[str] | set[str],
    pr_changed_files_count: int,
    submitter: str | None = None,
) -> None:
    """Validate changed files are added JSON files directly under allowed prefixes."""
    if not isinstance(changed_files, list) or not changed_files:
        raise SystemExit("ERROR: No changed files found.")
    if len(changed_files) != pr_changed_files_count:
        raise SystemExit("ERROR: Incomplete changed-file list.")
    if len(changed_files) > MAX_FILES_PER_PR:
        raise SystemExit(
            f"ERROR: PR modifies {len(changed_files)} files; maximum allowed per PR is {MAX_FILES_PER_PR}."
        )

    prefixes = [p for p in (allowed_prefixes or []) if isinstance(p, str) and p]
    if not prefixes:
        raise SystemExit("ERROR: No allowed folder prefixes configured.")

    for entry in changed_files:
        if not isinstance(entry, dict):
            raise SystemExit(f"ERROR: Malformed changed file entry: {entry}")

        filename = entry.get("filename")
        status = entry.get("status")
        if not isinstance(filename, str) or not filename or not isinstance(status, str) or not status:
            raise SystemExit(f"ERROR: Missing filename or status in PR file entry: {entry}")

        matching_prefixes = [p for p in prefixes if filename.startswith(p)]
        if not matching_prefixes:
            who = f" for user '{submitter}'" if submitter else ""
            raise SystemExit(
                f"ERROR: Unauthorized path: {filename}{who} (allowed prefixes: {sorted(prefixes)})"
            )

        print(f"Checking: {filename} ({status})", flush=True)

        prefix = max(matching_prefixes, key=len)
        relative_name = filename[len(prefix) :]
        # Allow README.md (admin-controlled via CODEOWNERS) or flat non-hidden .json files
        is_readme = relative_name == "README.md"
        if "/" in relative_name or ".." in relative_name or (
            not is_readme and not SAFE_BASENAME_RE.match(relative_name)
        ):
            raise SystemExit(
                f"ERROR: Invalid filename '{filename}'. Must be a flat, non-hidden .json file or README.md directly under '{prefix}'."
            )

        if status != "added":
            raise SystemExit(
                f"ERROR: Unauthorized operation '{status}' on {filename} (only 'added' is allowed)."
            )