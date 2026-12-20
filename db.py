"""All database-specific configuration lives in this module."""
import os
from functools import lru_cache
from pathlib import Path
import json
import psycopg
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))
TARGETS = {"local": "LOCAL_DATABASE_URL", "neon": "NEON_DATABASE_URL"}

def available_targets():
    return [target for target, key in TARGETS.items() if os.getenv(key)]

def connect(target):
    if target not in TARGETS or not os.getenv(TARGETS[target]):
        raise ValueError("Set this database's connection URL in .env.")
    return psycopg.connect(os.environ[TARGETS[target]], connect_timeout=15)

@lru_cache(maxsize=1)
def embedding_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

def embed(texts):
    vectors = embedding_model().encode(texts, normalize_embeddings=True)
    return [json.dumps(v.tolist()) for v in vectors]

def search(target, question):
    vector = embed([question])[0]
    with connect(target) as conn:
        rows = conn.execute("""
            SELECT topic, question, answer, 1 - (embedding <=> %s::vector) AS similarity
            FROM campus_faq
            ORDER BY embedding <=> %s::vector
            LIMIT 3
        """, (vector, vector)).fetchall()
    return rows

def database_info(target):
    with connect(target) as conn:
        name, count = conn.execute(
            "SELECT current_database(), (SELECT COUNT(*) FROM campus_faq)"
        ).fetchone()
    return name, count
