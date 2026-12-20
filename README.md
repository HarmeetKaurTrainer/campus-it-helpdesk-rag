# Campus IT Helpdesk: Local PostgreSQL + Neon

A small Streamlit application that finds the most relevant FAQ using semantic vector search. It uses the same 384-dimensional MiniLM model you studied, PostgreSQL, and pgvector. It retrieves an existing answer rather than generating a new response with an LLM.

## 1. Prepare the Python app
Open Terminal in this folder (the one containing pyproject.toml).

    conda activate base
    uv sync --python 3.12
    cp .env.example .env

If uv is not on PATH, use /opt/anaconda3/bin/uv. Edit the .env file in VS Code or another text editor; .env is ignored by Git. Do not share it or any Neon connection URL publicly.

## 2. Neon Cloud
Go to https://console.neon.tech/, sign in, and create a project named campus-helpdesk. Use its default database or create a dedicated database. In the Connect dialog choose the database and role, turn off connection pooling for this demo's setup, and copy the full direct PostgreSQL URL to NEON_DATABASE_URL in .env. Preserve SSL parameters. In the same database, open SQL Editor and execute:

    CREATE EXTENSION IF NOT EXISTS vector;

Then run:

    uv run python seed.py neon

If successful, the terminal shows 10 FAQ records ready. In Neon SQL Editor verify:

    SELECT id, topic, vector_dims(embedding) AS dimensions
    FROM campus_faq ORDER BY id;

## 3. Local PostgreSQL
In a separate Terminal window:

    conda activate niit_pgvector
    pg_ctl -D ~/niit-rag-data status

If it is stopped, start it:

    pg_ctl -D ~/niit-rag-data -o "-p 9000 -h localhost" start

Create a dedicated database (do this once):

    createdb -h localhost -p 9000 campus_helpdesk

If it already exists, skip creation. Verify:

    psql -h localhost -p 9000 -d campus_helpdesk

Inside psql:

    CREATE EXTENSION IF NOT EXISTS vector;
    SELECT current_user, current_database();
    \q

Set LOCAL_DATABASE_URL in .env to match the current database role. For example, postgresql://harmeetkaur@localhost:9000/campus_helpdesk if your role is harmeetkaur and local authentication permits it. Add a password only if your installation requires one, URL-encoding special characters.

Back in the Python app Terminal:

    uv run python seed.py local

## 4. Run the front end

    uv run streamlit run app.py

Open http://localhost:8501 in your browser. Select Neon Cloud or Local PostgreSQL. Submit the same question to each and compare the results. Example: "I can't remember my password." Keep the local Postgres server running while testing local. Neon requires internet.

## 5. Understand the pipeline

The seed script creates the vector table and inserts ten synthetic examples with embeddings. The app turns a user question into a 384-dimensional vector using the same model, then executes a PostgreSQL query using the pgvector cosine distance operator <=>. Similarity is 1 minus distance. The app shows the highest-scoring stored answer, plus the source and score. This is the retrieval portion of RAG, not a full generative RAG system. The 0.35 similarity cut-off is illustrative and not calibrated.

The only database-specific setting is the connection string. Two databases hold separate copies of the data; they are not automatically synced.

## 6. Public deployment (later)

Neon hosts your database, not the Streamlit web app. The local URL is visible only on your computer. Later, deploy Streamlit on a compatible Python hosting service such as Streamlit Community Cloud, using only NEON_DATABASE_URL as a secret environment variable. Check resource limits for the local model. For Vercel, plan a separate supported web frontend/API and hosted embedding API; reseed the database if changing the embedding model or dimensions. Do not publish .env or a database connection URL. Use fictional or explicitly public information only.

## Troubleshooting

- uv not found: use the base environment for Python and a separate terminal for the database.
- connection refused: start local PostgreSQL or verify Neon URL and connectivity.
- relation campus_faq does not exist: seed the selected database.
- initial embedding load can take time; your cached model may already be available.
- If Neon and local results differ, confirm the same FAQ dataset and model were used.
