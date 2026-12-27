"""The report: what it must show, and that made-up answers can't pass for a measurement (US1)."""

import re
from dataclasses import replace

import pytest

import cases as tool
import report

# As if nobody had confirmed anything, whatever the files say: each test confirms what it needs
EVERY = {name: replace(case, status="proposed") for name, case in tool.load_all().items()}
CASES = {name: case for name, case in EVERY.items() if not case.held_out}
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


# --- Issue 28: the held-out cases apart, costs beside a refused answer, failures of each model

HELD = [c for c in EVERY.values() if c.held_out and not c.base]


def test_the_held_out_cases_stand_apart_in_every_part():
    wrong_known, wrong_held = SOME[0], HELD[0]
    lines = [line(wrong_known, opposite(wrong_known)), *(line(c) for c in SOME[1:]), line(wrong_held, opposite(wrong_held)), line(HELD[1])]
    text = report.write(lines, {**EVERY, **{c.id: replace(c, status="confirmed") for c in [*SOME, *HELD[:2]]}})
    held, known = re.split(r"^## .*The numbers.*$", text, flags=re.M)[1:]
    for part, mine, other, agreement in ((held, wrong_held, wrong_known, "1 of 2 (50%)"), (known, wrong_known, wrong_held, "3 of 4 (75%)")):
        assert mine.id in part and other.id not in part
        assert mine.kind.replace("-", " ") in part and other.kind.replace("-", " ") not in part
        assert agreement in next(r for r in part.splitlines() if r.startswith("| Agrees with a confirmed label"))
        assert "## Agreement by kind of case" in part and "## Every miss" in part


def test_every_heading_and_column_names_its_set():
    """Somebody may copy one table only."""
    text = report.write([line(SOME[0], opposite(SOME[0])), line(HELD[0], opposite(HELD[0]))], EVERY)
    assert all("held-out" in h or "known" in h for h in text.splitlines() if h.startswith("## "))
    assert "| v2.1, held-out cases |" in text and "| v2.1, known cases |" in text


def test_a_report_without_held_out_cases_says_so():
    without = "No held-out case"
    assert without in report.write([line(SOME[0])], EVERY)
    assert without not in report.write([line(SOME[0]), line(HELD[0])], EVERY)


def refused(case, model="openai/gpt-oss-20b", **more):
    one = line(case, "PERSON", **more)
    one["calls"][0].update(model=model, asked_for=model, input=None, output=None, finish="refused")
    return one


def row_of(text, start):
    return next(r for r in text.splitlines() if r.startswith(f"| {start}"))


def test_a_refused_answer_does_not_hide_the_cost_of_the_others():
    row = row_of(report.write([line(SOME[0]), refused(SOME[1])], CASES), "Cost of a review")
    assert "at least $0.53 in all" in row
    assert "1 of 2 answers" in row  # that came without a number of tokens
    assert "at least" not in row_of(report.write([line(SOME[0])], CASES), "Cost of a review")


def test_only_refused_answers_give_no_cost():
    row = row_of(report.write([refused(SOME[0])], CASES), "Cost of a review")
    assert "$" not in row and "no tokens" in row


def test_refused_and_cut_off_answers_are_counted_per_model():
    large = "openai/gpt-oss-120b"
    cut = line(SOME[2])
    cut["calls"][0]["finish"] = "length"
    both = refused(SOME[3])
    both["calls"].append({**refused(SOME[3], large)["calls"][0]})
    row = row_of(report.write([line(SOME[0]), refused(SOME[1]), cut, both], CASES), "Refused and cut-off answers")
    assert "openai/gpt-oss-20b: 2 refused, 1 cut off, of 4 answers" in row
    assert f"{large}: 1 refused, 0 cut off, of 1 answer" in row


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
