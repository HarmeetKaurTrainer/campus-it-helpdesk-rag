"""P7: positive and negative authentication and authorisation checks."""
import argparse
from access_control import ACCOUNTS, authenticate, hash_password, permitted_levels


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["preview", "neon", "local"])
    args = parser.parse_args()
    # Disposable test-only credentials, never used in the real demo .env.
    a, b = "test-only-student-password", "test-only-staff-password"
    config = {ACCOUNTS["student"]: hash_password(a), ACCOUNTS["staff"]: hash_password(b)}
    assert authenticate("student", a, config) == "student"
    assert authenticate("staff", b, config) == "staff"
    assert authenticate("staff", a, config) is None
    assert authenticate("student", "wrong-password", config) is None
    assert authenticate("admin", b, config) is None
    assert authenticate("staff", b, {}) is None
    assert permitted_levels("guest") == permitted_levels("unknown") == []
    print("PASS: valid credentials accepted; wrong credentials, unknown roles and missing hashes denied")
    if args.target == "preview":
        return
    from db import section_categories, section_count, search_sections, get_section_metadata
    for role, count, categories in [
        ("guest", 0, []),
        ("student", 2, ["Digital access"]),
        ("staff", 4, ["Digital access", "Digital safety"]),
        ("unknown", 0, []),
    ]:
        assert section_count(args.target, role=role) == count
        assert section_categories(args.target, role=role) == categories
        print(f"PASS: {role}: visible sections={count}; categories={categories}")
    q = "How do I recover a deleted cloud file?"
    student = search_sections(args.target, q, "Digital safety", role="student")
    staff = search_sections(args.target, q, "Digital safety", role="staff")
    assert not student and len(staff) == 2 and staff[0][0].endswith("Cloud file recovery")
    print(f"PASS: restricted search: student=0, staff={len(staff)}, staff top={staff[0][0]}")
    all_student = search_sections(args.target, q, role="student")
    assert len(all_student) == 2 and all(" > Digital access > " in x[0] for x in all_student)
    assert not search_sections(args.target, q, role="guest")
    assert not search_sections(args.target, q, role="unknown")
    print("PASS: unfiltered student search cannot disclose staff sections; guest and unknown denied")
    source, heading = staff[0][1], staff[0][0]
    assert get_section_metadata(args.target, source, heading, role="student") is None
    assert get_section_metadata(args.target, source, heading, role="staff") is not None
    print("PASS: restricted source metadata denied to student and available to staff")
    print("PASS: selected access-control checks")


if __name__ == "__main__":
    main()
