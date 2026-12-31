import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _test_helpers import REPO_ROOT  # noqa: E402

CONFIG_SCHEMA_REL = Path(".github/schemas/config-submission.schema.json")
EXAMPLE_REL = Path("examples/configuration-submission-example.json")


def load_config_schema() -> dict:
    with (REPO_ROOT / CONFIG_SCHEMA_REL).open(encoding="utf-8") as f:
        return json.load(f)


def run_tests():
    from jsonschema import Draft202012Validator, FormatChecker

    schema = load_config_schema()
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())

    # Valid example must pass
    example = json.loads((REPO_ROOT / EXAMPLE_REL).read_text(encoding="utf-8"))
    errors = list(validator.iter_errors(example))
    assert not errors, f"Config example failed schema validation: {errors}"

    # Helper to build a minimal valid doc with one cpeMatch
    def make_doc(criteria="cpe:2.3:o:apple:ios:16.0:*:*:*:*:*:*:*", **extra):
        cm = {"vulnerable": True, "criteria": criteria, "matchCriteriaId": "0"}
        cm.update(extra)
        return {
            "vuln": {
                "id": "CVE-2026-0001",
                "configurations": [
                    {
                        "negate": False,
                        "configTypeId": 1,
                        "nodes": [{"negate": False, "cpeMatch": [cm]}],
                    }
                ],
            }
        }

    # Valid minimal doc
    assert not list(validator.iter_errors(make_doc()))

    invalid_cases = [
        ("bad CVE id", {"vuln": {"id": "CVE-2026", "configurations": make_doc()["vuln"]["configurations"]}}),
        ("missing configurations", {"vuln": {"id": "CVE-2026-0001"}}),
        ("wildcard vendor in criteria", make_doc(criteria="cpe:2.3:o:*:ios:*:*:*:*:*:*:*")),
        ("wildcard product in criteria", make_doc(criteria="cpe:2.3:o:apple:*:*:*:*:*:*:*:*")),
        ("bad part in criteria", make_doc(criteria="cpe:2.3:z:apple:ios:*:*:*:*:*:*:*")),
        ("too few components", make_doc(criteria="cpe:2.3:o:apple:ios")),
        ("empty matchCriteriaId", make_doc(matchCriteriaId="")),
        ("missing vulnerable", None),
        ("empty version bound", make_doc(versionEndExcluding="")),
        ("version bound too long", make_doc(versionEndExcluding="x" * 257)),
    ]

    for label, doc in invalid_cases:
        if doc is None:
            doc = make_doc()
            del doc["vuln"]["configurations"][0]["nodes"][0]["cpeMatch"][0]["vulnerable"]
        errs = list(validator.iter_errors(doc))
        assert errs, f"Expected validation error for: {label}"

    # anyOf: node with operator but missing cpeMatch should fail
    bad_node = {
        "vuln": {
            "id": "CVE-2026-0001",
            "configurations": [
                {
                    "negate": False,
                    "configTypeId": 1,
                    "nodes": [{"operator": "OR", "negate": False}],
                }
            ],
        }
    }
    assert list(validator.iter_errors(bad_node)), "Expected error for node missing cpeMatch"

    print("Config submission schema tests passed.")


if __name__ == "__main__":
    run_tests()
