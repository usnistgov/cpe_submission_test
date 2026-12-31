import re
from pathlib import Path

# --- Tunable submission & validation policies ---

# Matches a single .json filename (no subdirectory slashes) that does not start
# with a dot (such as hidden/dotfile entries like ".hidden.json"), case-insensitively.
SAFE_BASENAME_RE = re.compile(r"^(?!\.)[^/]+\.json$", re.IGNORECASE)

# Matches a CPE 2.3 formatted string prefix and captures three leading components:
#   - Group 1: part component ("a", "h", or "o")
#   - Group 2: vendor component (allowing escaped colons "\:" within the field)
#   - Group 3: product component (allowing escaped colons "\:" within the field)
# Expects "cpe:2.3:" followed by part and colon delimiters.
# Prefix-only matcher: captures part, vendor and product from the leading
# ``cpe:2.3:part:vendor:product:`` portion of a CPE 2.3 name. It is NOT a
# full CPE validator; the JSON schemas enforce the complete 13-component shape.
CPE_NAME_PREFIX_PATTERN = re.compile(r"^cpe:2\.3:([aho]):((?:\\:|[^:])+):((?:\\:|[^:])+):")

# Maximum allowed size per submitted JSON file in bytes (1 MiB = 1,048,576 bytes)
# to prevent oversized payloads or memory spikes during validation.
MAX_FILE_SIZE = 1024 * 1024

# Maximum number of changed/submitted files permitted in a single pull request
# to keep PR reviews and gatekeeper checks bounded and predictable.
MAX_FILES_PER_PR = 50

# Default target/base branch for pull request comparisons and gatekeeper checks.
DEFAULT_BASE_REF = "working"

# --- Repository layout & root-detection markers ---

# Directory markers used to walk upward and locate the repository root when
# scripts or tests run from nested subdirectories or temporary test roots.
REPO_ROOT_MARKERS = (".git", ".github")

# Relative path from repository root to gatekeeper/validation scripts.
SCRIPTS_REL_PATH = Path(".github/scripts")

# Relative path from repository root to the folder and submitter permissions config.
PERMISSIONS_REL_PATH = Path(".github/submission-permissions.yml")

# Relative path from repository root to the JSON Schema for submission-permissions.yml.
PERMISSIONS_SCHEMA_REL_PATH = Path(".github/schemas/submission-permissions.schema.json")

# Relative path from repository root to the JSON Schema for CPE submission payloads.
SUBMISSION_SCHEMA_REL_PATH = Path(".github/schemas/cpe-submission.schema.json")

# Relative path from repository root to the JSON Schema for Config submission payloads.
CONFIG_SUBMISSION_SCHEMA_REL_PATH = Path(".github/schemas/config-submission.schema.json")