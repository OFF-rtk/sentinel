"""
A sentence to type instead of a code (issue 57, FR-018, US6, D-042, D-043).

It answers one question about one harmless action, and changes nothing else: no device becomes known, nothing is learned, and nothing that counts for a
big action gets milder (P-108). What was typed is compared and forgotten.
"""

import json
import logging
import time
import uuid

import psycopg
import pytest

from conftest import REPO
from core.sentences import COUNTS_FOR, FASTEST, SENTENCES, TRIES
from main import state
from tests.test_bad_input import empty_redis, stored as everything_stored  # noqa: F401 (a fixture for each test here)
from tests.v1.helpers import ANNA, BOB, SETTINGS, Shop, Visit, action, at, word
from tests.v1.test_full_allow import EVIDENCE, LONDON, NEW_YORK, assert_not_milder, from_place, map_of_places, on_a_new_device, silent, stored, strange_typing, strict_device, twin  # noqa: F401 (a fixture)

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

HARMLESS = {**action("relaxed", "go_on", ("code", "email", "passkey")), "sentence": True}
WITH_IT = {"actions": {**SETTINGS["actions"], "language": HARMLESS, "theme": HARMLESS}}


@pytest.fixture
def shop(shop):
    shop.use(WITH_IT)
    return shop


def keys_for(text, pace=120.0, start=5_000.0):
    """Each character with the time it was typed. None: a wrong one."""
    return [{"character": c, "at": start + n * pace} for n, c in enumerate(text)]


def submit(visit, typed, user=ANNA, attempt=None, **more):
    return visit.shop.post(f"/v1/sessions/{visit.id}/sentence", {"attempt": attempt or str(uuid.uuid4()), "user": user, "typed": typed}, **more)


def shown_long_ago(visit, seconds=30):
    """The person needed this long to type. The tests don't wait."""
    key = f"{visit.shop.name}:SESSION:{visit.id}"
    session = json.loads(state.repo.client.get(key))
    session["sentence"]["shown_at"] -= seconds * 1000.0
    state.repo.client.set(key, json.dumps(session), keepttl=True)


def challenged(shop, name="language", user=ANNA, visit=None, **more):
    """A new device asks for something harmless and gets a sentence."""
    visit = visit or Visit(shop, user).like_a_person()
    answer = visit.answer(name, user=user, **more)
    assert answer["decision"] == "challenge" and answer["sentence"] in SENTENCES, answer
    shown_long_ago(visit)
    return visit, answer["sentence"]


def passes(visit, sentence, user=ANNA):
    reply = submit(visit, keys_for(sentence), user)
    assert (reply.status_code, reply.json()) == (200, {"passed": True, "tries_left": TRIES - 1}), reply.text


# --- The sentences ---------------------------------------------------------------------------

def test_the_sentences_can_be_typed_on_every_keyboard():
    """One sample of typing is 50 presses. Small letters and single spaces only: no phone changes them, no layout lacks them."""
    assert len(SENTENCES) >= 30 and len(set(SENTENCES)) == len(SENTENCES)
    for sentence in SENTENCES:
        assert 60 <= len(sentence) <= 80, (len(sentence), sentence)
        assert set(sentence) <= set("abcdefghijklmnopqrstuvwxyz ") and "  " not in sentence and sentence == sentence.strip()


def test_not_always_the_same_one(shop):
    visit = Visit(shop, ANNA).like_a_person()
    assert len({visit.answer("language")["sentence"] for _ in range(12)}) > 1


# --- Enough for a harmless action --------------------------------------------------------------

def test_a_whole_sentence_is_enough(shop):
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    answer = visit.answer("language")
    assert (answer["decision"], answer["sentence"]) == ("allow", None)


def test_the_apps_own_proof_stays_the_other_way(shop):
    visit = Visit(shop, ANNA).like_a_person()
    assert visit.answer("language")["proofs"] == ["code", "email", "passkey"]
    assert visit.prove(proof="email").decision("language") == "allow"


@pytest.mark.parametrize("typed", [
    lambda s: keys_for(s[:-1]), lambda s: keys_for(s[: len(s) // 2]), lambda s: [], lambda s: keys_for(s + "x"),
    lambda s: keys_for([*s[:10], None, *s[11:]]), lambda s: keys_for([*s[:10], "#", *s[11:]]), lambda s: keys_for(s[::-1]),
    lambda s: keys_for(s, pace=0), lambda s: keys_for(s, pace=FASTEST * 900),
], ids=["one short", "half", "nothing", "one more", "a wrong one", "another character", "another order", "pasted", "faster than anybody"])
def test_anything_else_is_not_enough(shop, typed):
    visit, sentence = challenged(shop)
    assert submit(visit, typed(sentence)).json() == {"passed": False, "tries_left": TRIES - 1}
    assert visit.decision("language") == "challenge"


def test_the_engines_own_clock_counts_too(shop):
    """A program can invent the times. It can't make the engine's clock go faster."""
    visit = Visit(shop, ANNA).like_a_person()
    sentence = visit.answer("language")["sentence"]
    assert submit(visit, keys_for(sentence)).json()["passed"] is False


def test_corrected_characters_have_later_times(shop):
    visit, sentence = challenged(shop)
    typed = keys_for(sentence)
    typed[7]["at"] = typed[-1]["at"] + 900
    assert submit(visit, typed).json()["passed"] is True


def test_a_wrong_one_can_be_corrected_but_not_for_ever(shop):
    visit, sentence = challenged(shop)
    for left in range(TRIES - 1, -1, -1):
        assert submit(visit, keys_for("no")).json() == {"passed": False, "tries_left": left}
    assert word(submit(visit, keys_for(sentence))) == (404, "no_sentence")
    assert visit.decision("language") == "challenge"


def test_the_same_request_again_gets_the_same_answer(shop):
    """The answer got lost on its way."""
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    passes(visit, sentence)
    assert visit.decision("language") == "allow"


def test_a_try_whose_answer_got_lost_counts_once(shop):
    """The app's server sends the same try again. Two at the same moment are one, too."""
    from concurrent.futures import ThreadPoolExecutor
    visit, sentence = challenged(shop)
    with ThreadPoolExecutor(4) as many:
        same = list(many.map(lambda _: submit(visit, keys_for("no"), attempt="a").json(), range(4)))
    assert same == [{"passed": False, "tries_left": TRIES - 1}] * 4
    for n in range(TRIES - 1):
        last = submit(visit, keys_for("no"), attempt=f"b{n}").json()
    assert last == {"passed": False, "tries_left": 0} == submit(visit, keys_for("no"), attempt=f"b{TRIES - 2}").json()
    assert word(submit(visit, keys_for(sentence), attempt="c")) == (404, "no_sentence")


def test_a_try_that_could_not_be_kept_did_not_happen(shop, monkeypatch):
    from redis.exceptions import ConnectionError as Away
    visit, sentence = challenged(shop)
    before = visit.state()

    def away(*_, **__):
        raise Away("gone")
    with monkeypatch.context() as broken:
        broken.setattr(type(state.repo), "save", away)
        assert submit(visit, keys_for(sentence), attempt="a").status_code == 503
    assert visit.state() == before and visit.decision("withdraw") == "challenge"
    assert submit(visit, keys_for(sentence), attempt="a").json() == {"passed": True, "tries_left": TRIES - 1}


def test_tries_never_use_up_the_apps_reports(shop, monkeypatch):
    """Everybody with a page can send tries. If they counted as reports, a flood of them would stop the codes of all others."""
    visit, sentence = challenged(shop)
    with monkeypatch.context() as full:
        full.setattr(state.repo, "STREAM_RATE_LIMIT", 0)  # a session has only so many a second, like batches
        assert word(submit(visit, keys_for("no"))) == (429, "too_many")
    assert visit.state()["sentence"]["tries"] == 0
    passes(visit, sentence)
    assert not list(state.repo.client.scan_iter(f"{shop.name}:APP_REPORT_RATE*"))


@pytest.mark.parametrize("typed_before", [False, True])
def test_a_sentence_from_before_a_lift_does_not_count(shop, typed_before):
    """Also when Redis was away while the block was written, so that the session still holds the sentence. And the lift isn't undone by it."""
    visit, sentence = challenged(shop)
    if typed_before:
        passes(visit, sentence)
    open_one = visit.state()["sentence"]
    visit.like_a_robot()
    assert visit.decision("language") == "block"
    key = f"{shop.name}:SESSION:{visit.id}"
    state.repo.client.set(key, json.dumps({**visit.state(), "sentence": open_one}), keepttl=True)
    shop.owner.execute("UPDATE engine.blocks SET lifted_at = now() WHERE app = %s", (shop.name,))
    assert word(submit(visit, keys_for(sentence))) == (404, "no_sentence")
    after = visit.state()
    assert after["lift"] > 0 and after["sentence"] is None and after["mode"] == "NORMAL" and after["strikes"] == 0
    assert visit.decision("language") == "challenge"


def test_the_same_question_again_shows_the_same_sentence(shop):
    visit = Visit(shop, ANNA).like_a_person()
    question = visit.question("language")
    first, second = (shop.post("/v1/decisions", question).json() for _ in range(2))
    assert first == second and first["sentence"]
    shown_long_ago(visit)
    passes(visit, first["sentence"])


# --- Not for a later challenge, another action, or somebody else --------------------------------

def test_it_answers_one_question(shop):
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    assert [visit.decision("language") for _ in range(2)] == ["allow", "challenge"]


def test_it_is_for_the_action_that_was_asked(shop):
    visit, sentence = challenged(shop, details={"to": "de"})
    passes(visit, sentence)
    assert visit.decision("theme", details={"to": "de"}) == "challenge"


def test_it_is_for_the_details_that_were_asked(shop):
    visit, sentence = challenged(shop, details={"to": "de"})
    passes(visit, sentence)
    assert visit.decision("language", details={"to": "fr"}) == "challenge"


def test_it_ends_after_five_minutes(shop, monkeypatch):
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    at(COUNTS_FOR, monkeypatch)
    assert visit.decision("language") == "challenge"


def test_nobody_can_type_it_after_five_minutes(shop, monkeypatch):
    visit, sentence = challenged(shop)
    at(COUNTS_FOR, monkeypatch)
    assert word(submit(visit, keys_for(sentence))) == (404, "no_sentence")


def test_it_is_for_one_session_and_one_user(shop):
    visit, sentence = challenged(shop)
    other = Visit(shop, ANNA).like_a_person(seed=2)
    assert word(submit(other, keys_for(sentence))) == (404, "no_sentence")
    assert word(submit(visit, keys_for(sentence), user=BOB)) == (403, "other_user")
    assert other.decision("language") == "challenge"
    stranger = Shop(shop.http, shop.owner, WITH_IT)
    assert word(stranger.post(f"/v1/sessions/{visit.id}/sentence", {"attempt": "1", "user": ANNA, "typed": keys_for(sentence)})) == (404, "no_session")


def test_two_questions_at_once_use_it_once(shop):
    from concurrent.futures import ThreadPoolExecutor
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    with ThreadPoolExecutor(4) as many:
        answers = list(many.map(lambda _: visit.decision("language"), range(4)))
    assert answers.count("allow") == 1


def test_a_question_that_got_no_answer_does_not_use_it_up(shop, monkeypatch):
    from persistence.audit_logger import AuditLogger, RecordError
    visit, sentence = challenged(shop)
    passes(visit, sentence)

    def full(*_):
        raise RecordError("the disk is full")
    with monkeypatch.context() as broken:
        broken.setattr(AuditLogger, "save", full)
        assert visit.ask("language").status_code == 503
    assert visit.decision("language") == "allow"


def test_a_block_ends_it(shop):
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    visit.like_a_robot()
    assert visit.decision("language") == "block"
    assert visit.state()["sentence"] is None
    assert word(submit(visit, keys_for(sentence))) == (409, "blocked")


# --- Only where the settings say so, and never for money, payout method, email or the login -------

@pytest.mark.parametrize("name", ["withdraw", "relaxed one", "strict one"])
def test_other_actions_get_no_sentence(shop, name):
    visit = Visit(shop, ANNA).like_a_person()
    answer = visit.answer(name)
    assert (answer["decision"], answer["sentence"]) == ("challenge", None)
    assert word(submit(visit, keys_for(SENTENCES[0]))) == (404, "no_sentence")


def test_after_a_sentence_a_withdrawal_still_needs_a_code(shop):
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    assert visit.decision("withdraw") == "challenge"
    assert visit.decision("language") == "allow"
    answer = visit.answer("withdraw")
    assert (answer["decision"], answer["reasons"], answer["proofs"]) == ("challenge", ["unknown_device"], ["code", "passkey"])


@pytest.mark.parametrize("name", [
    "Refund", "refund order", "send funds", "Send-Funds", "cash out", "CashOut", "cash_out", "add beneficiary", "Add-Beneficiary", "change card", "wallet address",
    "sign in", "Sign-In", "sign_on", "log on", "two factor", "turn off 2FA", "recovery phone", "close account", "delete account", "change I B A N", "e_mail", "pass word",
    "with-draw", "new api key", "buy credit", "reset PIN code", "change phone number", "crypto out", "change address", "add authenticator", "gift voucher", "repay loan", "pre-pay",
])
def test_the_settings_know_such_names_in_every_spelling(shop, name):
    with pytest.raises(psycopg.Error, match="sentence"):
        shop.use({"actions": {name: HARMLESS}})


@pytest.mark.parametrize("name, word", [("change pin", "pin"), ("Log-On page", "logon"), ("send OTP", "otp"), ("changePassword", "password"), ("changepassword", "password"),
                                        ("PassWord", "password"), ("cash_out", "cash"), ("e-mail", "email"), ("close my card", "card"), ("i b a n", "iban")])
def test_the_refusal_names_the_word(shop, name, word):
    """So whoever reads it knows what to change."""
    with pytest.raises(psycopg.Error, match=f'"{name}".* "{word}" in it.*another name'):
        shop.use({"actions": {name: HARMLESS}})


@pytest.mark.parametrize("name", ["change language", "theme", "discard draft", "design interface", "assign inbox", "profile picture", "time zone", "sort order", "mute notifications",
                                  "newsletter", "shopping list", "display name", "opinion", "spin the wheel",
                                  # words that are only there when the spaces are taken out, or inside of another word (review of PR 65)
                                  "change logo name", "do not push", "print footprint", "compass widget", "confirm family", "mute microphone", "mini banner", "blog index",
                                  "sign input", "wildcard search", "fundamentals", "ChangeLogoName"])
def test_the_settings_take_harmless_names(shop, name):
    assert shop.use({"actions": {name: HARMLESS}})


@pytest.mark.parametrize("name, change", [
    ("login", {}), ("withdraw", {}), ("change payout account", {}), ("change e-mail", {}), ("transfer", {}), ("change password", {}),
    ("language", {"strictness": "strict"}), ("language", {"without_answer": "hold"}), ("language", {"without_answer": "ask_for_proof"}), ("language", {"sentence": "yes"}),
])
def test_the_settings_refuse_it_for_what_matters(owner, shop, name, change):
    with pytest.raises(psycopg.Error, match="sentence"):
        shop.use({"actions": {name: {**HARMLESS, **change}}})
    assert shop.use({"actions": {name: {**HARMLESS, "without_answer": "hold", "sentence": False}}})


def test_settings_that_change_in_between_count(shop):
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    shop.use({"actions": {**WITH_IT["actions"], "language": {**HARMLESS, "sentence": False}}})
    answer = visit.answer("language")
    assert (answer["decision"], answer["sentence"]) == ("challenge", None)


# --- It is no proof: nothing else changes (P-108) -------------------------------------------------

def test_it_makes_no_device_known_and_teaches_nothing(shop):
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    assert visit.decision("language") == "allow"
    assert shop.rows("user_context") == [] and shop.rows("user_behavior_models") == [] and shop.rows("outcomes") == []
    assert Visit(shop, ANNA).like_a_person(seed=2).decision("language") == "challenge"
    assert {r["security_enforcement"]["mfa_status"] for r in shop.records()} == {"not_verified"}


def test_on_a_known_device_it_teaches_nothing_either(shop):
    shop.known(ANNA)
    visit = strange_typing(Visit(shop, ANNA).like_a_person())
    challenged(shop, visit=visit)
    before = stored(shop, "KEYBOARD_STATE", "MOUSE_STATE", "STRICT", "LAST_PLACE")
    passes(visit, SENTENCES[visit.state()["sentence"]["number"]])
    assert visit.decision("language") == "allow"
    assert stored(shop, "KEYBOARD_STATE", "MOUSE_STATE", "STRICT", "LAST_PLACE") == before
    assert shop.rows("user_behavior_models") == []
    assert visit.answer("withdraw")["reasons"] == ["unusual_typing"]


def test_the_session_changes_only_where_it_must(shop):
    visit, sentence = challenged(shop)
    before = visit.state()
    passes(visit, sentence)
    assert {k for k, v in visit.state().items() if v != before[k]} == {"sentence"}
    assert visit.decision("language") == "allow"
    only_about_the_question = {"last_decision", "last_risk", "last_eval_ts", "last_eval_id", "last_activity_ts", "last_verified_ts", "last_strike_decay_ts", "sentence"}
    assert {k for k, v in visit.state().items() if v != before[k]} <= only_about_the_question


@pytest.mark.parametrize("evidence", [silent, strict_device, on_a_new_device])
def test_a_quiet_session_changes_as_little(shop, map_of_places, evidence):  # noqa: F811
    """The risk is low here and only something is missing, so without a rule for sentences this allow would count as one for every action."""
    visit = twin(shop, ANNA, evidence)
    visit.send(number=visit.number + 3)
    challenged(shop, visit=visit, **from_place(NEW_YORK))
    before, others = visit.state(), stored(shop, "KEYBOARD_STATE", "MOUSE_STATE", "STRICT", "LAST_PLACE")
    passes(visit, SENTENCES[visit.state()["sentence"]["number"]])
    answer = visit.answer("language", **from_place(NEW_YORK))
    assert (answer["decision"], "behaviour_incomplete" in answer["missing"]) == ("allow", True)
    after = visit.state()
    assert (after["missed_batches"], after["consecutive_allows"], after["trust_score"]) == (2, before["consecutive_allows"], before["trust_score"])
    assert stored(shop, "KEYBOARD_STATE", "MOUSE_STATE", "STRICT", "LAST_PLACE") == others
    assert "behaviour_incomplete" in visit.answer("withdraw", **from_place(NEW_YORK))["missing"]


@pytest.mark.parametrize("evidence", EVIDENCE)
def test_a_sentence_never_makes_a_big_action_milder(shop, map_of_places, evidence):  # noqa: F811
    """As in test_full_allow.py: two users with the same evidence, and one of them types a sentence for something small first."""
    direct, after = twin(shop, "u-direct", evidence), twin(shop, "u-after", evidence)
    told, used = set(), 0
    for _ in range(3):
        answer = after.answer("language", user=after.user, **from_place(NEW_YORK))
        if answer["decision"] == "allow":  # without a sentence, a full allow tells once that something is missing
            told |= set(answer["missing"]) & {"behaviour_incomplete"}
        if answer["sentence"]:
            shown_long_ago(after)
            passes(after, answer["sentence"], after.user)
            told_now = after.answer("language", user=after.user, **from_place(NEW_YORK))
            assert told_now["decision"] == "allow"
            used += 1
    if evidence.__name__ in ("typed_strangely", "jumped", "far_away", "strict_device", "only_downs", "silent", "on_a_new_device"):
        assert used, "this evidence should have asked for a sentence"
    for name in ("strict one", "withdraw"):
        assert_not_milder(told, after.answer(name, user=after.user, **from_place(NEW_YORK)), direct.answer(name, user=direct.user, **from_place(NEW_YORK)))
    next_ones = [Visit(shop, v.user).like_a_person(seed=4).answer("withdraw", user=v.user, **from_place(NEW_YORK)) for v in (after, direct)]
    assert_not_milder(set(), *next_ones)


def windows(shop, user):
    return sorted(shop.owner.execute("SELECT model_type, feature_window_count FROM engine.user_behavior_models WHERE app = %s AND user_id = %s", (shop.name, user)).fetchall())


def with_a_code(shop, user, evidence, sentence):
    """The same evidence and the same code. With a sentence or without must make no difference."""
    visit = twin(shop, user, evidence)
    answer = visit.answer("language", user=user, **from_place(NEW_YORK))
    if sentence and answer["sentence"]:
        shown_long_ago(visit)
        passes(visit, answer["sentence"], user)
    visit.prove(user=user, proof="code")
    decision = visit.decision("language", user=user, **from_place(NEW_YORK))
    now, session = time.time() * 1000.0, visit.state()
    pause = session.pop("learning_suspended_until") > now, session.pop("last_clean_activity_ts") is None
    changes_with_time = {"started_ts", "last_risk", "last_eval_ts", "last_eval_id", "last_activity_ts", "last_verified_ts", "last_strike_decay_ts", "proven_at", "proofs", "challenge_entered_ts",
                         "user_id", "last_batch", "strict_by", "strict_until", "trust_score", "strikes"}
    return decision, pause, windows(shop, user), {k: v for k, v in session.items() if k not in changes_with_time}


@pytest.mark.parametrize("evidence", EVIDENCE)
def test_a_code_does_the_same_with_and_without_a_sentence(shop, map_of_places, evidence):  # noqa: F811
    assert with_a_code(shop, "u-both", evidence, True) == with_a_code(shop, "u-code", evidence, False)


@pytest.mark.parametrize("sentence", [False, True], ids=["code only", "sentence and code"])
def test_a_sentence_does_not_end_a_pause_in_learning(shop, map_of_places, monkeypatch, sentence):  # noqa: F811
    """After impossible travel nothing is learned for 30 seconds, also when a code answers (review of PR 65)."""
    shop.known(ANNA)
    home = Visit(shop, ANNA).like_a_person()
    assert home.decision("withdraw", **from_place(LONDON)) == "allow"
    before = windows(shop, ANNA)
    away = Visit(shop, ANNA).like_a_person(seed=2)
    answer = away.answer("language", **from_place(NEW_YORK))
    assert (answer["decision"], answer["reasons"]) == ("challenge", ["fast_travel"])
    if sentence:
        shown_long_ago(away)
        passes(away, answer["sentence"])
    at(40, monkeypatch)
    assert away.prove(proof="code").decision("language", **from_place(NEW_YORK)) == "allow"
    assert away.state()["learning_suspended_until"] > time.time() * 1000.0 + 20_000
    assert away.like_a_person(seed=3).decision("withdraw", **from_place(NEW_YORK)) == "allow"
    assert before and windows(shop, ANNA) == before


def test_the_record_says_what_answered(shop, database):
    """So a person who reads it knows why a new device was allowed, and the auditor never takes it for a proven one."""
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    visit.answer("language")
    visit.prove(proof="email").answer("language")
    rows = shop.owner.execute("SELECT payload #>> '{sentinel_analysis,decision}', typed_sentence FROM engine.audit_logs WHERE app = %s ORDER BY id", (shop.name,)).fetchall()
    assert rows == [("CHALLENGE", False), ("ALLOW", True), ("ALLOW", False)]


def test_the_auditor_does_not_take_it_for_a_proof_of_the_device(shop, database):
    visit, sentence = challenged(shop)
    passes(visit, sentence)
    visit.answer("language")
    event = shop.records()[0]["event_id"]

    def proven():
        with psycopg.connect(database["auditor"]) as conn:
            return conn.execute("SELECT auditor.new_device_proven(%s)", (event,)).fetchone()[0]
    assert proven() is False
    visit.prove(proof="code").answer("language")
    assert proven() is True


# --- What was typed is nowhere ----------------------------------------------------------------------

def test_the_characters_are_stored_and_logged_nowhere(shop, database, caplog):
    caplog.set_level(logging.DEBUG)
    visit, sentence = challenged(shop)
    typed = keys_for(sentence)
    typed[4]["character"] = "\u2603"  # one that is easy to find
    assert submit(visit, typed).json()["passed"] is False
    passes_later = submit(visit, keys_for(sentence))
    assert passes_later.json() == {"passed": True, "tries_left": TRIES - 2}
    visit.answer("language")
    kept = [json.dumps(everything_stored(database), default=str, ensure_ascii=False), caplog.text,
            *(str(state.repo.client.get(k)) for k in state.repo.client.scan_iter(f"{shop.name}:*") if state.repo.client.type(k) == "string")]
    assert ANNA in "".join(kept)  # the search finds what is there
    for text in kept:
        assert "\u2603" not in text and "\\u2603" not in text and sentence not in text and '"character"' not in text


@pytest.mark.parametrize("typed", [[{"character": "secret word", "at": 1.0}], [{"character": "\u2603", "at": "\u2603"}], [{"character": "a", "at": 1.0, "secret word": 1}], "secret word",
                                   [{"character": "a", "at": 1.0}] * 201, [{"at": 1.0}], [{"character": "", "at": 1.0}]])
def test_an_error_never_repeats_what_was_typed(shop, typed, caplog):
    visit, _ = challenged(shop)
    reply = submit(visit, typed)
    assert word(reply) == (422, "bad_value")
    for text in (reply.text, caplog.text):
        assert "secret word" not in text and "\u2603" not in text and "\\u2603" not in text
    assert visit.state()["sentence"]["tries"] == 0  # a mistake of the app is no try


# --- Test keys -------------------------------------------------------------------------------------------

def test_a_test_key_gets_a_sentence_too(shop):
    question = Visit(shop, ANNA).question("language", session="ses_test_x")
    answer = shop.post("/v1/decisions", question, key=shop.test_key).json()
    assert (answer["decision"], answer["sentence"]) == ("challenge", SENTENCES[0])
    path = "/v1/sessions/ses_test_x/sentence"
    for text, passed in ((SENTENCES[0], True), (SENTENCES[0][:-1], False)):
        reply = shop.post(path, {"attempt": "1", "user": ANNA, "typed": keys_for(text)}, key=shop.test_key)
        assert (reply.status_code, reply.json()) == (200, {"passed": passed, "tries_left": TRIES - 1})
    assert word(shop.post("/v1/sessions/ses_real/sentence", {"attempt": "1", "user": ANNA, "typed": []}, key=shop.test_key)) == (404, "no_session")
    question["action"] = "withdraw"
    assert shop.post("/v1/decisions", question, key=shop.test_key).json()["sentence"] is None


def test_the_example_settings_have_one(shop):
    example = json.loads((REPO / "docs" / "api" / "settings.example.json").read_text())["actions"]
    assert [name for name, rules in example.items() if rules.get("sentence")] == ["change language"]
