"""The held-out cases (issue 28): written without a look at the prompts or the search, and kept apart from the others."""

import ast
import ipaddress
import json
import re

import pytest
from user_agents import parse

import cases as tool
from conftest import REPO
from test_cases import DOCUMENTATION, form, rules_against

KNOWN = tool.load()
ALL = tool.load_all()
HELD = {name: case for name, case in ALL.items() if case.held_out}
PLAIN = [c for c in HELD.values() if not c.base]
PAIRS = [c for c in HELD.values() if c.base]


def test_they_stand_beside_the_known_cases():
    assert set(KNOWN) | set(HELD) == set(ALL) and not set(KNOWN) & set(HELD)
    assert not any(case.held_out for case in KNOWN.values())
    assert list(ALL)[:len(KNOWN)] == list(KNOWN)


def test_an_id_that_both_folders_use_is_refused(monkeypatch):
    monkeypatch.setattr(tool, "HELD_OUT", tool.FOLDER)
    with pytest.raises(tool.BadCase, match="used twice"):
        tool.load_all()


def test_there_are_enough_and_about_half_are_let_through():
    assert len(HELD) >= 30 and len(PAIRS) >= 6
    assert 0.3 <= sum(c.label == "ALLOW" for c in PLAIN) / len(PLAIN) <= 0.7  # room for labels that the developer corrects
    assert sum(c.hard for c in PLAIN) >= 10
    assert {c.wants for c in PAIRS} == {"ALLOW", "BLOCK"}
    assert all(c.base in HELD for c in PAIRS)


@pytest.mark.parametrize("case", HELD.values(), ids=lambda c: c.id)
def test_a_record_has_the_engines_form_and_nothing_personal(case):
    assert form(case.record) == form(next(iter(KNOWN.values())).record)  # test_cases.py compares that one with the engine
    assert not re.search(r"[\w.]+@[\w-]+\.\w", json.dumps(case.record))
    address = ipaddress.ip_address(case.record["network_context"]["ip_address"])
    assert any(address in network for network in DOCUMENTATION)
    # The engine doesn't say in its record that a device is new, so no number may say it either
    assert "new" not in tool.get(case.record, "network_context.client_fingerprint.device_id")


@pytest.mark.parametrize("case", PLAIN, ids=lambda c: c.id)
def test_a_policy_that_leaves_no_choice_decides_the_label(case):
    rules = rules_against(case.record)
    if rules:
        assert case.label == "BLOCK", rules
        assert any(rule in case.reason for rule in rules), f"the reason names none of {rules}"


# --- Risk, decision and signs together must be something that the engine can write (engine/core/orchestrator.py)

def of_the_engine(name):
    tree = ast.parse((REPO / "engine/core/orchestrator.py").read_text())
    return next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == name)


def flagged(browser):
    """_calc_is_unknown_user_agent in engine/core/processors/context.py. It knows many programs by name, and then gives no sign."""
    seen = parse(browser)
    return seen.is_bot or seen.browser.family == "Other"


WEIGHTS, THRESHOLDS, TRUSTED = (of_the_engine(n) for n in ("WEIGHTS", "THRESHOLDS", "TRUSTED_THRESHOLDS"))


def impossible(record):
    """Why the engine can't have written this record, or nothing."""
    seen = record["sentinel_analysis"]
    risk, decision, signs = seen["risk_score"], seen["decision"], seen["anomaly_vectors"]
    limits = [*THRESHOLDS.values(), TRUSTED]
    mouse = next((float(s.rsplit("_", 1)[1]) for s in signs if s.startswith("mouse_teleportation")), 0.0)
    typing = [s for s in signs if s.startswith(("dwell", "flight", "error_rate", "keystroke"))]
    if {"infra_mismatch", "policy_violation"} & set(signs):
        return "no address is ever known as a VPN, and no role of this app breaks the engine's rule"
    if ("unknown_user_agent" in signs) != flagged(tool.get(record, "network_context.client_fingerprint.user_agent") or ""):
        return "the engine gives this browser's name the other answer"
    if ("impossible_travel" in signs or mouse == 1) and (risk, decision) != (1.0, "BLOCK"):
        return "such a sign blocks by itself, with a risk of 1"
    if risk + 0.005 < mouse * min(w["mouse"] for w in WEIGHTS.values()):
        return "the mouse alone gives more risk"
    if decision == "BLOCK" and risk < min(t["challenge"] for t in limits):
        return "too little risk for BLOCK"
    if decision != "BLOCK" and risk >= max(t["challenge"] for t in limits):
        return "too much risk for anything but BLOCK"
    if decision == "ALLOW" and risk >= max(t["allow"] for t in limits):
        return "too much risk for ALLOW"
    if decision == "CHALLENGE" and typing and risk < min(t["allow"] for t in limits):
        return "a CHALLENGE under the limit happens only when nothing was typed"
    return ""


@pytest.mark.parametrize("case", HELD.values(), ids=lambda c: c.id)
def test_the_engine_could_have_written_it(case):
    assert not impossible(case.record)


def test_a_record_that_the_engine_cannot_write_is_noticed():
    found = [case.id for case in KNOWN.values() if impossible(case.record)]
    assert "stolen-session-moved" in found  # impossible travel with a risk of 0.82
    assert "bot-python-requests" in found  # a program that the engine knows by name, so it gives no sign
