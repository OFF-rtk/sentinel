# Post 001: My security project had no numbers

- **Trigger**: problem P-001 (start of the remaster)
- **Status**: Draft
- **Evidence it relies on**: `docs/journal/problems.md` P-001 (no measured results in any repo; demo bot types at a
  constant 50 ms); `docs/case-study-draftkings-2022.md` (about 60,000 accounts accessed, about $600,000 taken from
  about 1,600 accounts, per DOJ charging documents and press reports)
- **Posted**: not yet

## LinkedIn
I built Sentinel, a behavioural security engine that spots bots and account takeovers by how people type and move the mouse.

It has a demo video where it catches a bot. This week I went looking for proof that it works, and found none.

No detection rate. No false-alarm rate. No speed figure. The bot in the demo types every key exactly 50 ms apart, which almost anything would catch.

A demo shows something *can* work. It doesn't show how often it does.

So I'm remastering it, in public. First come security fixes and a new payouts app to attack. Then I measure:
→ an evaluation harness that replays real typing and mouse data
→ a ladder of attackers, from that naive bot up to a real human using a stolen account
→ a real incident as the benchmark: the 2022 DraftKings attack, where stolen passwords from other breaches opened about 60,000 accounts and about $600,000 was withdrawn

Every login in that attack used the correct password. That's the gap Sentinel is meant to close. Now I have to show whether it does, including where it fails.

I'll post the numbers as they come, good or bad.

What's the most convincing evidence you've seen in a security project?

#buildinpublic #security #machinelearning #softwareengineering

## X
1/ I built a behavioural security engine that catches bots by how they type and move the mouse.

This week I looked for proof it works. There wasn't any. No detection rate, no false-alarm rate. Just a demo against a bot that types every key exactly 50 ms apart.

2/ So I'm remastering it in public. Fixes first, then numbers:
• replay real human typing and mouse data
• a ladder of attackers, from naive bots up to a real person using a stolen account
• benchmark: the 2022 DraftKings takeover, where every login used the correct password

3/ Numbers will be posted as they come, including where it fails.

## Image or video idea
A screenshot of a search across the repos for "accuracy", "precision" and "false positive" returning nothing useful,
next to the demo bot's constant 50 ms typing.
