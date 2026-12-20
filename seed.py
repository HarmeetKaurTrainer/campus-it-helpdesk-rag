"""Run once for each database; safe to rerun with the supplied FAQ IDs."""
import argparse
from db import connect, embed
from faq_data import FAQS

def main():
    parser = argparse.ArgumentParser(description="Create and seed the FAQ vector table.")
    parser.add_argument("target", choices=["local", "neon"])
    args = parser.parse_args()

    with connect(args.target) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS campus_faq (
                id integer PRIMARY KEY,
                topic text NOT NULL,
                question text NOT NULL,
                answer text NOT NULL,
                embedding vector(384) NOT NULL
            )
        """)
        vectors = embed([f"{topic}. {question} {answer}"
                         for _, topic, question, answer in FAQS])
        with conn.cursor() as cur:
            cur.executemany("""
                INSERT INTO campus_faq (id, topic, question, answer, embedding)
                VALUES (%s, %s, %s, %s, %s::vector)
                ON CONFLICT (id) DO UPDATE SET topic=EXCLUDED.topic,
                    question=EXCLUDED.question, answer=EXCLUDED.answer,
                    embedding=EXCLUDED.embedding
            """, [(*faq, vector) for faq, vector in zip(FAQS, vectors)])
        count = conn.execute("SELECT COUNT(*) FROM campus_faq").fetchone()[0]
        print(f"{args.target}: {count} FAQ records ready; vector dimension = 384")

if __name__ == "__main__":
    main()
