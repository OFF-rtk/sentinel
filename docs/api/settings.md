# Settings of an app

One JSON file, kept with the app's own code. It lists every action the app asks about. An action that isn't listed is refused (`unknown_action`), so a typing mistake is noticed and not judged by a guess.
Example: [settings.example.json](settings.example.json).

```json
{ "actions": {
    "login":    { "strictness": "normal", "without_answer": "ask_for_proof", "proofs": ["code", "passkey"] },
    "withdraw": { "strictness": "strict", "without_answer": "hold",          "proofs": ["code", "passkey"] } } }
```

The admin loads it, on the server where Sentinel runs or in the dashboard under **APPS**. It counts within 60 seconds, and each file gets a number that stands in the record of every decision made with it:
```bash
docker compose run --rm -T migrate python /db/apps.py settings shop < settings.json
```

| | Values | |
|---|---|---|
| The name | Letters, digits, spaces, `_` and `-`, at most 60, starting with a letter | `login` is always the login: before it, it is the only action, after it, it can't be asked. No other name may look like it, and no two may differ only in capitals, spaces, `_` or `-` |
| `strictness` | `strict`, `normal`, `relaxed` | From which risk Sentinel asks for a proof. It never changes who is blocked, and a new device always needs a proof |
| `without_answer` | `ask_for_proof`, `hold`, `go_on` | What **your server** does when Sentinel is away, slow or gives an error. Sentinel only keeps it. `go_on` means that an outage lets everybody through, **also one that somebody causes by slowing Sentinel down**: it can't be told from any other. Without the limits of the ready-made code, 10 large requests at once were enough on our laptop ([measured](../../.claude/decisions.md), D-103). So choose it only where a wrong yes costs nothing. The [ready-made code](../../sdk/README.md#without-an-answer) holds such an action when the visitor's own request is the reason |
| `proofs` | `code`, `email`, `passkey`; at least one | Which of your second proofs count for this action. A thief often has the mailbox too, so leave `email` out where money moves. See below |
| `sentence` | `true` or `false`; may be left out | Typing a sentence is enough too. Only for something harmless, see [below](#a-typed-sentence) |

**A weak proof opens only what takes it.** Only a proof that every action of the app takes makes a device known. With `email` allowed for `change language` alone, somebody who passed it can change the
language, and is still a stranger when they withdraw. *The other side of it*: if a login takes a proof that another action doesn't, users who pass that one are asked again in each new session.

**When you take a proof away from an action later**, the devices that it made known stay known: Sentinel keeps no note of how a device was proven. If those devices should all prove themselves again, for example
because mailboxes were stolen, give your browsers new device numbers. Then every device is a new one.

## A typed sentence
With `"sentence": true` somebody can type [a sentence that Sentinel shows](README.md#a-sentence-instead-of-a-code) instead of a code. It says nothing about who types, so the settings refuse it unless both are true:
- `without_answer` is `go_on` and `strictness` isn't `strict`. You let the action happen when Sentinel is away, so you have said yourself that it harms nobody.
- The name doesn't sound like money, a payout method, contact data or a login, such as "refund", "cash out", "change card", "change phone" or "sign in". Capitals, spaces, "-" and "_" make no difference. The whole list is in `db/migrations/0018_typed_sentence.sql`.
  The refusal names the word it found. A harmless action can have such a word in its name too: give it another one.

**The list of names only catches mistakes, and it is never complete. You are responsible for setting `sentence` only for actions that harm nobody.** Sentinel can't know what "update profile" does. Never set it for an action that moves money, changes how money leaves, the email address or phone number, or how somebody logs in.

## How strict
| From which risk (0 to 1) a proof is asked | `strict` | `normal` | `relaxed` |
|---|---|---|---|
| Ordinary | 0.40 | 0.50 | 0.60 on a known device, else 0.50 |
| Just after a challenge | 0.40 | 0.40 | 0.40 |
| A session that has looked right for a while, on a known device | 0.40 | 0.60 | 0.60 |

These numbers are those the engine had already. How well they work is not measured yet (M3, M4).

## What a small action changes for a big one: nothing that makes it milder
Somebody could ask about a small action first, to look better when they ask about a big one. So only a **full allow** may change what Sentinel knows: the action's proof is one that every action takes, and was passed in the
last 5 minutes, or the risk is under 0.40, the strictest limit. A test asks for a big action with and without small ones before it, and compares (`engine/tests/v1/test_full_allow.py`).

| What Sentinel knows | A weak proof, such as `email` for `change language` | An allow at a risk of 0.40 or more, such as `relaxed` gives | A full proof |
|---|---|---|---|
| The device is known | No | No | Yes |
| Typing that looked strange | Stays | Stays | Dropped, with what was typed before |
| Typing that could not be read | Stays, also when it came before the login | Stays | Dropped |
| A jump of the cursor | Stays | Stays | Forgotten |
| The last place, for `fast_travel` | Stays the old one | Stays the old one | The new one, with the next allow |
| Strikes, and a device where somebody was blocked | Stay | Stay | Answered for this session |
| Just after a challenge: the lower limits | Stay | Stay | Over |
| Trust, which raises the limit of `normal` to 0.60 | Doesn't grow | Doesn't grow | Grows with new ordinary typing |
| What the typing models learn | Nothing | Nothing | New ordinary typing |
| The pause in learning after a risky place | Goes on | Goes on | Ends with time |
| The note that batches are missing | Stays | Stays | Told once, then over. So also after any other full allow |
| The kept answer to the same `question` | For that action only | For that action only | For that action only |
| The note that batches are missing, and everything above, after a typed sentence | Stays, also when the risk is low | | |
| The review of a login on a new device | Still needed | Still needed | Not needed, when the login itself was asked again and allowed |

What always counts, also from a small action: a block, a challenge, and trust that falls. The price: a user who passes only weak proofs teaches Sentinel nothing, and is asked again.

**Which names the AI's review knows.** Sentinel's example policies name actions such as `Payment Approval`. A name they know is always reviewed.
