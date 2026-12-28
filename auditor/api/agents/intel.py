from .database import execute
from .utils import get_embeddings

# <=> is the cosine distance, so 1 minus it is the similarity.
NEAREST_POLICY = """
    SELECT metadata FROM auditor.documents
    WHERE 1 - (embedding <=> %(vector)s::vector) > 0.3
    ORDER BY embedding <=> %(vector)s::vector
    LIMIT 2
"""

def brain_intel(search_terms: list[str]) -> list[str]:
    """
    Step 2: The Retrieval.
    Uses Local Embeddings to find the numbers of the nearest policies in Postgres (pgvector), always in the same order (P-047).
    """

    print(f" Intelligence Agent is searching policies for: {search_terms}")

    found = set()
    for term in search_terms:
        vector = get_embeddings().embed_query(term)
        found |= {row["metadata"]["policy_id"] for row in execute(NEAREST_POLICY, {"vector": str(vector)})}
    return sorted(found)
