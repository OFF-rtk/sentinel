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

1. **Start**: the engine knows nothing about this session. Until it has learned 50 typing windows of a user, it answers
   CHALLENGE to every action that has no new typing, and learns from what is typed then.
2. **In between**: low risk raises trust a little each time, high risk lowers it.
3. **Trusted session**: from a trust score of 0.75 on, typing counts less and the limits are wider. A block sets
   trust back to zero. So should a strong mismatch with the user's own typing, but that is not proven yet (P-003).

Modes, weights and limits: [decision-engine.md](decision-engine.md).

## How Sentinel is Different

### vs. a CAPTCHA
A CAPTCHA is a test the user has to do. Sentinel uses what the user types and does anyway, and asks for something extra
only when it answers CHALLENGE. New users get those challenges until their typing is learned.

### vs. Device Fingerprinting
A fingerprint describes the machine. Sentinel looks at behaviour, and uses the device only as one more signal.

### vs. One Score at Login
Sentinel computes a new risk for each action, so a session that started well can still be stopped later.
