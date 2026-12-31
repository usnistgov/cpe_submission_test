import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import test_config_gatekeeper_main  # noqa: E402
import test_config_submission_schema  # noqa: E402
import test_config_validator  # noqa: E402
import test_gatekeeper_main  # noqa: E402
import test_generate_readmes  # noqa: E402
import test_policy_and_checks  # noqa: E402


def main() -> None:
    test_policy_and_checks.run_tests()
    test_config_validator.run_tests()
    test_config_submission_schema.run_tests()
    test_gatekeeper_main.run_tests()
    test_config_gatekeeper_main.run_tests()
    test_generate_readmes.run_tests()
    print("All split test suites passed.")


if __name__ == "__main__":
    main()