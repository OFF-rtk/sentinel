# Post 003: My docs were ahead of my code

- **Trigger**: milestone M0 closed (one repo, a method, and docs that match the code)
- **Status**: Draft
- **Evidence it relies on**: P-035 (three version numbers; "<5ms", "<200ms", "90% of traffic"; highest or sum; the arcs) and
  P-001 (nothing measured) in `docs/journal/problems.md`; four repos in one: D-022; checks on every pull request: D-050,
  D-051; same decisions as v2.1: `engine/tests/test_same_decisions.py`
- **For the developer to check**: "I had every document compared with the code" (agents did the comparing). Is that how you
  want to say it under your name?
- **Posted**: not yet

## LinkedIn
My project's docs said its cache answers in under 5 ms. Nobody had ever measured that.

I'm remastering Sentinel, my behavioural security engine, in public. The first milestone was the groundwork: four repos into one, a local setup without cloud accounts, checks on every pull request.

The last task was the docs. An audit had already found some that contradicted the code. So I had every document compared with the code, and that found the rest.

Among them:
→ one page said the risk score is the highest signal, another said it is the sum. It's the sum.
→ the engine reported three different version numbers
→ the auditor's page promised answers in under 200 ms and "90% of traffic" on the small model. No measurement for either.
→ the dashboard's globe draws arcs that "show attack velocity". They show nothing of the kind.

No automatic check had ever compared the two.

So the rule is now: no number without a result in the repo. Every figure I couldn't back is gone, and a test compares the version numbers.

It makes the README less impressive. But now it can be checked.

When did you last check your own docs against your code?

#buildinpublic #security #softwareengineering

## X
1/ My project's docs said its cache answers in under 5 ms. Nobody had ever measured that.

So I had every document of my security engine compared with the code.

2/ Three different version numbers. A risk score that was "the highest signal" on one page and "the sum" on another. A globe with arcs that "show attack velocity" and show nothing of the kind.

3/ New rule: no number without a result in the repo. The README got less impressive, but it can be checked.

Next: security fixes, then the 2022 DraftKings attack against it.
