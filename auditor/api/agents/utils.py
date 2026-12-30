import os
from functools import lru_cache

from psycopg.types.json import Jsonb

from .database import execute


class Embeddings:
    """The model that turns text into 384 numbers. It runs here, and the image holds it."""

    def __init__(self, name: str):
        from sentence_transformers import SentenceTransformer  # takes seconds to load, so only when it is needed
        print("Loading Memory (MiniLM Embeddings)...")
        self.model = SentenceTransformer(name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[float(number) for number in vector] for vector in self.model.encode(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


@lru_cache(maxsize=1)
def get_embeddings() -> Embeddings:
    return Embeddings(os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2"))


ADD_TRACE = """
    INSERT INTO auditor.agent_traces (app, event_id, agent_role, status, output)
    VALUES (%(app)s, %(event_id)s, %(role)s, %(status)s, %(output)s)
"""


def log_trace(app: str, event_id: str, role: str, status: str, output: dict):
    """
    Writes a 'Thought' to the auditor.agent_traces table, where the dashboard finds it.
    """
    try:
        execute(ADD_TRACE, {"app": app, "event_id": event_id, "role": role, "status": status, "output": Jsonb(output)})
        print(f" TRACE SENT: [{role}] {status}")
    except Exception as e:
        print(f" Failed to log trace: {type(e).__name__}")
