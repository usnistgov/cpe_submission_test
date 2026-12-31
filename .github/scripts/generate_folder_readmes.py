"""Generate per-folder README.md files from submission-permissions.yml.

Usage:
    python .github/scripts/generate_folder_readmes.py [--permissions PATH] [--root PATH]

The generated README.md files are documentation only and are not used for validation.
"""
import argparse
import os
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    print("ERROR: PyYAML is required.", file=sys.stderr)
    sys.exit(1)


def load_permissions(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def render_readme(folder: str, cfg: dict) -> str:
    vendors = cfg.get("allowed_vendors", [])
    products = cfg.get("allowed_products", [])
    parts = cfg.get("allowed_parts", [])
    submitters = cfg.get("submitters", [])
    lines = [
        f"# Submission folder: `{folder}`",
        "",
        "This folder is managed by the NVD CPE submission gatekeeper.",
        "Only `.json` submission files may be added here.",
        "",
        "## Allowed scope",
        "",
        f"- **Vendors:** {', '.join(vendors) if vendors else '(none)'}",
        f"- **Products:** {', '.join(products) if products else '(none)'}",
        f"- **Parts:** {', '.join(parts) if parts else '(none)'}",
        "",
        "## Authorized submitters",
        "",
    ]
    if submitters:
        for s in submitters:
            lines.append(f"- `{s}`")
    else:
        lines.append("(none)")
    lines.append("")
    lines.append("Do not edit this README.md; it is auto-generated.")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--permissions", default=".github/submission-permissions.yml")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()

    data = load_permissions(args.permissions)
    folders = data.get("submission_folders") or {}
    if not isinstance(folders, dict):
        print("ERROR: submission_folders must be a mapping.", file=sys.stderr)
        return 1

    root = os.path.abspath(args.root)
    for folder, cfg in folders.items():
        if not isinstance(cfg, dict):
            continue
        target_dir = os.path.join(root, folder.rstrip("/"))
        os.makedirs(target_dir, exist_ok=True)
        readme_path = os.path.join(target_dir, "README.md")
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(render_readme(folder, cfg))
        print(f"Wrote {readme_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
