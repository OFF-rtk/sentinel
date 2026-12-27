from .database import execute
from .utils import get_embeddings

# <=> is the cosine distance, so 1 minus it is the similarity.
NEAREST_POLICY = """
    SELECT content, metadata FROM auditor.documents
    WHERE 1 - (embedding <=> %(vector)s::vector) > 0.3
    ORDER BY embedding <=> %(vector)s::vector
    LIMIT 1
"""

def brain_intel(search_terms: list):
    """
    Step 2: The Retrieval.
    Uses Local Embeddings to find the exact Policy ID in Postgres (pgvector).
    """

    print(f" Intelligence Agent is searching policies for: {search_terms}")

    found_policies = []

    for term in search_terms:
        vector = get_embeddings().embed_query(term)

        for doc in execute(NEAREST_POLICY, {"vector": str(vector)}):
            policy_text = f"{doc['content']} (Source: {doc['metadata']['policy_id']})"
            found_policies.append(policy_text)

    unique_policies = list(set(found_policies))

    if not unique_policies:
        print(" No specific policies found. Using Standard Protocal.")
        return ["Policy STD-00: Standard Security Protocol. If behavior is suspicious and no specific exemption exists, BLOCK the request."]

    return unique_policies
