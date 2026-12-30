"""
Sentinel Sentences

What somebody can type instead of a code when an app asks about something harmless (FR-018, D-107 to D-109). It shows that somebody types now,
not who: it is no proof. What was typed is compared here and kept nowhere (D-042).
"""

import secrets
from typing import List, Optional, Tuple

# Small letters and single spaces, 60 to 80 characters: every keyboard has them, and no phone changes them. Add new ones at the end: an open
# sentence is kept by its number, for five minutes
SENTENCES = (
    "the old lighthouse keeper paints a small blue boat every winter",
    "seven quiet geese walked past the bakery long before it opened",
    "my neighbour grows tomatoes in a bucket right next to the stairs",
    "a warm cup of tea helps a lot when the rain does not want to stop",
    "the train was late so we played cards on a large empty suitcase",
    "she keeps a list of birds that visit the garden in early spring",
    "nobody noticed the yellow umbrella behind the open kitchen door",
    "we followed the river until the path turned into the dark woods",
    "the clock in the hall is always four minutes ahead of the time",
    "a friendly dog waited outside while they bought some fresh bread",
    "he fixed the broken chair with a piece of string and some glue",
    "the library smells of old paper and the wood of its tall shelves",
    "two children built a castle from boxes in the large living room",
    "in the morning the lake is so still that it looks like glass",
    "the soup needs more salt and a little more time on the low flame",
    "an orange cat sleeps on the warm roof of the parked red truck",
    "they planted a tree on the day the new school was finally finished",
    "the postcard took three long weeks to cross the narrow mountains",
    "please leave the window open because the new paint is still wet",
    "a slow old song was playing in the cafe at the end of the road",
    "the farmer counted his sheep twice and was still not certain",
    "our boat turned around when the wind became too strong for us",
    "the museum shows a wooden bicycle that nobody can ride today",
    "she learned to whistle on the long walk home from the market",
    "a blanket and a good book are enough for a very cold evening",
    "the baker gives the last roll of the day to the hungry street cat",
    "they painted the fence green and the gate a bright shade of red",
    "the map was wrong but we found the small village all the same",
    "every autumn the wind carries leaves into the open old garage",
    "his grandmother still writes long letters with a fountain pen",
    "the bridge is closed all day today so the bus takes the longer road",
    "a tiny snail crossed the garden path while we slowly ate our lunch",
)
TRIES = 5
COUNTS_FOR = 300.0  # seconds, from when it is shown until the action is asked again. As long as the answer that offers it
FASTEST = 0.04  # seconds for one character. Nobody types a whole sentence faster than that. Chosen, not measured


def pick() -> int:
    return secrets.randbelow(len(SENTENCES))


def was_typed(sentence: str, typed: List[Tuple[Optional[str], float]]) -> bool:
    """Every character of it, and one after the other. `typed`: the character, None for a wrong one, and when it came, in milliseconds."""
    if [character for character, _ in typed] != list(sentence):
        return False
    times = [at for _, at in typed]  # not always rising: a mistake is corrected later
    return max(times) - min(times) >= shortest(sentence)


def shortest(sentence: str) -> float:
    """Milliseconds that a person needs at least."""
    return (len(sentence) - 1) * FASTEST * 1000.0
