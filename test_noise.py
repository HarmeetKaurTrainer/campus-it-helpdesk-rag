"""P5: show noise removal without changing the validated P4 content."""
import hashlib
from document_ingestion import SOURCE, parse_sections
from noise_reduction import clean_document, REFERENCE_HEADER

# Exact SHA-256 of the original clean P4 guide, before adding test noise.
EXPECTED_CLEAN_SHA256 = "62c08744a6d33336bd4cf9e5483ea76cc3054a0dc11fa6d23d755efd7765cffa"


def main():
    raw = SOURCE.read_text(encoding="utf-8")
    clean, stats = clean_document(raw)
    assert stats == {"headers_removed": 2, "page_footers_removed": 2}
    print(f"PASS: removed {stats['headers_removed']} reference headers and "
          f"{stats['page_footers_removed']} page footers")
    print(f"Characters: before={len(raw)}, after={len(clean)}")
    assert hashlib.sha256(clean.encode()).hexdigest() == EXPECTED_CLEAN_SHA256
    print("PASS: cleaned document exactly matches original P4 content hash")
    sections = parse_sections(clean, SOURCE.name)
    assert len(sections) == 4 and len({s[0] for s in sections}) == 4
    print("PASS: all 4 section bodies and heading paths preserved")
    again, counts = clean_document(clean)
    assert again == clean and sum(counts.values()) == 0
    print("PASS: repeated cleaning makes no further changes")
    meaningful = ("Read Page 1 of 2 before submitting.\n"
                  "## Password reset\nNever share passwords.\n"
                  "Never share passwords.\n"
                  f"Do not delete this phrase: {REFERENCE_HEADER}\n")
    assert clean_document(meaningful)[0] == meaningful
    print("PASS: meaningful sentences, headings and repeated guidance preserved")
    print("PASS: selected noise reduction checks")


if __name__ == "__main__":
    main()
