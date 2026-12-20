"""P6: validate structured metadata before storing or embedding content."""
import json
from pathlib import Path

REGISTRY = Path(__file__).with_name("guide_metadata.json")


def load_metadata():
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    for field in ("document_id", "source", "title", "version", "document_type"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise ValueError(f"Missing document metadata: {field}")
    categories = data.get("categories")
    if not isinstance(categories, list) or not categories or not all(
        isinstance(c, str) and c.strip() for c in categories
    ):
        raise ValueError("Invalid document categories")
    # P7: every category must have an explicit access classification.
    policy = data.get("access_by_category", {})
    if set(policy) != set(categories) or any(v not in ("student", "staff") for v in policy.values()):
        raise ValueError("Invalid or incomplete access policy")
    return data


def build_metadata(section, registry, model, revision):
    _, source, path, _ = section
    headings = path.split(" > ")
    if source != registry["source"] or len(headings) < 3 or headings[0] != registry["title"]:
        raise ValueError(f"Section does not match document metadata: {path}")
    category = headings[1]
    if category not in registry["categories"]:
        raise ValueError(f"Unknown category: {category}")
    return {
        "document_id": registry["document_id"],
        "document_version": registry["version"],
        "document_type": registry["document_type"],
        "category": category,
        "embedding_model": model,
        "model_revision": revision,
        "access_level": registry["access_by_category"][category],
    }


def ensure_metadata_columns(conn):
    # P6: migrate the existing V2 table without dropping rows or vectors.
    conn.execute("""
        ALTER TABLE campus_sections_v2
        ADD COLUMN IF NOT EXISTS document_id text,
        ADD COLUMN IF NOT EXISTS document_version text,
        ADD COLUMN IF NOT EXISTS document_type text,
        ADD COLUMN IF NOT EXISTS category text,
        ADD COLUMN IF NOT EXISTS embedding_model text,
        ADD COLUMN IF NOT EXISTS model_revision text,
        ADD COLUMN IF NOT EXISTS metadata_updated_at timestamptz,
        ADD COLUMN IF NOT EXISTS access_level text
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS campus_sections_v2_category_idx
        ON campus_sections_v2 (category)
    """)


def save_metadata(conn, section_id, metadata):
    values = tuple(metadata[k] for k in (
        "document_id", "document_version", "document_type", "category",
        "embedding_model", "model_revision", "access_level"
    ))
    # Metadata updates are independent of embedding generation.
    cursor = conn.execute("""
        UPDATE campus_sections_v2
        SET document_id=%s, document_version=%s, document_type=%s,
            category=%s, embedding_model=%s, model_revision=%s, access_level=%s,
            metadata_updated_at=now()
        WHERE id=%s AND
            ROW(document_id, document_version, document_type, category, embedding_model, model_revision, access_level)
            IS DISTINCT FROM ROW(%s::text, %s::text, %s::text, %s::text, %s::text, %s::text, %s::text)
    """, (*values, section_id, *values))
    return cursor.rowcount
