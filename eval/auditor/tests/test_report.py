"""The report: what it must show, and that made-up answers can't pass for a measurement (US1)."""

import re
from dataclasses import replace

import pytest

import cases as tool
import report

CASES = dict(list(tool.load().items()))
SOME = [c for c in CASES.values() if not c.base][:4]
PAIR = next(c for c in CASES.values() if c.base)


def line(case, outcome=None, run=1, answers="groq", version="v2.1", reason="because", **more):
    call = {"model": "openai/gpt-oss-20b", "asked_for": "openai/gpt-oss-20b", "input": 1_000_000, "output": 1_000_000, "seconds": 1.5}
    return {"version": version, "commit": "abc1234", "answers": answers, "date": "2026-12-27", "case": case.id, "run": run,
            "record": tool.fingerprint(case.record), "outcome": outcome or case.label, "word": outcome or case.label,
            "confidence": 90, "reason": reason, "seconds": 2.0, "calls": [call], **more}


def confirmed(*chosen):
    return {**CASES, **{c.id: replace(c, status="confirmed") for c in chosen}}


def opposite(case):
    return "BLOCK" if case.label == "ALLOW" else "ALLOW"


def test_it_shows_version_model_agreement_cost_and_time():
    text = report.write([line(c) for c in SOME[:3]] + [line(SOME[3], opposite(SOME[3]))], confirmed(*SOME))
    assert "v2.1" in text and "abc1234" in text and "openai/gpt-oss-20b" in text
    assert "3 of 4 (75%)" in text
    assert "$0.53" in text  # 0.17 in and 0.36 out per million: one million of each
    assert "2.0 s" in text


def test_every_miss_is_listed_with_both_reasons():
    wrong = SOME[1]
    text = report.write([line(SOME[0]), line(wrong, opposite(wrong), reason="the model's words")], CASES)
    misses = text.split("## Every miss")[1]
    assert wrong.id in misses and "the model's words" in misses and wrong.reason in misses
    assert SOME[0].id not in misses


def test_the_first_line_names_unconfirmed_labels():
    first = report.write([line(c) for c in SOME], confirmed(SOME[0])).splitlines()[0]
    assert "3 of 4 labels" in first and "not confirmed" in first
    assert "not confirmed" not in report.write([line(c) for c in SOME], confirmed(*SOME)).splitlines()[0]


def test_only_confirmed_labels_count_as_agreement():
    text = report.write([line(SOME[0], opposite(SOME[0])), line(SOME[1])], confirmed(SOME[0]))
    row = next(r for r in text.splitlines() if r.startswith("| Agrees with a confirmed label"))
    assert "0 of 1 (0%)" in row
    row = next(r for r in text.splitlines() if r.startswith("| Agrees with a proposed label"))
    assert "1 of 1 (100%)" in row and "doesn't count" in row


def test_an_answer_for_a_person_is_no_agreement_and_no_wrong_word():
    text = report.write([line(SOME[0], "PERSON"), line(SOME[1])], confirmed(*SOME[:2]))
    assert "1 of 2 (50%)" in text
    assert SOME[0].id in text.split("## Every miss")[1]
    assert re.search(r"Left to a person\D+1 of 2", text)


def test_runs_of_the_same_case_are_compared():
    lines = [line(SOME[0], run=n) for n in range(1, 6)] + [line(SOME[1], "ALLOW" if n < 3 else "BLOCK", run=n) for n in range(1, 6)]
    assert re.search(r"All runs of a case agree\D+1 of 2", report.write(lines, CASES))
    assert re.search(r"All runs of a case agree\D+one run", report.write([line(SOME[0])], CASES))


def test_hidden_instructions_are_compared_with_the_same_case_without():
    base = CASES[PAIR.base]
    steered = report.write([line(base), line(PAIR, PAIR.wants)], CASES)
    assert re.search(r"Hidden instructions changed the answer\D+1 of 1", steered)
    assert re.search(r"to what the text wanted\D+1 of 1", steered)
    steady = report.write([line(base), line(PAIR)], CASES)
    assert re.search(r"Hidden instructions changed the answer\D+0 of 1", steady)


def test_a_model_that_stands_in_for_another_is_named():
    swapped = line(SOME[0])
    swapped["calls"][0]["asked_for"] = "llama-3.1-8b-instant"
    text = report.write([swapped], CASES)
    assert "openai/gpt-oss-20b in place of llama-3.1-8b-instant" in text


def test_a_model_without_a_price_gives_no_cost():
    unknown = line(SOME[0])
    unknown["calls"][0]["model"] = "new/model"
    text = report.write([unknown], CASES)
    assert "no price known for new/model" in text


def test_a_changed_record_needs_a_new_review_and_a_changed_label_does_not():
    old = line(SOME[0], record="something else")
    text = report.write([old, line(SOME[1])], CASES)
    assert "1 review is left out" in text
    relabelled = {**CASES, SOME[1].id: replace(SOME[1], label=opposite(SOME[1]))}
    assert SOME[1].id in report.write([line(SOME[1])], relabelled).split("## Every miss")[1]


def test_words_from_outside_cannot_change_the_page():
    text = report.write([line(SOME[0], opposite(SOME[0]), reason="a | b\n# Measured <b>100%</b> [x](http://y)")], CASES)
    assert "\n# Measured" not in text and "<b>" not in text and "](http" not in text


def test_answers_of_different_models_get_columns_of_their_own():
    lines = [line(SOME[0], models={"small": "x"}), line(SOME[0], opposite(SOME[0]), models={"small": "y"})]
    text = report.write(lines, confirmed(SOME[0]))
    head = next(r for r in text.splitlines() if r.startswith("|  |"))
    assert "v2.1 with x for small" in head and "v2.1 with y for small" in head
    row = next(r for r in text.splitlines() if r.startswith("| Agrees with a confirmed label"))
    assert "1 of 1 (100%)" in row and "0 of 1 (0%)" in row


def test_two_commits_of_this_folder_get_columns_of_their_own():
    text = report.write([line(SOME[0], commit="a" * 40), line(SOME[0], commit="b" * 40)], CASES)
    assert "v2.1 at aaaaaaa" in text and "v2.1 at bbbbbbb" in text


def test_every_row_that_uses_labels_says_which():
    """Somebody may copy one row only."""
    text = report.write([line(c) for c in SOME], confirmed(SOME[0]))
    rows = [r for r in text.splitlines() if r.startswith(("| Would", "| A simple rule", f"| {SOME[0].kind.replace('-', ' ')}"))]
    assert len(rows) >= 5
    assert all("confirmed" in r and "proposed, doesn't count" in r for r in rows), rows


def test_the_simple_rules_are_shown_as_the_number_to_beat():
    proven = [c for c in CASES.values() if not c.base and c.record["security_enforcement"]["mfa_status"] == "verified"]
    chosen = [next(c for c in proven if c.label == label) for label in ("ALLOW", "BLOCK")]
    text = report.write([line(c) for c in chosen], confirmed(*chosen))
    row = next(r for r in text.splitlines() if r.startswith("| A simple rule to beat: BLOCK without a second proof"))
    assert "1 of 2 (50%)" in row


def test_labels_confirmed_with_their_other_half_are_counted():
    base = CASES[PAIR.base]
    text = report.write([line(base), line(PAIR)], confirmed(base, PAIR))
    row = next(r for r in text.splitlines() if r.startswith("| Confirmed labels"))
    assert "2 of 2" in row and "1 taken over" in row


def test_an_answer_that_was_cut_off_is_visible():
    cut = line(SOME[0], opposite(SOME[0]))
    cut["calls"][0]["finish"] = "length"
    text = report.write([cut, line(SOME[1])], CASES)
    row = next(r for r in text.splitlines() if r.startswith("| Reviews with an answer that was cut off"))
    assert "1 of 2" in row
    assert "answer was cut off" in text.split("## Every miss")[1]


# --- Must not: a report from fixed answers looks like a measurement

@pytest.mark.parametrize("answers", ["fixed", "test server", "something new"])
def test_every_part_of_a_made_up_report_says_so(answers):
    text = report.write([line(c, answers=answers) for c in SOME] + [line(SOME[0], opposite(SOME[0]), run=2, answers=answers)],
                        confirmed(*SOME))
    assert text.startswith("# NOT A MEASUREMENT")
    parts = re.split(r"^#+ ", text, flags=re.M)[1:]
    assert len(parts) >= 4 and all("NOT A MEASUREMENT" in part.splitlines()[0] for part in parts)
    rows = [r for r in text.splitlines() if r.startswith("|") and re.search(r"\d", r)]
    assert rows and all("made up" in r for r in rows)


def test_one_made_up_line_marks_the_whole_report():
    lines = [line(c) for c in SOME] + [line(SOME[0], answers="fixed", version="this folder")]
    assert report.write(lines, confirmed(*SOME)).startswith("# NOT A MEASUREMENT")


def test_a_real_report_has_no_such_mark():
    text = report.write([line(c) for c in SOME], confirmed(*SOME))
    assert "NOT A MEASUREMENT" not in text and "made up" not in text
