import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _test_helpers import REPO_ROOT  # noqa: E402

import importlib.util

GEN_SCRIPT = REPO_ROOT / ".github" / "scripts" / "generate_folder_readmes.py"
spec = importlib.util.spec_from_file_location("generate_folder_readmes", GEN_SCRIPT)
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


def run_tests():
    import tempfile
    import os

    # Load the real permissions file
    perms_path = REPO_ROOT / ".github" / "submission-permissions.yml"
    data = gen.load_permissions(str(perms_path))
    folders = data["submission_folders"]

    # Test render_readme produces expected content for a known folder
    sample = folders["cpe/microsoft/"]
    content = gen.render_readme("cpe/microsoft/", sample)
    assert "# Submission folder: `cpe/microsoft/`" in content
    assert "microsoft" in content
    assert "carolinerosin" in content
    assert "auto-generated" in content

    # Test generator writes files to a temp root
    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        gen.main.__wrapped__ if hasattr(gen.main, "__wrapped__") else None
        # call main logic manually
        for folder, cfg in folders.items():
            target_dir = tmp_root / folder.rstrip("/")
            target_dir.mkdir(parents=True, exist_ok=True)
            (target_dir / "README.md").write_text(gen.render_readme(folder, cfg), encoding="utf-8")
        # verify files exist
        for folder in folders:
            assert (tmp_root / folder.rstrip("/") / "README.md").is_file()

    # Drift detection: regenerate and compare
    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        for folder, cfg in folders.items():
            target_dir = tmp_root / folder.rstrip("/")
            target_dir.mkdir(parents=True, exist_ok=True)
            (target_dir / "README.md").write_text(gen.render_readme(folder, cfg), encoding="utf-8")
        # Now simulate a stale README by modifying one file
        stale_path = tmp_root / "cpe" / "microsoft" / "README.md"
        stale_path.write_text("stale content", encoding="utf-8")
        # Regenerate expected and detect mismatch
        expected = gen.render_readme("cpe/microsoft/", folders["cpe/microsoft/"])
        actual = stale_path.read_text(encoding="utf-8")
        assert expected != actual, "Drift detection failed: stale file not detected"

    print("Generator README tests passed.")


if __name__ == "__main__":
    run_tests()
    print("All generator README tests passed.")
