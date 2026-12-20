"""P8: validate success, no-match, denied and error telemetry."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import observability


def read_events():
    return [json.loads(x) for x in observability.LOG_PATH.read_text().splitlines()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["preview", "neon", "local"])
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        # Isolate test events from the user's operational history.
        observability.LOG_PATH = Path(temp) / "events.jsonl"
        with observability.observe("faq_retrieval", "local") as m:
            m.update(matches=1, top_similarity=0.5, password="test-secret", question="private question")
        try:
            with observability.observe("document_ingestion", "local"):
                raise ValueError("private connection string")
        except ValueError:
            pass
        events = read_events()
        assert [e["status"] for e in events] == ["success", "error"]
        assert events[1]["error_type"] == "ValueError"
        assert len({e["trace_id"] for e in events}) == 2
        raw = observability.LOG_PATH.read_text()
        assert all(x not in raw for x in ("test-secret", "private question", "private connection string"))
        assert all(e["duration_ms"] >= 0 and e["timestamp"] for e in events)
        print("PASS: unique trace IDs, timing, status, safe metrics; secrets and raw input excluded")
        if args.target == "preview":
            return
        from db import search_sections, search
        from document_ingestion import process_document
        with observability.observe("document_ingestion", args.target) as metrics:
            process_document(args.target, metrics)
        search(args.target, "I can't remember my password")
        search_sections(args.target, "Guest Wi-Fi access", "Digital access", role="staff")
        search_sections(args.target, "Guest Wi-Fi", "Nonexistent category", role="staff")
        search_sections(args.target, "Guest Wi-Fi", role="guest")
        live = read_events()[2:]
        assert [e["operation"] for e in live] == [
            "document_ingestion", "faq_retrieval", "section_retrieval",
            "section_retrieval", "section_retrieval"]
        assert [e["status"] for e in live] == ["success","success","success","no_matches","denied"]
        assert live[0]["embeddings_generated"] == 0 and live[0]["skipped"] == 4
        assert live[1]["matches"] > 0 and live[2]["matches"] == 2
        assert live[3]["matches"] == live[4]["matches"] == 0
        assert len({e["trace_id"] for e in live}) == 5
        for e in live:
            print(f'PASS: {e["database"]} | {e["operation"]} | {e["status"]} | '
                  f'{e["duration_ms"]:.3f} ms | matches={e.get("matches", "-")} | '
                  f'new embeddings={e.get("embeddings_generated", "-")}')
        print("PASS: selected live observability checks")


if __name__ == "__main__":
    main()
