# Campus IT Helpdesk | PostgreSQL + Neon

An independent project exploring how vector search works with local PostgreSQL and Neon Cloud. The Streamlit app retrieves relevant technical support information from a fictional campus FAQ collection and a structured IT support guide.

## What the application does

- Searches 10 FAQs and 4 document sections using 384-dimensional MiniLM embeddings, pgvector and cosine similarity.
- Supports local PostgreSQL and Neon through separate connection strings.
- Preserves document headings, source information and metadata.
- Offers category-based retrieval and password-authenticated student/staff demo roles.
- Records structured ingestion and retrieval events without logging raw questions or credentials.

## Design principles implemented

| Principle | Implementation |
|---|---|
| Idempotency | Stable identifiers and SQL upserts |
| Incrementality | Content hashes; embed only new or changed content |
| Determinism | Pinned model revision, CPU embeddings and stable ranking |
| Structure-aware ingestion | Heading-based document sections |
| Noise reduction | Remove known repeated headers and page footers |
| Metadata-first | Document attributes and category filtering |
| Access control | Application-level authentication and role-filtered retrieval |
| Observability | JSONL operational events, timings and outcomes |

Core tests passed on both local PostgreSQL and Neon. This is a retrieval-based learning project, not an LLM-generated answer system. Access control is a fictional teaching demonstration, not production-grade authentication or database row-level security.

## Technology stack

Python 3.12 · Streamlit · PostgreSQL · Neon · pgvector · Sentence Transformers · Psycopg · uv

## Run locally

1. Install dependencies.

       uv sync --python 3.12

2. Copy .env.example to .env and configure the local or Neon connection privately. Enable the vector extension in the selected database.

3. Ingest the knowledge base (use local instead of neon for local PostgreSQL).

       uv run python seed.py neon
       uv run python document_ingestion.py neon

4. Set up private demo passwords and launch the app.

       uv run python setup_access.py
       uv run streamlit run app.py --server.port 8503

## Verification

Run the scripts against the corresponding database:

    uv run python test_determinism.py
    uv run python test_structure.py neon
    uv run python test_noise.py
    uv run python test_metadata.py neon
    uv run python test_access.py neon
    uv run python test_observability.py neon
    uv run python show_logs.py --last 10

The determinism test requires both databases; use local in place of neon for the other database-specific tests.

## Deployment

Neon hosts the database. Streamlit Community Cloud hosts the app. The public app uses only a read-only Neon connection; local PostgreSQL remains available when running on the development machine.

Do not commit .env, deployment-secrets.toml, passwords, connection strings or operational logs.

## Future enhancements

Grounded LLM-generated answers, Langfuse tracing and prompt versioning, labelled retrieval datasets, precision, recall and F1 evaluation, and production-grade authentication.

**Dr Harmeet Kaur**  
Technology Educator, Vasant Valley School
