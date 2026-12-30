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


class FormRefused(RuntimeError):
    """The model answered, and Groq refused the answer because it doesn't fit the form."""

    def __init__(self, text: str):
        super().__init__("the answer is not in the agreed form")
        self.text = text  # what the model wrote, when Groq says so


def refused_form(error: groq.APIStatusError) -> str | None:
    """What the model wrote, if that is what Groq refused; None for any other error, such as a setting that is wrong. Groq's docs promise that
    strict mode has no such error, and name for the other mode a 400 with "Generated JSON does not match ..."; its Python package also knows failed_generation."""
    body = error.body if isinstance(error.body, dict) else {}
    about = body["error"] if isinstance(body.get("error"), dict) else body
    says = str(about.get("message", "")).lower()
    if error.status_code in (400, 422) and (about.get("failed_generation") is not None or about.get("code") == "json_validate_failed"
                                            or says.startswith(("generated json", "failed to generate json"))):
        return str(about.get("failed_generation") or "")
    return None


class Answer(NamedTuple):
    text: str
    finished: bool  # False when it was cut off, for example at MAX_TOKENS


def ask(model: str, instructions: str, record: str, form: dict) -> Answer:
    """One call. Without a key nothing is sent: the review fails, and its trace says why."""
    if not GROQ_API_KEY:
        raise NoLanguageModel("GROQ_API_KEY is not set, so no language model can review this")
    try:
        completion = _send(model, instructions, record, form)
    except groq.APIStatusError as e:
        text = refused_form(e)
        if text is None:
            raise
        raise FormRefused(text) from None
    choice = completion.choices[0]
    return Answer(choice.message.content or "", choice.finish_reason == "stop")


def _send(model: str, instructions: str, record: str, form: dict):
    return groq.Groq(api_key=GROQ_API_KEY, timeout=60).chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": instructions}, {"role": "user", "content": record}],
        temperature=0,
        max_completion_tokens=MAX_TOKENS,
        response_format={"type": "json_schema", "json_schema": {"name": "recommendation", "strict": True, "schema": form}},
    )
