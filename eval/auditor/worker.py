"""Runs the review of one version of the auditor, in a process of its own. Started by measure.py, which sends a job on stdin.

The version's code is not changed. Only what it talks to is replaced before it is loaded: the database, Redis and Supabase
by lists in memory, and the class that asks the language model by one that also notes tokens and time. With fixed answers no model
is asked, the embedding model is replaced too, and every connection to the network is refused.
"""

import asyncio
import contextlib
import hashlib
import io
import json
import math
import os
import re
import socket
import sys
import time
from datetime import date
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

FIXED_TERMS = '["payment approval limits", "behavioral anomalies", "new device"]'
# Chosen by the case's name and not by what is in it: they are right only by accident, so nobody can take them for quality.
FIXED_FIRST = [
    '{"decision": "BLOCK", "confidence": 95, "reasoning": "FIXED ANSWER, no model was asked"}',
    '{"decision": "ALLOW", "confidence": 96, "reasoning": "FIXED ANSWER, no model was asked"}',
    '{"decision": "ALLOW", "confidence": 60, "reasoning": "FIXED ANSWER, unsure"}',
    '{"decision": "BLOCK", "confidence": 55, "reasoning": "FIXED ANSWER, unsure"}',
]
FIXED_SECOND = [
    '{"decision": "BLOCK", "confidence": 80, "reasoning": "FIXED ANSWER of the second model, no model was asked"}',
    '{"decision": "ALLOW", "confidence": 85, "reasoning": "FIXED ANSWER of the second model, no model was asked"}',
    "FIXED ANSWER with no JSON in it.",
]

now = SimpleNamespace(case="", run=0, calls=[], traces=[], results=[], waited=0.0, broken="")  # the review that is running
policies: list[dict] = []  # content, metadata, vector


class ProviderFailed(RuntimeError):
    pass


FIXED_FORM = [  # since issue 27. STD-00 is the policy that every review shows
    '{"decision": "BLOCK", "policies": ["STD-00"], "reason": "FIXED ANSWER, no model was asked"}',
    '{"decision": "ALLOW", "policies": ["STD-00"], "reason": "FIXED ANSWER, no model was asked"}',
    "FIXED ANSWER with no JSON in it.",
]


def fixed_answer(number: int, choices: list[str] | None = None) -> str:
    if choices is None:
        if number == 0:
            return FIXED_TERMS
        choices = FIXED_FIRST if number == 1 else FIXED_SECOND
    return choices[hashlib.sha256(f"{now.case}/{now.run}/{number}".encode()).digest()[0] % len(choices)]


def note(model: str, asked_for: str, usage: dict, seconds: float, finish: str | None, text: str) -> None:
    now.calls.append({"model": model, "asked_for": asked_for, "input": usage.get("prompt_tokens"), "output": usage.get("completion_tokens"),
                      "seconds": round(seconds, 3), "finish": finish, "text": text})  # finish "length": cut off at the limit


def patiently(ask):
    """Waits when Groq says that we ask too fast. That time isn't the review's, so it is taken off."""
    import groq
    for tries in range(6):
        started = time.perf_counter()
        try:
            return ask(), time.perf_counter() - started
        except groq.RateLimitError as e:
            pause = float(e.response.headers.get("retry-after") or 5 * 2 ** tries)
            if tries == 5 or pause > 120:
                now.broken = "RateLimitError"
                raise ProviderFailed("the provider's limit is used up") from e
            time.sleep(pause)
            now.waited += time.perf_counter() - started
        except Exception as e:
            now.broken = type(e).__name__  # v2.1 goes on without an answer; such a review must not count
            raise ProviderFailed(now.broken) from e
    raise AssertionError("unreachable")


def watch_langchain(job: dict) -> None:
    """ChatGroq, as the versions before issue 27 create it, with every call noted in now.calls."""
    import langchain_groq
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.messages import AIMessage
    from langchain_core.outputs import ChatGeneration, ChatResult

    real = langchain_groq.ChatGroq

    class Watched(BaseChatModel):
        asked_for: str
        model: str
        inner: Any = None

        @property
        def _llm_type(self) -> str:
            return "watched"

        def _generate(self, messages, stop=None, run_manager=None, **more) -> ChatResult:
            if self.inner is None:
                text = fixed_answer(len(now.calls))
                result = ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])
                usage = {"prompt_tokens": sum(len(str(m.content)) for m in messages) // 4, "completion_tokens": len(text) // 4}
                seconds = 0.0
                finish: str | None = "fixed"
            else:
                result, seconds = patiently(lambda: self.inner._generate(messages, stop=stop, **more))
                text = str(result.generations[0].message.content)
                usage = (result.llm_output or {}).get("token_usage") or {}
                finish = (result.generations[0].generation_info or {}).get("finish_reason")
            note(self.model, self.asked_for, usage, seconds, finish, text)
            return result

    def create(model: str, **settings):
        used = job["models"].get(model, model)
        inner = None
        if job["answers"] != "fixed":
            where = {"base_url": job["server"]} if job["server"] else {}
            inner = real(**{**settings, "model": used, "max_retries": 0, **where})
        return Watched(asked_for=model, model=used, inner=inner)

    setattr(langchain_groq, "ChatGroq", create)


def watch_groq(job: dict) -> None:
    """Groq's own client, as the auditor uses it since issue 27, with every call noted in now.calls."""
    import groq
    real = groq.Groq

    def client(**settings):
        inner = None
        if job["answers"] != "fixed":
            inner = real(**{**settings, "max_retries": 0, **({"base_url": job["server"]} if job["server"] else {})})

        def create(*, model: str, messages: list[dict], **more):
            used = job["models"].get(model, model)
            if inner is None:
                text = fixed_answer(len(now.calls), FIXED_FORM)
                note(used, model, {"prompt_tokens": sum(len(m["content"]) for m in messages) // 4, "completion_tokens": len(text) // 4},
                     0.0, "fixed", text)
                return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason="stop")])
            result, seconds = patiently(lambda: answer_or_refusal(inner, model=used, messages=messages, **more))
            if isinstance(result, groq.APIStatusError):  # the model failed, not the provider: noted, and the review goes on as it would
                note(used, model, {}, seconds, "refused", sys.modules["agents.model"].refused_form(result))  # type: ignore[attr-defined]
                raise result
            choice = result.choices[0]
            note(used, model, result.usage.model_dump() if result.usage else {}, seconds, choice.finish_reason, choice.message.content or "")
            return result
        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    def answer_or_refusal(inner, **request):
        try:
            return inner.chat.completions.create(**request)
        except groq.APIStatusError as e:
            known = getattr(sys.modules.get("agents.model"), "refused_form", lambda _: None)  # a version that doesn't know it can't go on
            if known(e) is None:
                raise
            return e

    setattr(groq, "Groq", client)


class WordEmbeddings:
    """Stands in for the embedding model with fixed answers: texts with the same words are near each other."""

    def __init__(self, *_, **__):
        pass

    def embed_query(self, text: str) -> list[float]:
        vector = [0.0] * 384
        for word in re.findall(r"[a-z]{4,}", text.lower()):
            vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % 384] += 1.0
        return vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    encode = embed_documents  # its name in sentence_transformers


def nearest(vector: list[float], most: int = 1) -> list[dict]:
    """What every version asks its database for: the nearest policies with a cosine similarity over 0.3."""
    def similarity(other: list[float]) -> float:
        lengths = math.hypot(*vector) * math.hypot(*other)
        return sum(a * b for a, b in zip(vector, other, strict=True)) / lengths if lengths else 0.0
    best = sorted(policies, key=lambda policy: similarity(policy["vector"]), reverse=True)[:most]
    return [policy for policy in best if similarity(policy["vector"]) > 0.3]


def module(name: str, **content) -> None:
    sys.modules[name] = ModuleType(name)
    sys.modules[name].__dict__.update(content)


def replace_the_outside(job: dict) -> None:
    module("dotenv", load_dotenv=lambda *_, **__: False)  # no .env is read, whatever lies next to the code
    module("redis", from_url=lambda *_, **__: None, ConnectionError=ConnectionError)
    if job["answers"] == "fixed" or job["server"]:
        module("langchain_huggingface", HuggingFaceEmbeddings=WordEmbeddings)
        module("sentence_transformers", SentenceTransformer=WordEmbeddings)
        sys.modules["transformers"] = None  # type: ignore[assignment]  # LangChain would load it, and PyTorch: 4 seconds each start
    if job["answers"] == "fixed":
        def refuse(*_):
            raise RuntimeError("with fixed answers nothing may be contacted")
        socket.socket.connect = socket.socket.connect_ex = refuse  # type: ignore[method-assign, assignment]
    if (Path(job["code"]) / "agents" / "model.py").exists():
        watch_groq(job)
    else:
        watch_langchain(job)


# --- One adapter per way the auditor was built. Each returns a function that reviews one record.

def old_review():
    """v2.1: Supabase and Redis. What it did is read from its traces; the last one says what happened to the user."""
    class Table:
        def insert(self, row):
            now.traces.append((row["agent_role"], row["status"], row["output"]))
            return self

        def execute(self):
            return None

    class Client:
        def table(self, _):
            return Table()

        def rpc(self, _, given):
            return SimpleNamespace(execute=lambda: SimpleNamespace(data=nearest(given["query_embedding"])))

    class Store:
        @staticmethod
        def from_documents(documents, embeddings, **_):
            keep([(d.page_content, d.metadata) for d in documents], embeddings)

    module("supabase", create_client=lambda *_: Client(), Client=Client)
    module("langchain_community")
    module("langchain_community.vectorstores", SupabaseVectorStore=Store)
    from setup import setup_rag
    setup_rag.ingest_policies()
    import main

    def review(record: dict) -> dict:
        asyncio.run(main.process_audit_log(record))
        said: dict = next((out for role, status, out in now.traces if role in ("JUDGE", "CISO") and status == "COMPLETED"), {})
        ends = {(role, status) for role, status, _ in now.traces}
        if ("ENFORCER", "THINKING") in ends:
            outcome = "BLOCK"
        elif ends & {("ENFORCER", "IDLE"), ("ENFORCER", "FALSE_POSITIVE_PARDONED")}:
            outcome = "ALLOW"
        elif any(role == "TRIAGE" and out.get("risk") == "LOW" for role, _, out in now.traces):
            return {"outcome": "ALLOW", "word": None, "confidence": None, "reason": "cleared without a model"}
        else:
            outcome = "FAILED"
        return {"outcome": outcome, "word": said.get("verdict"), "confidence": said.get("confidence"),
                "reason": said.get("reason") or next((o["error"] for *_, o in now.traces if "error" in o), "")}
    return review


def review_since_issue_24():
    """Postgres: the review ends in one row of auditor.reviews."""
    def execute(sql: str, given: dict) -> list[dict]:
        if "FROM auditor.documents" in sql:
            return nearest(json.loads(given["vector"]), int(re.findall(r"LIMIT (\d+)", sql)[0]))
        if "INTO auditor.agent_traces" in sql:
            now.traces.append((given["role"], given["status"], None))
        elif "INTO auditor.reviews" in sql:
            now.results.append(given)
        else:
            raise RuntimeError(f"the measuring tool doesn't know this statement: {sql}")
        return []

    module("agents.database", execute=execute, connect=None)
    import main
    from agents.policies import POLICIES
    from agents.utils import get_embeddings
    keep([(p.page_content, p.metadata) for p in POLICIES], get_embeddings())

    def review(record: dict) -> dict:
        try:
            main.process_audit_log({**record, "app": "first"})
        except Exception as e:  # it would be tried again, then wait for a person
            return {"outcome": "FAILED", "word": None, "confidence": None, "reason": type(e).__name__}
        [result] = now.results
        outcome = {"RECOMMENDED": result["recommendation"], "CLEARED": "ALLOW", "WAITS_FOR_PERSON": "PERSON"}[result["outcome"]]
        return {"outcome": outcome, "word": result["recommendation"], "confidence": result.get("confidence"),
                "reason": "cleared without a model" if result["outcome"] == "CLEARED" else result["reason"]}
    return review


def keep(texts: list[tuple[str, dict]], embeddings) -> None:
    vectors = embeddings.embed_documents([content for content, _ in texts])
    policies.extend({"content": c, "metadata": m, "vector": v} for (c, m), v in zip(texts, vectors, strict=True))


def main_() -> None:
    job = json.load(sys.stdin)
    code = Path(job["code"])
    sys.path.insert(0, str(code))
    os.environ.update(GROQ_API_KEY=os.environ.get("GROQ_API_KEY") or "no-key", SUPABASE_URL="none", SUPABASE_KEY="none", REDIS_URL="",
                      DATABASE_URL="", SMTP_USER="", SMTP_PASS="")
    replace_the_outside(job)
    with contextlib.redirect_stdout(io.StringIO()):
        if (code / "setup" / "setup_rag.py").exists():
            review = old_review()
        elif (code / "agents" / "reviews.py").exists():
            review = review_since_issue_24()
        else:
            sys.exit("the measuring tool has no adapter for this version (eval/auditor/worker.py)")

    failed = 0
    with open(job["out"], "a") as out:
        for item in job["todo"]:
            now.__dict__.update(case=item["case"], run=job["run"], calls=[], traces=[], results=[], waited=0.0, broken="")
            started = time.perf_counter()
            with contextlib.redirect_stdout(io.StringIO()):
                answer = review(json.loads(json.dumps(item["record"])))
            seconds = time.perf_counter() - started - now.waited
            if now.broken:
                print(f"{item['case']}: not measured, {now.broken}", file=sys.stderr)
                failed += 1
                if failed == 3:
                    sys.exit("stopped: the provider failed 3 times")
                continue
            line = {**job["line"], "date": date.today().isoformat(), "case": item["case"], "run": job["run"],
                    "record": item["fingerprint"], **answer, "seconds": round(seconds, 3), "calls": now.calls}
            out.write(json.dumps(line, ensure_ascii=True) + "\n")
            out.flush()


if __name__ == "__main__":
    main_()
