"""P4: verify section structure, stable keys and stored document vectors."""
import argparse
import math
from document_ingestion import SOURCE, parse_sections, section_hash
from noise_reduction import clean_document

EXPECTED = [
    "Campus IT Support Guide > Digital access > Guest Wi-Fi",
    "Campus IT Support Guide > Digital access > Password reset",
    "Campus IT Support Guide > Digital safety > Phishing reports",
    "Campus IT Support Guide > Digital safety > Cloud file recovery",
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["preview", "local", "neon"])
    args = parser.parse_args()
    text, _ = clean_document(SOURCE.read_text(encoding="utf-8"))
    sections = parse_sections(text, SOURCE.name)
    assert [s[2] for s in sections] == EXPECTED
    assert len({s[0] for s in sections}) == 4
    assert parse_sections(text, SOURCE.name) == sections
    assert all(s[3] and s[1] == SOURCE.name for s in sections)
    print("PASS: 4 section bodies, full heading paths and stable unique IDs")
    if args.target != "preview":
        from db import connect, search_sections
        with connect(args.target) as conn:
            rows = conn.execute("""
                SELECT id, source, heading_path, content, content_hash, vector_dims(embedding)
                FROM campus_sections_v2
            """).fetchall()
        expected = {s[0]: (*s[1:], section_hash(s), 384) for s in sections}
        assert {r[0]: r[1:] for r in rows} == expected
        print(f"PASS: {args.target}: 4 stored sections, source paths, hashes and 384D vectors")
        for query, expected_heading in [
            ("How do visitors get guest Wi-Fi access?", "Guest Wi-Fi"),
            ("How do I recover a deleted cloud file?", "Cloud file recovery"),
        ]:
            results = search_sections(args.target, query, role="staff")
            top = results[0]
            assert top[0].endswith(expected_heading) and math.isfinite(top[3])
            print(f"PASS: {query} -> {top[0]} | similarity={top[3]:.6f}")
    print("PASS: selected structure-aware ingestion checks")


if __name__ == "__main__":
    main()
