import psycopg
import streamlit as st
from db import available_targets, database_info, search

st.set_page_config(page_title="Campus IT Helpdesk", page_icon="💻", layout="centered")
st.title("Campus IT Helpdesk")
st.write("Ask a technical support question and find a relevant answer from the knowledge base.")

targets = available_targets()
if not targets:
    st.error("Configure NEON_DATABASE_URL or LOCAL_DATABASE_URL in the .env file, then restart Streamlit.")
    st.stop()

labels = {"local": "Local PostgreSQL", "neon": "Neon Cloud"}
selected_label = st.radio("Select database", [labels[t] for t in targets], horizontal=True)
target = next(t for t in targets if labels[t] == selected_label)

try:
    with st.spinner("Checking database..."):
        name, count = database_info(target)
    st.success(f"Connected to {labels[target]} · {name} · {count} FAQ records")
except psycopg.Error:
    st.error(f"Database connection or table check failed. Verify the URL and run: uv run python seed.py {target}")
    st.stop()

with st.form("question_form"):
    question = st.text_input("How can we help you?", placeholder="I can't remember my password", max_chars=500)
    submitted = st.form_submit_button("Find answer", type="primary")

if submitted:
    if not question.strip():
        st.warning("Enter a question first.")
    else:
        try:
            with st.spinner("Creating question embedding and searching pgvector..."):
                matches = search(target, question.strip())
            if matches and matches[0][3] >= 0.35:
                topic, source_question, answer, similarity = matches[0]
                st.subheader(topic)
                st.write(answer)
                st.caption(f"Source FAQ: {source_question}")
                st.metric("Cosine similarity", f"{similarity:.3f}")
            else:
                st.info("No sufficiently relevant answer found. Try rephrasing your question.")
            if matches:
                with st.expander("Top retrieved FAQ sources"):
                    for topic, source_question, answer, similarity in matches:
                        st.write(f"**{topic}**: {source_question}")
                        st.caption(f"Cosine similarity: {similarity:.3f}")
        except (psycopg.Error, OSError, RuntimeError, ValueError):
            st.error("Search failed. Check the database connection and embedding model.")

st.divider()
st.caption("Learning demo: fictional FAQs · MiniLM embeddings · pgvector cosine search. Answers are retrieved, not generated.")
