"""A stored model is opened only when the engine itself signed it (FR-015, D-087), and one question reads the models once."""

import base64
import hashlib
import os
import pickle
import zlib

import pytest

from persistence import model_store
from persistence.apps import App, serving
from persistence.database import Database
from persistence.model_store import DamagedModel, ModelStore, ModelType
from tests.v1.helpers import ANNA, Visit

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

ROW = "WHERE user_id = %s AND model_type = 'keyboard_hst'"


class Foreign:
    """What someone who can write to the database would put there: opening it runs their code."""
    ran = "/nonexistent"

    def __reduce__(self):
        return open, (self.ran, "w")


@pytest.fixture
def store(owner):
    owner.execute("DELETE FROM engine.user_behavior_models WHERE user_id IN ('ana', 'eve')")
    store = ModelStore()
    store.save_model("ana", ["hers"], 60, ModelType.HST)
    return store


def test_code_in_a_changed_model_never_runs(store, owner, tmp_path):
    """With a right checksum: whoever changes the model changes that too."""
    foreign = Foreign()
    Foreign.ran = str(tmp_path / "it ran")
    blob = pickle.dumps(foreign)
    owner.execute(f"UPDATE engine.user_behavior_models SET model_blob = %s, checksum = %s {ROW}",
                  (base64.b64encode(zlib.compress(blob)).decode(), hashlib.sha256(blob).hexdigest(), "ana"))
    with pytest.raises(DamagedModel):
        store.load_model("ana", ModelType.HST)
    assert not os.path.exists(Foreign.ran)
    pickle.loads(blob).close()  # and it would have
    assert os.path.exists(Foreign.ran)


@pytest.mark.parametrize("change", [
    "signature = NULL", "signature = ''", "signature = 'é'", "signature = repeat('0', 64)", "feature_window_count = 0",
    "user_id = 'eve'", "app = 'other'", "model_type = 'keyboard_identity'"])
def test_a_signature_is_for_one_model_of_one_user_of_one_app(store, owner, change):
    """Without a signature: as every model from before this. Moved to someone else: they would be judged by a stranger's typing."""
    owner.execute(f"UPDATE engine.user_behavior_models SET {change} {ROW}", ("ana",))
    try:
        with serving(App("other" if "app" in change else "first")), pytest.raises(DamagedModel):
            store.load_model("eve" if "eve" in change else "ana", ModelType.IDENTITY if "identity" in change else ModelType.HST)
    finally:
        owner.execute("DELETE FROM engine.user_behavior_models WHERE app = 'other' OR user_id IN ('ana', 'eve')")


def test_another_key_opens_nothing(store, monkeypatch):
    monkeypatch.setenv("MODEL_SIGNING_KEY", "0" * 48)
    with pytest.raises(DamagedModel):
        ModelStore().load_model("ana", ModelType.HST)


@pytest.mark.parametrize("key", [None, "", "change-me", "short"])
def test_without_a_key_the_engine_does_not_start(monkeypatch, key):
    """Else it would save models that nobody can trust."""
    monkeypatch.delenv("MODEL_SIGNING_KEY") if key is None else monkeypatch.setenv("MODEL_SIGNING_KEY", key)
    with pytest.raises(RuntimeError, match="MODEL_SIGNING_KEY.*create-env"):
        ModelStore()


def test_the_key_is_stored_and_logged_nowhere(store, owner, caplog):
    key = os.environ["MODEL_SIGNING_KEY"]
    row, = owner.execute(f"SELECT to_jsonb(m)::text FROM engine.user_behavior_models m {ROW}", ("ana",)).fetchone()
    assert key not in row + caplog.text


def test_after_a_change_the_user_is_asked_for_proof_and_learning_starts_again(shop, owner):
    shop.known(ANNA)
    visit = Visit(shop, ANNA).like_a_person()
    assert visit.decision() == "allow"
    owner.execute("UPDATE engine.user_behavior_models SET signature = NULL WHERE app = %s", (shop.name,))  # as after the update to this version
    again = Visit(shop, ANNA)
    assert again.send(keys=[{"press": 1, "kind": "letter", "down": 1, "up": 2}]).status_code == 503
    answer = again.answer()
    assert (answer["decision"], answer["missing"]) == ("challenge", ["sentinel_fault"])
    assert shop.rows("user_behavior_models", "count(*)") == [(2,)]
    assert again.prove().like_a_person(seed=2).decision() == "allow"
    assert {signed for (signed,) in shop.rows("user_behavior_models", "signature IS NOT NULL")} == {True}
    assert Visit(shop, ANNA).like_a_person(seed=3).decision() == "allow"


# --- Read once ---------------------------------------------------------------------------------

def test_one_question_reads_the_models_once(shop, monkeypatch):
    """Judged by one of them and learned by both. Until this issue: four reads."""
    shop.known(ANNA)
    for seed in range(4):
        assert Visit(shop, ANNA).like_a_person(seed=seed).decision() == "allow"
    visit, reads, real = Visit(shop, ANNA).like_a_person(seed=9, presses=250), [], Database.execute
    before = shop.rows("user_behavior_models", "model_type, feature_window_count, model_version")

    def counted(self, sql, params):
        if "FROM engine.user_behavior_models" in sql and sql.strip().startswith("SELECT"):
            reads.append(sql)
        return real(self, sql, params)
    monkeypatch.setattr(Database, "execute", counted)
    judged, open_one = [], model_store.Models.open
    monkeypatch.setattr(model_store.Models, "open", lambda self, kind: judged.append(kind) or open_one(self, kind))
    assert visit.decision() == "allow"
    assert len(reads) == 1
    assert judged.count(ModelType.IDENTITY) == 2 and judged.count(ModelType.HST) == 1  # judged and learned
    after = shop.rows("user_behavior_models", "model_type, feature_window_count, model_version")
    old = {kind: (n, v) for kind, n, v in before}
    assert len(old) == 2 and all(n > old[kind][0] and v == old[kind][1] + 1 for kind, n, v in after)


@pytest.mark.parametrize("there", [True, False])
def test_what_another_session_learned_meanwhile_is_not_lost(store, there):
    """The question read the models before the other one learned: also when there was none yet."""
    user = "ana" if there else "eve"
    before = store.models_of(user)
    assert before.count(ModelType.HST) == (60 if there else 0)
    learn = lambda word: lambda model: model.append(word)
    assert store.learn_with_retry(user, ModelType.HST, learn("theirs"), list, 1)
    assert store.learn_with_retry(user, ModelType.HST, learn("mine"), list, 1, known=before)
    found = store.load_model(user, ModelType.HST)
    assert (found.model, found.feature_window_count) == ((["hers"] if there else []) + ["theirs", "mine"], 62 if there else 2)


def test_a_model_that_was_deleted_meanwhile_does_not_come_back(store, owner):
    before = store.models_of("ana")
    assert before.count(ModelType.HST) == 60
    owner.execute(f"DELETE FROM engine.user_behavior_models {ROW}", ("ana",))
    store.learn_with_retry("ana", ModelType.HST, lambda model: model.append("new"), list, 1, known=before)
    assert store.load_model("ana", ModelType.HST).model == ["new"]

