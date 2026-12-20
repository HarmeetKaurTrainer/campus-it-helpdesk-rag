"""P4: structure-aware ingestion. P5: clean known boilerplate before chunking."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from noise_reduction import clean_document
from observability import observe
from metadata import load_metadata, build_metadata, ensure_metadata_columns, save_metadata

SOURCE = Path(__file__).with_name("campus_it_guide.md")
HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*$")


def parse_sections(text, source):
    """Retain parent headings, body paragraphs and stable section IDs."""
    stack = []
    body = []
    sections = []
    seen = set()

    def flush():
        content = "\n".join(body).strip()
        body.clear()
        if not content:
            return
        if not stack:
            raise ValueError("Section content must follow a heading.")
        path = " > ".join(title for _, title in stack)
        # P1/P3: stable keys derived from source and heading path, not content.
        key = hashlib.sha256(f"{source}\0{path}".encode()).hexdigest()
        if key in seen:
            raise ValueError(f"Duplicate heading path: {path}")
        seen.add(key)
        sections.append((key, source, path, content))

    for line in text.splitlines():
        heading = HEADING.match(line)
        if heading:
            flush()
            level, title = len(heading[1]), heading[2]
            while stack and stack[-1][0] >= level:
                stack.pop()
            if level != len(stack) + 1:
                raise ValueError("Heading levels must be consecutive.")
            stack.append((level, title))
        else:
            body.append(line)
    flush()
    return sections


def section_hash(section):
    from db import MODEL, MODEL_REVISION
    # P2: a changed section or model revision triggers new embeddings.
    return hashlib.sha256(json.dumps(
        [MODEL, MODEL_REVISION, "markdown-section-v1", *section],
        ensure_ascii=False, separators=(",", ":")
    ).encode()).hexdigest()


def embedding_text(section):
    return f"{section[2]}\n{section[3]}"


def ingest(target, sections, metrics=None):
    from db import connect, embed, embedding_model, MODEL, MODEL_REVISION
    # P6: validate metadata for every section before any database write or embedding.
    registry = load_metadata()
    section_metadata = {s[0]: build_metadata(s, registry, MODEL, MODEL_REVISION)
                        for s in sections}
    with connect(target) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS campus_sections_v2 (
                id text PRIMARY KEY,
                source text NOT NULL,
                heading_path text NOT NULL,
                content text NOT NULL,
                content_hash text NOT NULL,
                embedding vector(384) NOT NULL
            )
        """)
        ensure_metadata_columns(conn)
        conn.execute("LOCK TABLE campus_sections_v2 IN SHARE ROW EXCLUSIVE MODE")
        existing = dict(conn.execute(
            "SELECT id, content_hash FROM campus_sections_v2"
        ).fetchall())
        pending = [(s, section_hash(s)) for s in sections
                   if existing.get(s[0]) != section_hash(s)]
        inserted = sum(s[0] not in existing for s, _ in pending)
        updated = len(pending) - inserted
        if pending:
            texts = [embedding_text(s) for s, _ in pending]
            # Fail clearly rather than silently truncate a long section.
            model = embedding_model()
            if any(len(model.tokenizer(t, truncation=False)["input_ids"]) >
                   model.max_seq_length for t in texts):
                raise ValueError("Section exceeds model context. Split it under subheadings.")
            vectors = embed(texts)
            with conn.cursor() as cur:
                cur.executemany("""
                    INSERT INTO campus_sections_v2
                        (id, source, heading_path, content, content_hash, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s::vector)
                    ON CONFLICT (id) DO UPDATE SET
                        source=EXCLUDED.source, heading_path=EXCLUDED.heading_path,
                        content=EXCLUDED.content, content_hash=EXCLUDED.content_hash,
                        embedding=EXCLUDED.embedding
                """, [(*s, digest, v) for (s, digest), v in zip(pending, vectors)])
        # P6: backfill attributes even for sections skipped by the embedding stage.
        metadata_updated = sum(save_metadata(conn, s[0], section_metadata[s[0]])
                               for s in sections)
        total = conn.execute("SELECT COUNT(*) FROM campus_sections_v2").fetchone()[0]
    if metrics is not None:
        metrics.update(inserted=inserted, updated=updated, skipped=len(sections)-len(pending),
                       embeddings_generated=len(pending), metadata_updated=metadata_updated, total=total)
    print(f"{target}: inserted={inserted}, updated={updated}, "
          f"skipped={len(sections)-len(pending)}, embeddings_generated={len(pending)}, "
          f"metadata_updated={metadata_updated}, total={total}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["local", "neon", "preview"])
    args = parser.parse_args()
    if args.target == "preview":
        process_document(args.target)
    else:
        # P8: trace the complete ingestion pipeline, including failure paths.
        with observe("document_ingestion", args.target) as metrics:
            process_document(args.target, metrics)


def process_document(target, metrics=None):
    # P5: remove known noise before creating chunks or content hashes.
    raw = SOURCE.read_text(encoding="utf-8")
    cleaned, stats = clean_document(raw)
    print(f"Noise reduction: headers_removed={stats['headers_removed']}, "
          f"page_footers_removed={stats['page_footers_removed']}, "
          f"total_removed={sum(stats.values())}")
    print(f"Characters: before={len(raw)}, after={len(cleaned)}")
    sections = parse_sections(cleaned, SOURCE.name)
    for number, (_, source, path, content) in enumerate(sections, 1):
        print(f"Section {number}: {path} ({len(content.split())} words)")
    print(f"Prepared {len(sections)} structured sections from {SOURCE.name}")
    if metrics is not None:
        metrics.update(stats)
    if target != "preview":
        ingest(target, sections, metrics)


if __name__ == "__main__":
    main()
