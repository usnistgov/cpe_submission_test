import json

from _test_helpers import (
    assert_exits,
    build_submission_validator,
    find_test_permissions_fixture,
    load_permissions_schema,
    load_test_permissions,
    make_payload,
)
from checks.file_integrity import MAX_FILE_SIZE, verify_entry  # noqa: E402
from checks.path_policy import verify_changed_files  # noqa: E402
from checks.permissions import verify_author  # noqa: E402
from checks.schema_validate import validate_content  # noqa: E402
import validate_cpe_submission as gatekeeper  # noqa: E402


def run_tests():
    perm_schema = load_permissions_schema()
    fixture_path = find_test_permissions_fixture()
    test_permissions = load_test_permissions(fixture_path, perm_schema)
    sub_validator = build_submission_validator()

    # 1. Valid submitters & folder lookup
    for user in ["JaneDoe", "marksmith", "sarahlee"]:
        allowed = verify_author(user, test_permissions)
        assert "cpe/microsoft/" in allowed

    oracle_allowed = verify_author("davidchen", test_permissions)
    assert "cpe/oracle_mysql/" in oracle_allowed
    assert "cpe/oracle_database/" in oracle_allowed

    # 2. Unauthorized author exits
    assert_exits(verify_author, "unauthorized_user", test_permissions, label="unauthorized user")

    # 3. Path policy checks
    verify_changed_files(
        [
            {"filename": "cpe/microsoft/2026-12-15-win10.json", "status": "added"},
            {"filename": "cpe/microsoft/_cpe_2026.json", "status": "added"},
            {"filename": "cpe/microsoft/-item.json", "status": "added"},
            {"filename": "cpe/microsoft/MyFile.JSON", "status": "added"},
            {"filename": "cpe/microsoft/README.md", "status": "added"},
        ],
        ["cpe/microsoft/"],
        5,
    )

    for bad_files, expected_count in [
        ([{"filename": "cpe/microsoft/2026-12-15-win10.json", "status": "modified"}], 1),
        ([{"filename": "cpe/microsoft/2026-12-15-win11..rc1.json", "status": "added"}], 1),
        ([{"filename": "cpe/microsoft/nested/win10.json", "status": "added"}], 1),
        ([{"filename": "cpe/microsoft/.hidden.json", "status": "added"}], 1),
        ([{"filename": "cpe/microsoft/.json", "status": "added"}], 1),
        ([{"filename": "cpe/microsoft/notes.txt", "status": "added"}], 1),
        ([{"filename": "cpe/microsoft/sub/../win10.json", "status": "added"}], 1),
        ([], 0),
    ]:
        assert_exits(
            verify_changed_files,
            bad_files,
            ["cpe/microsoft/"],
            expected_count,
            label=f"bad files {bad_files}",
        )

    assert_exits(
        verify_changed_files,
        [{"filename": "cpe/microsoft/win10.json", "status": "added"}],
        ["cpe/microsoft/"],
        2,
        label="mismatched changed_files count",
    )

    # 4. CPE 2.3 parsing
    part, vendor, product = gatekeeper.parse_cpe_vendor_product(
        "cpe:2.3:a:Microsoft:Office_365:16.0:*:*:*:*:*:*:*"
    )
    assert (part, vendor, product) == ("a", "microsoft", "office_365")

    part_esc, vendor_esc, product_esc = gatekeeper.parse_cpe_vendor_product(
        r"cpe:2.3:a:Vendor\:Name:Prod\:Name:1.0:*:*:*:*:*:*:*"
    )
    assert part_esc == "a"
    assert vendor_esc == r"vendor\:name"
    assert product_esc == r"prod\:name"

    for bad_cpe in [
        "not-a-cpe",
        "cpe:2.2:a:microsoft:office:*:*:*:*:*:*:*:*",
        "cpe:2.3:x:microsoft:office:*:*:*:*:*:*:*:*",
        "cpe:2.3:a:*:office:*:*:*:*:*:*:*:*",
        "cpe:2.3:a:microsoft:-:*:*:*:*:*:*:*:*",
        r"cpe:2.3:a:microsoft\:office:*:*:*:*:*:*:*:*",
    ]:
        assert_exits(gatekeeper.parse_cpe_vendor_product, bad_cpe, label=f"bad CPE {bad_cpe}")

    # 5. File integrity checks
    sha = "a" * 40
    verify_entry(
        "cpe/microsoft/2026-12-15-win10.json",
        {"type": "blob", "mode": "100644", "sha": sha, "size": 128},
        sha,
    )
    for bad_entry in [
        {"type": "blob", "mode": "120000", "sha": sha, "size": 10},
        {"type": "blob", "mode": "100644", "sha": sha, "size": MAX_FILE_SIZE + 1},
        {"type": "blob", "mode": "100644", "sha": "b" * 40, "size": 128},
    ]:
        assert_exits(
            verify_entry,
            "cpe/microsoft/test.json",
            bad_entry,
            sha,
            label=f"bad entry {bad_entry}",
        )

    # 6. Schema validation + duplicate JSON key rejection
    raw_valid = json.dumps(make_payload()).encode("utf-8")
    doc = validate_content(raw_valid, sub_validator, "win10.json")
    gatekeeper.verify_cpe_content(doc, "cpe/microsoft/", "janedoe", test_permissions)

    dup_json = b'{"products": [], "products": []}'
    assert_exits(validate_content, dup_json, sub_validator, "dup.json", label="duplicate JSON key")

    # Malformed JSON syntax
    assert_exits(
        validate_content,
        b'{"products": [',
        sub_validator,
        "malformed.json",
        label="malformed JSON syntax",
    )

    # Top-level and products array bounds / extra properties
    invalid_docs = [
        ("missing products key", {}),
        ("wrong top-level type", []),
        ("extra root property", {**make_payload(), "extra": 1}),
        ("empty products array", {"products": []}),
        (
            "too many products (> 1000)",
            {"products": [make_payload()["products"][0]] * 1001},
        ),
        (
            "extra property on product item",
            {"products": [{**make_payload()["products"][0], "extra": True}]},
        ),
    ]

    # Build a valid base CPE object from make_payload() for targeted mutations
    base_cpe = make_payload()["products"][0]["cpe"]

    def wrap_cpe(mutated_cpe: dict) -> dict:
        return {"products": [{"cpe": mutated_cpe}]}

    # Missing required cpe fields, bad types, extra cpe field
    for label, mutated_cpe in [
        ("missing deprecated", {k: v for k, v in base_cpe.items() if k != "deprecated"}),
        ("missing cpeName", {k: v for k, v in base_cpe.items() if k != "cpeName"}),
        ("missing titles", {k: v for k, v in base_cpe.items() if k != "titles"}),
        ("non-boolean deprecated", {**base_cpe, "deprecated": "false"}),
        ("extra cpe property", {**base_cpe, "unexpected": "value"}),
    ]:
        invalid_docs.append((label, wrap_cpe(mutated_cpe)))

    # Bad cpeName formats
    for bad_name in [
        "cpe:2.3:a:*:windows_10:10.0:*:*:*:*:*:*:*",
        "cpe:2.3:a:microsoft:-:10.0:*:*:*:*:*:*:*",
        "cpe:2.3:z:microsoft:windows_10:10.0:*:*:*:*:*:*:*",
        "cpe:2.3:a:microsoft:windows_10",
    ]:
        invalid_docs.append((f"bad cpeName ({bad_name})", wrap_cpe({**base_cpe, "cpeName": bad_name})))

    # Bad titles
    for label, bad_titles in [
        ("empty titles", []),
        ("empty title string", [{"title": "", "lang": "en"}]),
        ("title over 512 chars", [{"title": "x" * 513, "lang": "en"}]),
        ("invalid lang tag", [{"title": "Windows 10", "lang": "123"}]),
        ("extra title property", [{"title": "Windows 10", "lang": "en", "extra": "x"}]),
    ]:
        invalid_docs.append((label, wrap_cpe({**base_cpe, "titles": bad_titles})))

    # Bad refs (when present)
    for label, bad_refs in [
        ("empty refs", []),
        ("non-http(s) ref URI", [{"ref": "ftp://example.com/file", "type": "Vendor"}]),
        ("ref over 1024 chars", [{"ref": "https://example.com/" + ("a" * 1010), "type": "Vendor"}]),
        ("invalid ref type enum", [{"ref": "https://example.com", "type": "NotARealType"}]),
        ("extra ref property", [{"ref": "https://example.com", "type": "Vendor", "extra": "x"}]),
    ]:
        invalid_docs.append((label, wrap_cpe({**base_cpe, "refs": bad_refs})))

    for label, doc_obj in invalid_docs:
        assert_exits(
            validate_content,
            json.dumps(doc_obj).encode("utf-8"),
            sub_validator,
            "schema_case.json",
            label=label,
        )

    # 7. Content permission checks
    assert_exits(
        gatekeeper.verify_cpe_content,
        doc,
        "cpe/oracle_mysql/",
        "janedoe",
        test_permissions,
        label="unauthorized submitter for folder",
    )

    raw_invalid_vendor = json.dumps(
        make_payload(cpe_name="cpe:2.3:o:oracle:db:*:*:*:*:*:*:*:*")
    ).encode("utf-8")
    invalid_vendor_doc = validate_content(raw_invalid_vendor, sub_validator, "oracle.json")
    assert_exits(
        gatekeeper.verify_cpe_content,
        invalid_vendor_doc,
        "cpe/microsoft/",
        "janedoe",
        test_permissions,
        label="disallowed vendor",
    )

    raw_wildcard_prod = json.dumps(
        make_payload(cpe_name="cpe:2.3:a:microsoft:office_365:*:*:*:*:*:*:*:*")
    ).encode("utf-8")
    wildcard_prod_doc = validate_content(raw_wildcard_prod, sub_validator, "m365.json")
    gatekeeper.verify_cpe_content(wildcard_prod_doc, "cpe/microsoft/", "marksmith", test_permissions)

    multi_doc = {
        "products": [
            make_payload(cpe_name="cpe:2.3:a:oracle:mysql:8.0.36:*:*:*:*:*:*:*:*")["products"][0],
            make_payload(cpe_name="cpe:2.3:a:oracle:database:19c:*:*:*:*:*:*:*:*")["products"][0],
        ]
    }
    assert_exits(
        gatekeeper.verify_cpe_content,
        multi_doc,
        "cpe/oracle_mysql/",
        "davidchen",
        test_permissions,
        label="second product violates folder rule",
    )

    for malformed_doc in [
        {"products": []},
        {"products": ["not-a-dict"]},
        {"products": [{"cpe": {}}]},
        {"products": [{"cpe": {"cpeName": 123}}]},
    ]:
        assert_exits(
            gatekeeper.verify_cpe_content,
            malformed_doc,
            "cpe/microsoft/",
            "janedoe",
            test_permissions,
            label=f"malformed content doc {malformed_doc}",
        )

    print("Policy and check tests passed.")


if __name__ == "__main__":
    run_tests()