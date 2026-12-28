"""Every word that the engine writes in anomaly_vectors or as the reason of a block, and what it means. # stands for a number.

The engine and the auditor are apart, so the list is kept here by hand. eval/auditor/tests/test_signs.py reads the engine's code and fails when
a word is on one side only.
"""

import re

MEANING = {
    # Typing
    "keystroke_anomaly_#_confidence_#": "the typing differs strongly from what was learned about this user. X is how much, Y how sure the engine is, both 0 to 1. "
                                        "The users themselves cause it now and then.",
    "keystroke_elevated_#_confidence_#": "the same, but the typing differs only somewhat.",
    "dwell_time_mean_high": "keys are held unusually long.",
    "dwell_time_mean_low": "keys are held unusually short.",
    "dwell_time_std_high": "keys are held unusually unevenly.",
    "dwell_time_std_low": "keys are held unusually evenly, as a program would.",
    "flight_time_mean_high": "unusually long pauses between keys.",
    "flight_time_mean_low": "unusually short pauses between keys.",
    "flight_time_std_high": "unusually uneven pauses between keys.",
    "flight_time_std_low": "unusually even pauses between keys, as a program would.",
    "error_rate_high": "more corrections than usual for this user.",
    "error_rate_low": "fewer corrections than usual for this user.",
    # Mouse
    "mouse_teleportation_#": "the share X of clicks without a mouse movement before them. Programs do that, and so do touch screens and people who use the keyboard.",
    "mouse_jump": "the cursor crossed more than 120 pixels in a millisecond. Programs do that. Alone it says little: the engine asks for another proof and doesn't block.",
    # Context
    "impossible_travel": "too far from the last place in too little time. A VPN looks the same.",
    "policy_violation": "the engine saw a rule of the app broken.",
    "unknown_user_agent": "not a browser Sentinel knows.",
    "infra_mismatch": "the network or the device doesn't fit the user.",
    # Missing: the engine asks for another proof, and doesn't count it as a sign of an attack
    "unknown_device": "nobody has proven yet that this device is the user's. Every first login on a new phone or computer has it, and so does a stranger with the password.",
    "strict_device": "somebody was blocked on this device in the last 24 hours, so every login there needs another proof. It may have been somebody else.",
    "unreadable_typing": "there was typing, but too little of it could be measured.",
    "no_input": "not one key or mouse event arrived. The page's script was blocked, or there is no page and a program is asking.",
    # Sentinel's own faults
    "damaged_model": "Sentinel could not read what it had learned about this user. It says nothing about the user.",
    "storage_unreachable": "Sentinel's storage was away, so it could judge nothing. It says nothing about the user.",
}

BLOCK_REASONS = {
    "robot_mouse": "the mouse moved as no hand does, such as in a perfectly straight line. That alone blocks. Pushing the cursor along the edge of the screen can look the same.",
    "clicks_without_movement": "clicks without a mouse movement before them. They block only together with mouse_jump.",
    "mouse_jump": "the cursor jumped. It blocks only together with clicks_without_movement.",
    "strikes": "too much went wrong in this session or on this device before: an earlier block, or many missing batches of events. The strange thing may not be in this record.",
    "forbidden_action": "a rule of the app forbids the action.",
}
OF_BEHAVIOUR = {"robot_mouse", "clicks_without_movement", "mouse_jump"}

NO_LONGER_WRITTEN = ("infra_mismatch",)  # versions before M1 wrote it, and the policies still name it

OF_POLICIES = ("impossible_travel", "infra_mismatch", "policy_violation")
MISSING = {"unknown_device", "strict_device", "unreadable_typing", "no_input"}
FAULTS = {"damaged_model", "storage_unreachable"}
STRONG = {*OF_POLICIES, "keystroke_anomaly_#_confidence_#", "mouse_teleportation_#", "mouse_jump"}


def word_of(sign: str) -> str:
    """'mouse_teleportation_0.87' is the word 'mouse_teleportation_#'."""
    return re.sub(r"\d+(\.\d+)?", "#", sign)


def explained(words: dict[str, str] = MEANING) -> str:
    """The list as the model gets it."""
    return "\n".join(f"  - {word.replace('#', 'X', 1).replace('#', 'Y')}: {meaning}" for word, meaning in words.items())
