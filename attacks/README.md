# Attacks

- [`security/`](security/README.md): the attack study on the local stack: every script, result and video.
- `bot.py`: the bot of the demo video, below.

## Bot Attack Demo

A Playwright bot that logs in to the **hosted old demo app** and types with constant timing. It is the script behind the
[demo video](https://youtu.be/WpPNUFyPTwM).

It does not run against the local stack, and it was not run for this version. Detection
rates on the local stack come with M3 ([plan](../docs/remaster-plan.md)).

### Setup

```bash
cd attacks
uv venv --python 3.11 venv
source venv/bin/activate
uv pip install -r requirements.txt
playwright install chromium
```

### Run

It needs the login of a demo account, in `BOT_EMAIL` and `BOT_PASSWORD`. Without them it stops.

```bash
python bot.py
```

A visible browser window opens.

### What It Does

1. Logs in to the hosted demo app.
2. Types the verification text with a fixed pause of 50 ms after every key.
3. Types it again when asked again, and tries to approve a payment.

| Signal | This bot |
|--------|-----|
| Pause between keys | Always 50 ms |
| Mouse | Jumps to where it clicks |
| Typing | No corrections |
