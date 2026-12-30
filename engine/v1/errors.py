"""
Sentinel Errors of /v1

Each error has one fixed word (docs/api/errors.md, FR-008). The older addresses answer with the same refusals in their own form.
"""

from typing import Dict, List, Mapping, Optional, Tuple

from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as AnyRefusal

MORE = "https://github.com/OFF-rtk/sentinel/blob/main/docs/api/errors.md#"

ERRORS: Dict[str, Tuple[int, str]] = {
    "bad_value": (422, "A value is missing, unknown or not allowed."),
    "unreadable": (422, "The body is not JSON, or can't be read as it."),
    "too_large": (413, "The body is over 1 MB."),
    "too_slow": (408, "The body took longer than 10 seconds to arrive."),
    "unknown_action": (422, "This action is not in the settings of the app."),
    "proof_does_not_count": (422, "No action of the app takes this proof."),
    "test_only": (422, "Only a test key can ask for an answer."),
    "key_needed": (401, "A valid app key is needed."),
    "keys_away": (503, "The app key can't be checked now."),
    "no_session": (404, "No such session, or it has ended."),
    "no_sentence": (404, "There is no sentence to type in this session, or not any more."),
    "other_user": (403, "This session belongs to another user."),
    "other_device": (403, "This session was started for another device."),
    "login_first": (409, "Nobody has logged in in this session yet."),
    "after_login": (409, "Somebody has logged in in this session already."),
    "blocked": (409, "This session is blocked. A proof or a login doesn't change that."),
    "still_blocked": (429, "This session is blocked. Its questions are answered once per 10 seconds."),
    "old_batch": (409, "A newer batch, or another one with this number, was kept already."),
    "question_used": (409, "This question was asked before with something else in it."),
    "report_used": (409, "This report was sent before with something else in it."),
    "too_many": (429, "More than the app, the session or the user may send."),
    "not_kept": (503, "A part of Sentinel is away or busy. Nothing was kept or decided."),
    "no_such_address": (404, "There is no such address in /v1, or not with this method."),
    "internal": (500, "A mistake in Sentinel."),
}


class Refusal(HTTPException):
    """A refusal that both contracts know: a status and a text for the older addresses, a word for /v1."""

    def __init__(self, word: str, status: Optional[int] = None, detail: Optional[str] = None, headers: Optional[Dict[str, str]] = None,
                 where: Optional[List[str]] = None) -> None:
        super().__init__(status or ERRORS[word][0], detail or ERRORS[word][1], headers)
        self.word, self.where = word, where


def is_v1(path: str) -> bool:
    return path == "/v1" or path.startswith("/v1/")


def error(word: str, headers: Optional[Mapping[str, str]] = None, where: Optional[List[str]] = None, status: Optional[int] = None) -> JSONResponse:
    usual, says = ERRORS[word]
    if word == "too_many":
        headers = {"Retry-After": "1", **(headers or {})}
    body = {"word": word, "says": says, **({"where": where} if where else {}), "more": MORE + word}
    return JSONResponse({"error": body}, status or usual, headers)


def error_of(refusal: AnyRefusal) -> JSONResponse:
    """What FastAPI refuses by itself has no word: an address or a method that isn't there, or a body that can't be read."""
    if isinstance(refusal, Refusal):
        return error(refusal.word, refusal.headers, refusal.where)
    if refusal.status_code in (404, 405):
        return error("no_such_address", refusal.headers, status=refusal.status_code)
    return error("unreadable" if refusal.status_code in (400, 422) else "internal")


def error_of_values(problems: RequestValidationError, names: frozenset) -> JSONResponse:
    """Which fields are wrong, never what was in them. The name of a field that the contract doesn't have can be anything, so it isn't repeated."""
    found = problems.errors()
    if any(p["type"] == "json_invalid" for p in found):
        return error("unreadable")
    places = [".".join(str(part) if isinstance(part, int) or part in names else "?" for part in p["loc"][1:]) or "?" for p in found]
    return error("bad_value", where=list(dict.fromkeys(places))[:20])
