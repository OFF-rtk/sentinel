"""The only place that talks to a hosted language model, and where the models are chosen."""

import os
from typing import NamedTuple

import groq
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# What Groq names as replacements for the two Llama models it ended on 2026-08-16 (P-046, D-070). A model named here has to support Groq's
# structured outputs in strict mode: https://console.groq.com/docs/structured-outputs
SMALL = os.getenv("AUDITOR_SMALL_MODEL") or "openai/gpt-oss-20b"
LARGE = os.getenv("AUDITOR_LARGE_MODEL") or "openai/gpt-oss-120b"

MAX_TOKENS = 4096  # these models think before they answer, and that may count too. An answer has about 100

if not GROQ_API_KEY:
    print("GROQ_API_KEY is not set: flagged records are not reviewed, and their trace says so")


class NoLanguageModel(RuntimeError):
    """Trying again changes nothing."""


class Answer(NamedTuple):
    text: str
    finished: bool  # False when it was cut off, for example at MAX_TOKENS


def ask(model: str, instructions: str, record: str, form: dict) -> Answer:
    """One call. Without a key nothing is sent: the review fails, and its trace says why."""
    if not GROQ_API_KEY:
        raise NoLanguageModel("GROQ_API_KEY is not set, so no language model can review this")
    completion = groq.Groq(api_key=GROQ_API_KEY, timeout=60).chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": instructions}, {"role": "user", "content": record}],
        temperature=0,
        max_completion_tokens=MAX_TOKENS,
        response_format={"type": "json_schema", "json_schema": {"name": "recommendation", "strict": True, "schema": form}},
    )
    choice = completion.choices[0]
    return Answer(choice.message.content or "", choice.finish_reason == "stop")
