"""What a lift and a proof change in a session, field by field (issue 54). No Redis: what would be saved is caught."""

from dataclasses import fields

import pytest

from persistence.session_repository import KeyboardState, MouseState, SessionRepository, SessionState

FORGOTTEN = {"mode", "strikes", "consecutive_allows", "challenge_entered_ts", "trust_score", "proven_at", "proofs", "keyboard_window_count", "missed_batches",
             "last_decision", "was_blocked", "sentence"}
NOTED = {"lift", "last_strike_decay_ts", "input_before_lift"}  # they get a new value that says what happened
KEPT = {
    "user_id", "device_id", "open", "logged_in", "started_ts",  # whose session it is
    "last_keyboard_batch_id", "last_mouse_batch_id", "last_batch",  # else an old batch could be sent again
    "strict_until", "strict_by",  # other sessions on the device. Which of them were lifted is_strict() in session_repository.py asks
    "input_before_login", "silent_since_login",  # whether anything came in this part of the session, and that isn't known any better after a lift
    "damaged_model", "typing_model_version",  # the user's model, not what happened here
    "learning_suspended_until", "last_clean_activity_ts",  # ends by itself after 30 seconds, and only holds learning back
    "strikes_given",  # a count that only grows. A proof that is sent again compares it with its first try (issue 68)
    "last_activity_ts", "last_verified_ts", "last_risk", "last_eval_ts", "last_eval_id",  # when and what was asked last
}


def full_session():
    """Every field has a value that a new session doesn't have."""
    special = {"proofs": {"code": 5.0}, "strict_by": {"other": (9e15, 3)}, "input_before_lift": False, "logged_in": False, "mode": "CHALLENGE", "lift": 3,
               "sentence": {"number": 1, "asked": "x", "shown_at": 5.0, "tries": 1, "attempt": "a", "passed": True}}
    by_type = {"str": "x", "float": 7.0, "int": 7, "bool": True}
    values = {f.name: special.get(f.name, by_type.get(str(f.type).removeprefix("Optional[").removesuffix("]"))) for f in fields(SessionState)}
    assert None not in values.values(), "give the new field a value here"
    return SessionState(**values)


@pytest.fixture
def repo(monkeypatch):
    repo = object.__new__(SessionRepository)
    repo.saved = []
    for name, answer in {"get_session": full_session(), "get_keyboard_state": KeyboardState(processor={"keystroke_count": 4}), "get_mouse_state": MouseState()}.items():
        monkeypatch.setattr(repo, name, lambda _, answer=answer: answer, raising=False)
    monkeypatch.setattr(repo, "save", lambda _, session, **more: repo.saved.append((session, more)), raising=False)
    monkeypatch.setattr(repo, "_strict_key", lambda *_: "STRICT", raising=False)
    monkeypatch.setattr(repo, "_keyboard_key", lambda _: "KEYBOARD", raising=False)
    monkeypatch.setattr(repo, "_mouse_key", lambda _: "MOUSE", raising=False)
    return repo


def test_every_field_of_a_session_is_forgotten_or_kept_at_a_lift(repo):
    names = {f.name for f in fields(SessionState)}
    assert FORGOTTEN | NOTED | KEPT == names, "say for the new field what a lift does with it, here and in start_over()"
    assert len(FORGOTTEN) + len(NOTED) + len(KEPT) == len(names)
    before, new = full_session(), SessionState()
    assert repo.start_over("s", 4)
    [(after, more)] = repo.saved
    assert {n: getattr(after, n) for n in FORGOTTEN} == {n: getattr(new, n) for n in FORGOTTEN}
    assert {n: getattr(after, n) for n in KEPT} == {n: getattr(before, n) for n in KEPT}
    assert (after.lift, after.input_before_lift) == (4, True) and after.last_strike_decay_ts > before.last_strike_decay_ts
    assert more == {"also": {"KEYBOARD": None, "MOUSE": None}}


@pytest.mark.parametrize("lift", [2, 3])
def test_a_lift_is_handled_once(repo, lift):
    assert not repo.start_over("s", lift) and not repo.saved


def test_only_a_full_proof_ends_that_the_device_is_strict(repo):
    """One that only some actions take answers for those, and changes nothing else (D-096)."""
    before = full_session()
    repo.prove_session("s", "email", full=False)
    [(weak, more)] = repo.saved
    assert {n: getattr(weak, n) for n in KEPT | FORGOTTEN | NOTED if n != "proofs"} == {n: getattr(before, n) for n in KEPT | FORGOTTEN | NOTED if n != "proofs"}
    assert set(weak.proofs) == {"code", "email"} and not more.get("also")
    repo.prove_session("s", "code", full=True)
    full, more = repo.saved[-1]
    assert (full.strict_by, full.strict_until, more["also"]) == ({}, 0.0, {"STRICT": None, "KEYBOARD": None})
