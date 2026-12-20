"""P8: inspect recent operational traces in the terminal."""
import argparse
import json
from collections import Counter
from observability import LOG_PATH


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--last", type=int, default=10)
    args = parser.parse_args()
    if not LOG_PATH.exists():
        print("No logged operations yet. Run ingestion or search first.")
        return
    rows = []
    for line in LOG_PATH.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    recent = rows[-max(1, min(args.last, 100)):]
    print(f"Showing {len(recent)} recent events")
    for r in recent:
        print(f'{r["trace_id"][:8]} | {r["database"]} | {r["operation"]} | '
              f'{r["status"]} | {r["duration_ms"]:.3f} ms | '
              f'matches={r.get("matches", "-")} | new embeddings={r.get("embeddings_generated", "-")}')
    print("Outcomes:", dict(Counter(r["status"] for r in recent)))


if __name__ == "__main__":
    main()
