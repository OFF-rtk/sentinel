# Settings of an app

One JSON file, kept with the app's own code. It lists every action the app asks about. An action that isn't listed is refused (`unknown_action`), so a typing mistake is noticed and not judged by a guess.
Example: [settings.example.json](settings.example.json).

```json
{ "actions": {
    "login":    { "strictness": "normal", "without_answer": "ask_for_proof", "proofs": ["code", "passkey"] },
    "withdraw": { "strictness": "strict", "without_answer": "hold",          "proofs": ["code", "passkey"] } } }
```

The admin loads it, on the server where Sentinel runs. It counts within 60 seconds, and each file gets a number that stands in the record of every decision made with it:
```bash
docker compose run --rm -T migrate python /db/apps.py settings shop < settings.json
```

| | Values | |
|---|---|---|
| The name | Letters, digits, spaces, `_` and `-`, at most 60, starting with a letter | `login` is always the login: before it, it is the only action, after it, it can't be asked. No other name may look like it, and no two may differ only in capitals, spaces, `_` or `-` |
| `strictness` | `strict`, `normal`, `relaxed` | From which risk Sentinel asks for a proof. It never changes who is blocked, and a new device always needs a proof |
| `without_answer` | `ask_for_proof`, `hold`, `go_on` | What **your server** does when Sentinel is away, slow or gives an error. Sentinel only keeps it. `go_on` means that an outage lets everybody through |
| `proofs` | `code`, `email`, `passkey`; at least one | Which of your second proofs count for this action. A thief often has the mailbox too, so leave `email` out where money moves. See below |

**A weak proof opens only what takes it.** Only a proof that every action of the app takes makes a device known. With `email` allowed for `change language` alone, somebody who passed it can change the
language, and is still a stranger when they withdraw. *The other side of it*: if a login takes a proof that another action doesn't, users who pass that one are asked again in each new session.

| From which risk (0 to 1) a proof is asked | `strict` | `normal` | `relaxed` |
|---|---|---|---|
| Ordinary | 0.40 | 0.50 | 0.60 on a known device, else 0.50 |
| Just after a challenge | 0.40 | 0.40 | 0.40 |
| A session that has looked right for a while, on a known device | 0.40 | 0.60 | 0.60 |

These numbers are those the engine had already. How well they work is not measured yet (M3, M4).

**Which names the AI's review knows.** Sentinel's example policies name actions such as `Payment Approval`. A name they know is always reviewed.
