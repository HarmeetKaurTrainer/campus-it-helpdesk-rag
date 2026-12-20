import psycopg
import streamlit as st
from access_control import authenticate
from db import available_targets, database_info, search, section_count, search_sections, section_categories, get_section_metadata

st.set_page_config(page_title="Campus IT Helpdesk", page_icon="💻", layout="centered")
st.title("Campus IT Helpdesk")
st.write("Ask a technical support question and find a relevant answer from the knowledge base.")

# P7: role is set only after password verification in this server-side session.
role = st.session_state.get("authenticated_role", "guest")
with st.sidebar:
    st.subheader("Account")
    if role == "guest":
        with st.form("login", clear_on_submit=True):
            username = st.text_input("Username", max_chars=40)
            password = st.text_input("Demo password", type="password", max_chars=256)
            if st.form_submit_button("Sign in"):
                authenticated = authenticate(username.strip().lower(), password)
                if authenticated:
                    st.session_state["authenticated_role"] = authenticated
                    st.rerun()
                else:
                    st.error("Invalid credentials.")
    else:
        st.write(f"Signed in as {role}")
        if st.button("Sign out"):
            st.session_state.pop("authenticated_role", None)
            st.rerun()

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

# P4: choose between existing FAQs and heading-aware document sections.
collection = st.radio("Knowledge source", ["FAQs", "Campus IT Support Guide"], horizontal=True)
is_document = collection == "Campus IT Support Guide"
category = None
if is_document:
    if role == "guest":
        st.info("Sign in to access the guide. FAQs remain available to guests.")
        st.stop()
    try:
        st.caption(f"{section_count(target, role=role)} structured document sections available")
        # P6: metadata filter narrows the vector search before ranking.
        selected_category = st.selectbox("Document category", ["All categories", *section_categories(target, role=role)])
        category = None if selected_category == "All categories" else selected_category
    except psycopg.Error:
        st.warning(f"Load the guide first: uv run python document_ingestion.py {target}")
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
                matches = (search_sections(target, question.strip(), category, role=role)
                           if is_document else search(target, question.strip()))
            if matches and matches[0][3] >= 0.35:
                topic, source_question, answer, similarity = matches[0]
                st.subheader(topic)
                st.write(answer)
                st.caption(f"Source document: {source_question}" if is_document else f"Source FAQ: {source_question}")
                st.metric("Cosine similarity", f"{similarity:.3f}")
                if is_document:
                    details = get_section_metadata(target, source_question, topic, role=role)
                    if details:
                        doc_id, version, doc_type, cat, model, revision, updated_at = details
                        with st.expander("Document metadata"):
                            st.write({"Document ID": doc_id, "Version": version,
                                      "Type": doc_type, "Category": cat, "Embedding model": model,
                                      "Model revision": revision, "Metadata updated": str(updated_at)})
            else:
                st.info("No sufficiently relevant answer found. Try rephrasing your question.")
            if matches:
                with st.expander("Top retrieved document sections" if is_document else "Top retrieved FAQ sources"):
                    for topic, source_question, answer, similarity in matches:
                        st.write(f"**{topic}**: {source_question}")
                        st.caption(f"Cosine similarity: {similarity:.3f}")
        except (psycopg.Error, OSError, RuntimeError, ValueError):
            st.error("Search failed. Check the database connection and embedding model.")

st.divider()
st.caption("Learning demo: fictional FAQs and guide · MiniLM embeddings · pgvector cosine search. Answers are retrieved, not generated.")
