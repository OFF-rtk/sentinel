# Build-in-public posts

One folder per post, numbered in the order they're written:

```
posts/
  TEMPLATE.md                 copy into a new folder as post.md
  001-no-numbers/
    post.md                   LinkedIn text, X text, evidence, status, links once posted
    media/                    images, charts, diagrams, clips to attach
  002-.../                    not in the public repo yet (D-026)
```

Rules (D-006):
- Agents draft; the developer edits and posts. Agents never post.
- Drafts are raw material and are not reviewed for accuracy: the developer rewrites and checks them before posting
  (developer, 2026-12-27, passed on by the coordinator). They still never contain anything private (D-026).
- Every number in a post appears in its "Evidence" line, from a result, commit or problem entry in this repo.
- Every file in `media/` is made from the repo's data or code; `post.md` names how it was made, so it can be redone.
- No keys, private URLs or user data, in text or images.
- After posting, set **Status: Posted** and add the links.

| # | Post | Status |
|---|---|---|
| 001 | [My security project had no numbers](001-no-numbers/post.md) | Draft |
| 002 | Details held back until fixed (D-026) | Draft |
| 003 | [My docs were ahead of my code](003-docs-vs-code/post.md) (M0) | Draft |

## Ideas

In posting order (developer's choice).

| Idea | Needs first |
|---|---|
| 1. I went back to an old project that called itself secure: the most serious holes and how I fixed each one (rework of 002; the full list goes on the portfolio page) | Developer writes and runs the attack scripts, before and after each fix, with scripts and output saved in the repo with the commit; M1 merged; each fix named has a PR; the portfolio page is live. Leave out holes that are still open |
| 2. Follow-up: I ran the DraftKings attack against it, and here is what held and what got through | M2 payouts app, then the M3 baseline with its commit (D-024) |
