"""P3 — Determinism: verify reproducible vectors and retrieval in V2.
Compares repeated queries and both databases with numeric tolerance.
"""
import json
import math
import platform

from db import connect, embed, search_with_ids, MODEL_REVISION
from faq_data import FAQS
from seed import content_hash

TOLERANCE = 1e-5  # P3: allow insignificant floating-point variation.
QUESTIONS = [
    ("I can't remember my password", 2),
    ("I deleted my cloud file by mistake", 4),
    ("A suspicious email arrived", 6),
]

def check_pair(baseline, other):
    ids_a = [r[0] for r in baseline]
    ids_b = [r[0] for r in other]
    if ids_a != ids_b:
        raise AssertionError(f"Ranking differs: {ids_a} vs {ids_b}")
    if not all(math.isclose(a[4], b[4], rel_tol=0, abs_tol=TOLERANCE)
               for a, b in zip(baseline, other)):
        raise AssertionError("Cosine similarity scores exceed tolerance.")

def get_corpus(target):
    with connect(target) as conn:
        rows = conn.execute("""
            SELECT id, content_hash, embedding::text
            FROM campus_faq_v2 ORDER BY id
        """).fetchall()
    hashes = {row[0]: row[1] for row in rows}
    vectors = {row[0]: json.loads(row[2]) for row in rows}
    return hashes, vectors

def main():
    print(f"Python {platform.python_version()}; pinned model: {MODEL_REVISION}")
    # P3: compare the same corpus and embedding configuration first.
    expected = {faq[0]: content_hash(faq) for faq in FAQS}
    local_hashes, local_vectors = get_corpus("local")
    neon_hashes, neon_vectors = get_corpus("neon")
    if local_hashes != expected or neon_hashes != expected:
        raise AssertionError("Dataset or model mismatch. Reseed both V2 databases.")
    if any(len(v) != 384 for v in [*local_vectors.values(), *neon_vectors.values()]):
        raise AssertionError("Stored vector dimensions differ.")
    corpus_diff = max(abs(a-b) for key in expected
                      for a,b in zip(local_vectors[key], neon_vectors[key]))
    if not math.isfinite(corpus_diff) or corpus_diff > TOLERANCE:
        raise AssertionError(f"Stored vector max difference: {corpus_diff}")
    print(f"Corpus hashes and 384D vectors match within tolerance: {corpus_diff:.8g}")
    for question, expected_id in QUESTIONS:
        vectors = [json.loads(embed([question])[0]) for _ in range(3)]
        if any(len(v) != 384 for v in vectors):
            raise AssertionError("Query vector dimensions differ.")
        max_diff = max(abs(a-b) for v in vectors[1:] for a,b in zip(vectors[0],v))
        if not math.isfinite(max_diff) or max_diff > TOLERANCE:
            raise AssertionError(f"Query embedding max difference: {max_diff}")
        local = [search_with_ids("local", question) for _ in range(3)]
        neon = [search_with_ids("neon", question) for _ in range(3)]
        baseline = local[0]
        if len(baseline) != 3 or baseline[0][0] != expected_id:
            raise AssertionError(f"Expected top FAQ {expected_id}; results {baseline}")
        for other in local[1:] + neon:
            check_pair(baseline, other)
        print(f"PASS: {question!r}")
        print(f"  embedding max diff={max_diff:.8g}; top IDs={[r[0] for r in baseline]}")
        print(f"  scores={[round(r[4], 6) for r in baseline]}")
    print("PASS: all selected determinism checks.")

if __name__ == "__main__":
    main()
