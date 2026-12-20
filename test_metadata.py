"""P6: verify metadata fields, provenance and category-filtered retrieval."""
import argparse
from document_ingestion import SOURCE, parse_sections, section_hash
from noise_reduction import clean_document
from metadata import load_metadata, build_metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["preview", "neon", "local"])
    args = parser.parse_args()
    if args.target == "preview":
        model, revision = "preview-model", "preview-revision"
    else:
        from db import MODEL as model, MODEL_REVISION as revision
    clean, _ = clean_document(SOURCE.read_text(encoding="utf-8"))
    sections = parse_sections(clean, SOURCE.name)
    registry = load_metadata()
    expected = {s[0]: build_metadata(s, registry, model, revision) for s in sections}
    assert len(expected) == 4
    categories = sorted(m["category"] for m in expected.values())
    assert categories == ["Digital access", "Digital access", "Digital safety", "Digital safety"]
    print("PASS: document metadata validated; 4 sections, 2 per category")
    if args.target == "preview":
        return
    from db import connect, search_sections, section_categories
    with connect(args.target) as conn:
        rows = conn.execute("""
            SELECT id, document_id, document_version, document_type, category,
                   embedding_model, model_revision, metadata_updated_at,
                   content_hash, vector_dims(embedding)
            FROM campus_sections_v2
        """).fetchall()
    assert len(rows) == len(expected)
    hashes = {s[0]: section_hash(s) for s in sections}
    for row in rows:
        m = expected[row[0]]
        assert row[1:7] == tuple(m[k] for k in (
            "document_id", "document_version", "document_type", "category",
            "embedding_model", "model_revision"))
        assert row[7] is not None and row[8] == hashes[row[0]] and row[9] == 384
    print(f"PASS: {args.target}: metadata fields, timestamps, original content hashes and 384D vectors")
    assert section_categories(args.target, role="staff") == ["Digital access", "Digital safety"]
    for query, category, heading in [
        ("How do visitors get guest Wi-Fi access?", "Digital access", "Guest Wi-Fi"),
        ("How do I recover a deleted cloud file?", "Digital safety", "Cloud file recovery"),
    ]:
        rows = search_sections(args.target, query, category, role="staff")
        assert len(rows) == 2 and all(f" > {category} > " in r[0] for r in rows)
        assert rows[0][0].endswith(heading)
        print(f"PASS: {category}: {len(rows)} matches; top={rows[0][0]} | similarity={rows[0][3]:.6f}")
    assert not search_sections(args.target, "Wi-Fi", "Nonexistent category", role="staff")
    print("PASS: unknown category returns 0 matches")
    print("PASS: selected metadata-first checks")


if __name__ == "__main__":
    main()
