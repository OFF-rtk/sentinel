"""
Sentinel Forms of /v1

What an app sends and gets (docs/api/README.md). A field that isn't here is refused.
"""

import hashlib
import ipaddress
from datetime import datetime
from enum import Enum
from typing import Annotated, Any, List, Optional, get_args

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from core.schemas.inputs import MAX_MOUSE_EVENTS, BatchNumber, Coordinate, Details, Id, LongText, Milliseconds

NO_ACCOUNT = "sentinel:no-account"  # the user of a login with a name that the app doesn't know


def _a_real_user(value: str) -> str:
    if value == NO_ACCOUNT:
        raise ValueError("This name is Sentinel's own")
    return value


def _address(value: str) -> str:
    """One way to write each address: ::ffff:1.2.3.4 is 1.2.3.4, so nobody seems to travel by writing it differently."""
    address = ipaddress.ip_address(value)
    if "%" in value:
        raise ValueError("The name of a network card is not part of an address")
    return str(getattr(address, "ipv4_mapped", None) or address)


def _short(value: str) -> str:
    """
    A random number stays as it is. Of anything longer, or with other signs, a fingerprint: the same browser has the same one.
    
    The app may pass on a cookie that the visitor changed, and a session that is blocked keeps this name for half an hour (issue 70).
    """
    return value if value.isascii() and len(value) <= 64 else "sha256:" + hashlib.sha256(value.encode()).hexdigest()


Device = Annotated[Id, AfterValidator(_short)]
User = Annotated[Id, AfterValidator(_a_real_user)]
Number = Annotated[Id, Field(max_length=100)]  # the app's own, of a question or a report
Session = Annotated[Id, Field(max_length=100)]
Address = Annotated[Id, AfterValidator(_address)]


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")


class KeyKind(str, Enum):
    letter = "letter"
    digit = "digit"
    space = "space"
    punctuation = "punctuation"
    delete = "delete"
    enter = "enter"
    other = "other"


class PointerKind(str, Enum):
    move = "move"
    click = "click"


class Role(str, Enum):
    customer = "customer"
    staff = "staff"
    admin = "admin"


class Decision(str, Enum):
    allow = "allow"
    challenge = "challenge"
    block = "block"


class Proof(str, Enum):
    code = "code"
    email = "email"
    passkey = "passkey"


class Reason(str, Enum):
    unknown_device = "unknown_device"
    blocked_before = "blocked_before"
    unusual_typing = "unusual_typing"
    unusual_mouse = "unusual_mouse"
    fast_travel = "fast_travel"
    robot_mouse = "robot_mouse"
    too_many_strikes = "too_many_strikes"


class Missing(str, Enum):
    no_behaviour = "no_behaviour"
    unreadable_typing = "unreadable_typing"
    behaviour_incomplete = "behaviour_incomplete"
    sentinel_fault = "sentinel_fault"


class OutcomeKind(str, Enum):
    login_worked = "login_worked"
    login_failed = "login_failed"
    proof_passed = "proof_passed"
    proof_failed = "proof_failed"
    fraud_confirmed = "fraud_confirmed"
    went_on_without_answer = "went_on_without_answer"


class Did(str, Enum):
    asked_for_proof = "asked_for_proof"
    held = "held"
    went_on = "went_on"


class NewSession(Form):
    device: Optional[Device] = Field(None, description="The number your server gave this browser. Without it every session needs a proof")
    user: Optional[User] = Field(None, description="Only when they are logged in already")


class SessionStarted(Form):
    session: str
    test: bool


class Press(Form):
    """One press of a key. Never which key."""
    press: BatchNumber = Field(..., description="Number of the press in this session")
    kind: Optional[KeyKind] = Field(None, description="None for a password")
    down: Optional[Milliseconds] = None
    up: Optional[Milliseconds] = Field(None, validate_default=True)

    @field_validator("up")
    @classmethod
    def _after_down(cls, up: Optional[float], info: ValidationInfo) -> Optional[float]:
        down = info.data.get("down")
        if up is None and down is None and "down" in info.data:
            raise ValueError("A press has a time at which it went down, or up, or both")
        if up is not None and down is not None and up < down:
            raise ValueError("A key goes up after it went down")
        return up


class Pointer(Form):
    kind: PointerKind
    x: Coordinate
    y: Coordinate
    at: Milliseconds


class Batch(Form):
    number: BatchNumber = Field(..., description="From 1, one more for each batch of the session")
    user: Optional[User] = Field(None, description="Once the session has one")
    keys: List[Press] = Field(default_factory=list, max_length=1000)
    pointer: List[Pointer] = Field(default_factory=list, max_length=MAX_MOUSE_EVENTS)


class Client(Form):
    """Who sends this request to the app now."""
    device: Optional[Device] = None
    address: Address = Field(..., description="IPv4 or IPv6 address of the user")
    browser: LongText = Field(..., description="The User-Agent")


class Question(Form):
    session: Session
    question: Number = Field(..., description="Your own number of this question in this session")
    action: Id = Field(..., description="Named in your settings")
    user: Optional[User] = Field(..., description="null: a login with a name that you don't know")
    role: Role
    client: Client
    details: Details = Field(default_factory=dict, description="For the record")
    last_batch: Optional[BatchNumber] = Field(None, description="Number of the last behaviour that you passed on")
    test_answer: Optional[Decision] = Field(None, description="With a test key only")


class Answer(Form):
    decision: Decision
    reasons: List[Reason] = Field(..., description="Why it is no allow. Not for the user's eyes")
    missing: List[Missing] = Field(..., description="What Sentinel didn't have")
    proofs: List[Proof] = Field(..., description="For a challenge: any one of them")
    sentence: Optional[str] = Field(..., description="For a challenge about something harmless: typing this is enough too")
    reference: str = Field(..., description="Sentinel's record of this answer")
    counts_until: datetime
    test: bool


class Typed(Form):
    """One character of the sentence, as it was typed."""
    character: Annotated[Optional[str], Field(min_length=1, max_length=1)] = Field(..., description="null: another one than the sentence has here. Never say which")
    at: Milliseconds


class TypedSentence(Form):
    attempt: Number = Field(..., description="Your own number of this try. Sent again after no answer, it is the same try")
    user: User
    typed: List[Typed] = Field(..., max_length=200)


class SentenceResult(Form):
    passed: bool = Field(..., description="Now ask again, with a new question")
    tries_left: int = Field(..., description="0: this sentence is over. Use your own proof, or ask again for another one")


IN_A_SESSION = {OutcomeKind.login_worked, OutcomeKind.login_failed, OutcomeKind.proof_passed, OutcomeKind.proof_failed}
WITH_A_USER = {*OutcomeKind} - {OutcomeKind.login_failed, OutcomeKind.proof_failed}  # these two may be about a name that the app doesn't know


class Outcome(Form):
    outcome: OutcomeKind  # first, because the checks of the others look at it
    report: Number = Field(..., description="Your own number of this report")
    user: Optional[User] = Field(...)
    session: Optional[Session] = Field(None, validate_default=True, description="Needed for a login or a proof")
    proof: Optional[Proof] = Field(None, validate_default=True, description="Needed for proof_passed")
    reference: Optional[Annotated[str, Field(pattern=r"^evt_[A-Za-z0-9_-]{1,60}$")]] = Field(
        None, validate_default=True, description="Needed for fraud_confirmed: of the answer that let it happen")
    action: Optional[Id] = Field(None, validate_default=True, description="Needed for went_on_without_answer")
    did: Optional[Did] = Field(None, validate_default=True, description="Needed for went_on_without_answer")

    @field_validator("user", "session", "proof", "reference", "action", "did")
    @classmethod
    def _needed(cls, value: Any, info: ValidationInfo) -> Any:
        outcome, field = info.data.get("outcome"), info.field_name
        without_answer = outcome == OutcomeKind.went_on_without_answer
        needed = {"user": outcome in WITH_A_USER, "session": outcome in IN_A_SESSION, "proof": outcome == OutcomeKind.proof_passed,
                  "reference": outcome == OutcomeKind.fraud_confirmed, "action": without_answer, "did": without_answer}
        if value is None and needed[str(field)]:
            raise ValueError("This outcome needs it")
        allowed = {"proof": outcome in (OutcomeKind.proof_passed, OutcomeKind.proof_failed), "did": without_answer}
        if value is not None and outcome and not allowed.get(str(field), True):
            raise ValueError("This outcome doesn't have it")
        return value


class Problem(BaseModel):
    word: str
    says: str
    where: Optional[List[str]] = None
    more: str


class ErrorAnswer(BaseModel):
    error: Problem


def names_in(*forms: Any) -> frozenset:
    """The names of all fields of the contract, to tell them from those somebody made up."""
    names: set = {"session"}
    for form in forms:
        for name, field in form.model_fields.items():
            names |= {name}
            names |= names_in(*(t for t in (field.annotation, *get_args(field.annotation)) if isinstance(t, type) and issubclass(t, BaseModel)))
    return frozenset(names)


NAMES = names_in(NewSession, Batch, Question, Outcome, TypedSentence)
