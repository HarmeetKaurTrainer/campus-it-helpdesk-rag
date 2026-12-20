"""Incremental FAQ ingestion for the V2 application.
P1 — Idempotency: primary key and SQL upsert prevent duplicates.
P2 — Incrementality: hash content and embed only changed or new records.
P3 — Determinism: include the pinned model revision in the content hash.
"""
import argparse
import hashlib
import json
from db import connect, embed, MODEL, MODEL_REVISION, EMBEDDING_FORMAT
from faq_data import FAQS


def content_hash(faq):
    """Fingerprint the exact content and embedding configuration."""
    _, topic, question, answer = faq
    # P2/P3: canonical content + model revision define the embedding fingerprint.
    payload = json.dumps(
        [MODEL, MODEL_REVISION, EMBEDDING_FORMAT, topic, question, answer],
        ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

def classify_records(faqs, existing):
    """Return records to embed, with action and content hash."""
    ids = [faq[0] for faq in faqs]
    if len(ids) != len(set(ids)):
        raise ValueError("FAQ IDs must be unique.")
    pending = []
    skipped = 0
    for faq in faqs:
        faq_id = faq[0]
        digest = content_hash(faq)
        if existing.get(faq_id) == digest:
            skipped += 1
        else:
            action = "updated" if faq_id in existing else "inserted"
            pending.append((faq, digest, action))
    return pending, skipped

def main():
    parser = argparse.ArgumentParser(description="Incrementally ingest FAQ vectors.")
    parser.add_argument("target", choices=["local", "neon"])
    args = parser.parse_args()

    with connect(args.target) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS campus_faq_v2 (
                id integer PRIMARY KEY,
                topic text NOT NULL,
                question text NOT NULL,
                answer text NOT NULL,
                content_hash text NOT NULL,
                embedding vector(384) NOT NULL
            )
        """)
        # Serialise writers for this small teaching demo; reads are still allowed.
        conn.execute("LOCK TABLE campus_faq_v2 IN SHARE ROW EXCLUSIVE MODE")
        existing = dict(conn.execute(
            "SELECT id, content_hash FROM campus_faq_v2"
        ).fetchall())

        pending, skipped = classify_records(FAQS, existing)
        inserted = updated = 0
        # P2: unchanged records never reach the embedding model.
        if pending:
            texts = [f"{faq[1]}. {faq[2]} {faq[3]}"
                     for faq, _, _ in pending]
            vectors = embed(texts)
            # P1: upsert the same ID instead of inserting a duplicate.
            with conn.cursor() as cur:
                cur.executemany("""
                    INSERT INTO campus_faq_v2
                        (id, topic, question, answer, content_hash, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s::vector)
                    ON CONFLICT (id) DO UPDATE SET
                        topic = EXCLUDED.topic,
                        question = EXCLUDED.question,
                        answer = EXCLUDED.answer,
                        content_hash = EXCLUDED.content_hash,
                        embedding = EXCLUDED.embedding
                    WHERE campus_faq_v2.content_hash IS DISTINCT FROM
                          EXCLUDED.content_hash
                """, [(*faq, digest, vector)
                       for (faq, digest, _), vector in zip(pending, vectors)])
            inserted = sum(action == "inserted" for _, _, action in pending)
            updated = sum(action == "updated" for _, _, action in pending)

        total = conn.execute("SELECT COUNT(*) FROM campus_faq_v2").fetchone()[0]

    print(f"{args.target}: inserted={inserted}, updated={updated}, "
          f"skipped={skipped}, embeddings_generated={len(pending)}, total={total}")

if __name__ == "__main__":
    main()
