"""P5: conservative, document-specific noise reduction."""
import re

# Match entire lines only; never remove words within meaningful paragraphs.
REFERENCE_HEADER = "Campus IT Support Guide | Reference copy"
PAGE_FOOTER = re.compile(r"Page [1-9][0-9]* of [1-9][0-9]*")


def clean_document(text):
    """Remove the known repeated header and page footer, preserving other text."""
    kept = []
    stats = {"headers_removed": 0, "page_footers_removed": 0}
    for line in text.splitlines(keepends=True):
        candidate = line.strip()
        if candidate == REFERENCE_HEADER:
            stats["headers_removed"] += 1
        elif PAGE_FOOTER.fullmatch(candidate):
            stats["page_footers_removed"] += 1
        else:
            kept.append(line)
    return "".join(kept), stats
