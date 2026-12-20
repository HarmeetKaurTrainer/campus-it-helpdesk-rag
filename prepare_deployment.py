"""Create a limited Neon login and private TOML for the hosted read-only demo."""
import json
import os
from pathlib import Path
import secrets

from dotenv import dotenv_values
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parent
DEST = ROOT / "deployment-secrets.toml"
ROLE = "campus_app_reader"
TABLES = ("public.campus_faq_v2", "public.campus_sections_v2")


def main():
    if DEST.exists():
        raise SystemExit("deployment-secrets.toml already exists. Reuse it; no credentials changed.")
    config = dotenv_values(ROOT / ".env")
    owner = config.get("NEON_DATABASE_URL")
    if not owner:
        raise SystemExit("Configure the Neon owner connection in the private .env first.")
    password = secrets.token_urlsafe(32)
    reader_dsn = make_conninfo(owner, user=ROLE, password=password)
    with psycopg.connect(owner, connect_timeout=15) as conn:
        database = conn.execute("SELECT current_database()").fetchone()[0]
        if conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (ROLE,)).fetchone():
            raise SystemExit("Reader role already exists; no changes made. Use its existing deployment credentials.")
        # No broad owner/superuser grants, only two demonstration tables.
        conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
            sql.Identifier(ROLE), sql.Literal(password)))
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
            sql.Identifier(database), sql.Identifier(ROLE)))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(ROLE)))
        for table in TABLES:
            conn.execute(sql.SQL("GRANT SELECT ON TABLE {} TO {}").format(
                sql.Identifier(*table.split(".")), sql.Identifier(ROLE)))
    with psycopg.connect(reader_dsn, connect_timeout=15) as conn:
        for table in TABLES:
            readable, writable = conn.execute("""
                SELECT has_table_privilege(current_user, %s, 'SELECT'),
                       has_table_privilege(current_user, %s, 'INSERT,UPDATE,DELETE,TRUNCATE')
            """, (table, table)).fetchone()
            if not readable or writable:
                raise SystemExit("Unexpected reader privileges. No secrets file created; review the new role.")
            conn.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(*table.split("."))))
    # Use only the hosted read-only connection; never publish the owner or local DB URL.
    values = {"NEON_DATABASE_URL": reader_dsn}
    # Existing demo account hashes are optional. No plaintext passwords included.
    for key in ("DEMO_STUDENT_PASSWORD_HASH", "DEMO_STAFF_PASSWORD_HASH"):
        if config.get(key):
            values[key] = config[key]
    fd = os.open(DEST, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as out:
        for key, value in values.items():
            out.write(f"{key} = {json.dumps(value)}\n")
    print("PASS: read-only Neon role can read both V2 tables and has no table write privilege.")
    print("Created private deployment-secrets.toml. Paste its contents only into Streamlit Cloud Secrets.")


if __name__ == "__main__":
    main()
