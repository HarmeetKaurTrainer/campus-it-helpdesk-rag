"""Database connection, embeddings and retrieval.
P1 — Idempotency: stable FAQ primary keys support upserts (in seed.py).
P2 — Incrementality: retrieval uses the separate V2 vector table.
P3 — Determinism: pin model revision and CPU, use FAQ ID to break score ties.
"""
import os
from functools import lru_cache
from pathlib import Path
import json
import psycopg
from dotenv import load_dotenv
from access_control import permitted_levels
from observability import observe, record_matches

load_dotenv(Path(__file__).with_name(".env"))
TARGETS = {"local": "LOCAL_DATABASE_URL", "neon": "NEON_DATABASE_URL"}
MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# P3: pin the exact model snapshot for reproducible embeddings.
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
EMBEDDING_FORMAT = "topic-question-answer-v1-normalized"

def available_targets():
    return [target for target, key in TARGETS.items() if os.getenv(key)]

def connect(target):
    if target not in TARGETS or not os.getenv(TARGETS[target]):
        raise ValueError("Set this database's connection URL in .env.")
    return psycopg.connect(os.environ[TARGETS[target]], connect_timeout=15)

@lru_cache(maxsize=1)
def embedding_model():
    from sentence_transformers import SentenceTransformer
    # P3: use the same device and model revision for both databases.
    return SentenceTransformer(MODEL, revision=MODEL_REVISION, device="cpu")

def embed(texts):
    vectors = embedding_model().encode(texts, normalize_embeddings=True)
    return [json.dumps(v.tolist()) for v in vectors]

def search_with_ids(target, question):
    # P8: record timing and match count; never log the question.
    with observe("faq_retrieval", target) as metrics:
        rows = _search_with_ids(target, question)
        record_matches(metrics, rows)
        return rows


def _search_with_ids(target, question):
    vector = embed([question])[0]
    # P3: rank equal-distance matches by ID for stable ordering.
    with connect(target) as conn:
        rows = conn.execute("""
            SELECT id, topic, question, answer, 1 - (embedding <=> %s::vector) AS similarity
            FROM campus_faq_v2
            ORDER BY embedding <=> %s::vector, id
            LIMIT 3
        """, (vector, vector)).fetchall()
    return rows

def search(target, question):
    # Preserve the result format expected by the Streamlit front end.
    return [row[1:] for row in search_with_ids(target, question)]

def database_info(target):
    with connect(target) as conn:
        name, count = conn.execute(
            "SELECT current_database(), (SELECT COUNT(*) FROM campus_faq_v2)"
        ).fetchone()
    return name, count


# P4: search document sections separately from the original FAQ collection.
def search_sections(target, question, category=None, *, role="guest"):
    # P8: denied and empty results have separate outcome labels.
    with observe("section_retrieval", target, role) as metrics:
        if not permitted_levels(role):
            metrics.update(status="denied", matches=0)
            return []
        rows = _search_sections(target, question, category, role=role)
        record_matches(metrics, rows)
        return rows


def _search_sections(target, question, category=None, *, role="guest"):
    # P7: deny unclassified/unauthorised sections before vector ranking.
    levels = permitted_levels(role)
    if not levels:
        return []
    vector = embed([question])[0]
    with connect(target) as conn:
        return conn.execute("""
            SELECT heading_path, source, content,
                   1 - (embedding <=> %s::vector) AS similarity
            FROM campus_sections_v2
            WHERE (%s::text IS NULL OR category = %s)
              AND access_level = ANY(%s::text[])
            ORDER BY embedding <=> %s::vector, id
            LIMIT 3
        """, (vector, category, category, levels, vector)).fetchall()


def section_count(target, *, role="guest"):
    with connect(target) as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM campus_sections_v2 WHERE access_level = ANY(%s::text[])",
            (permitted_levels(role),)
        ).fetchone()[0]


# P6: metadata filters and provenance for the guide interface.
def section_categories(target, *, role="guest"):
    with connect(target) as conn:
        return [row[0] for row in conn.execute("""
            SELECT DISTINCT category FROM campus_sections_v2
            WHERE category IS NOT NULL AND access_level = ANY(%s::text[]) ORDER BY category
        """, (permitted_levels(role),)).fetchall()]


def get_section_metadata(target, source, heading_path, *, role="guest"):
    with connect(target) as conn:
        return conn.execute("""
            SELECT document_id, document_version, document_type, category,
                   embedding_model, model_revision, metadata_updated_at
            FROM campus_sections_v2
            WHERE source=%s AND heading_path=%s AND access_level = ANY(%s::text[])
        """, (source, heading_path, permitted_levels(role))).fetchone()
