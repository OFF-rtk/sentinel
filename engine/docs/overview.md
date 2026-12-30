# What is Sentinel?

Sentinel checks during the whole session whether the person at the keyboard still behaves like the account's owner, or
like a person at all. It adds to a password or a code; it doesn't replace them.

**Nothing here is measured yet.** This page says what Sentinel is meant to do and how. Results come from the baseline
([plan](../../docs/remaster-plan.md)).

## The Problem
Passwords, codes and CAPTCHAs are gates. After the gate, a user is trusted until the session ends. Whoever steals the
session, or logs in with a stolen password, is trusted just as long.

## How It Works
The app sends the engine the times of key presses, mouse positions and clicks. Before a sensitive action it asks for a
decision, and enforces the answer itself.

1. **Start**: on a device it doesn't know, the engine answers CHALLENGE until the app reports that the user passed its own second proof. From then on
   the device is known, and the engine learns how its user types.
2. **In between**: low risk raises trust a little each time, high risk lowers it.
3. **Trusted session**: from a trust score of 0.75 on, the limits are wider. A block or a long run of strange typing sets trust back to zero. How well
   the typing models tell people apart is not proven yet (P-003).

Modes, weights and limits: [decision-engine.md](decision-engine.md).

## How Sentinel is Different

### vs. a CAPTCHA
A CAPTCHA is a test the user has to do. Sentinel uses what the user types and does anyway, and asks for something extra
only when it answers CHALLENGE, at least once per device.

### vs. Device Fingerprinting
A fingerprint describes the machine. Sentinel looks at behaviour, and a device counts only after its user has proven to be the owner on it.

### vs. One Score at Login
Sentinel computes a new risk for each action, so a session that started well can still be stopped later.
