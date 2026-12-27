import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_core.runnables import RunnableLambda
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_groq import ChatGroq
from psycopg.types.json import Jsonb
from pydantic import SecretStr

from .database import execute

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")


@lru_cache(maxsize=1)
def get_embeddings() -> HuggingFaceEmbeddings:
    """The model that turns text into 384 numbers. It runs here, and the image holds it."""
    print("Loading Memory (MiniLM Embeddings)...")
    return HuggingFaceEmbeddings(model_name=os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2"))


class NoLanguageModel(RuntimeError):
    """Trying again changes nothing."""


def language_model(**settings):
    """A hosted model. Without a key nothing is sent: the review fails, and its trace says why."""
    if GROQ_API_KEY:
        return ChatGroq(api_key=SecretStr(GROQ_API_KEY), **settings)

    def no_key(_):
        raise NoLanguageModel("GROQ_API_KEY is not set, so no language model can review this")
    return RunnableLambda(no_key)


if not GROQ_API_KEY:
    print("GROQ_API_KEY is not set: flagged records are not reviewed, and their trace says so")

llm_junior = language_model(
    model="llama-3.1-8b-instant",
    temperature=0,
    max_tokens=1024,
)

llm_senior = language_model(
    model="llama-3.3-70b-versatile",
    temperature=0.1,
    max_tokens=1024,
)

ADD_TRACE = """
    INSERT INTO auditor.agent_traces (event_id, agent_role, status, output)
    VALUES (%(event_id)s, %(role)s, %(status)s, %(output)s)
"""


def log_trace(event_id: str, role: str, status: str, output: dict):
    """
    Writes a 'Thought' to the auditor.agent_traces table, where the dashboard finds it.
    """
    try:
        execute(ADD_TRACE, {"event_id": event_id, "role": role, "status": status, "output": Jsonb(output)})
        print(f" TRACE SENT: [{role}] {status}")
    except Exception as e:
        print(f" Failed to log trace: {e}")
