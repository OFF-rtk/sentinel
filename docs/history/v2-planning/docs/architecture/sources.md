# Sources for the system design

Where each pattern in [system-overview.mmd](system-overview.mmd) comes from. Written 2026-12-18.

The diagram was drawn from established engineering practice; the sources below were looked up
afterwards to back it. Each entry says how firmly it is backed:

- **Checked**: found and read a summary of the source on 2026-12-18 (link given).
- **Known, not re-checked**: a standard reference cited from memory; confirm the exact wording before quoting it.
- **Our design**: no external source; a design choice of this project, justified by the reasoning given. Say so plainly in interviews.

## Architecture and integration

| Pattern in the diagram | Source | Status |
|---|---|---|
| Outbox in the marketplace DB (events saved in the same transaction as the data, published later; consumers must tolerate duplicates) | Chris Richardson, *Pattern: Transactional outbox*, microservices.io/patterns/data/transactional-outbox; AWS Prescriptive Guidance, *Transactional outbox pattern* | Checked |
| Idempotent decision requests and payment calls (same key → same result, no double effect) | Stripe API docs, *Idempotent requests* (docs.stripe.com/api/idempotent_requests); Stripe blog, *Designing robust and predictable APIs with idempotency* | Checked |
| App backend vouches for the session; browser gets a short-lived, single-use token that the server verifies (D-007) | Same shape as reCAPTCHA's server-side check: token valid two minutes, verifiable once to prevent replay, secret kept on the backend (docs.cloud.google.com/recaptcha/docs/verify); Cloudflare Turnstile server-side validation | Checked (the analogy); applying it to telemetry sessions is our design |
| Tenant apps authenticate with OAuth client credentials | IETF RFC 6749, *The OAuth 2.0 Authorization Framework*, §4.4 Client Credentials Grant | Known, not re-checked |
| People log in with OIDC | OpenID Foundation, *OpenID Connect Core 1.0* | Known, not re-checked |
| Schema and role per service (D-011) | Chris Richardson, *Pattern: Database per service*, microservices.io | Known, not re-checked |
| Traces across all services | OpenTelemetry specification and documentation (opentelemetry.io) | Known, not re-checked |
| Model registry with versioned models | Common MLOps practice, e.g. the MLflow Model Registry documentation | Known, not re-checked |
| Three paths separated by latency (D-006) | General practice (keep slow work off the request path); the specific split and the ~6,700 requests/s estimate are ours | Our design |
| Risk tier per action: low fails open, high is held | | Our design |

## Threats and bot defence

| Pattern | Source | Status |
|---|---|---|
| Credential stuffing at login as a threat class | OWASP Automated Threats to Web Applications, **OAT-008 Credential Stuffing** | Checked |
| Fake signups as a threat class | OWASP Automated Threats, **OAT-019 Account Creation** | Checked |
| Velocity and per-source limits (population aggregator, campaign scores) | OWASP *Bot Management and Anti-Automation Cheat Sheet* (rate buckets per IP / ASN, velocity limits on signup) | Checked; cross-session behaviour-signature matching is our addition |
| Signed, numbered telemetry batches with a server nonce | Standard message-authentication and anti-replay practice; no source found for behavioural telemetry specifically | Our design |
| Near-duplicate search to catch replayed human sessions (L3) | Rests on human typing and movement never repeating exactly; no paper checked for this as a detector | Our design (to be validated by the evaluation) |
| Randomised challenge sentence and target layout | Challenge-response principle; no specific source checked | Our design |
| Adaptive red-team rounds with held-out bot families | Standard ML practice of testing on unseen distributions; the loop is ours | Our design |

## Behavioural biometrics

| Pattern | Source | Status |
|---|---|---|
| Keystroke timing as an anomaly-detection problem; shared benchmark; behaviour alone not accurate enough to be the only access control | Killourhy & Maxion, *Comparing anomaly-detection algorithms for keystroke dynamics*, IEEE/IFIP DSN 2009, pp. 125–134 (cs.cmu.edu/~keystroke/KillourhyMaxion09.pdf). 51 subjects, 14 detectors; best equal-error rates ~9.6–10.2% | Checked. Supports D-004 (risk signal, not proof of identity) |
| Free-text typing at scale; typists vary widely; rollover typing is common among fast typists | Dhakal, Feit, Kristensson & Oulasvirta, *Observations on Typing from 136 Million Keystrokes*, CHI 2018 (userinterfaces.aalto.fi/136Mkeystrokes/) | Checked. Warns that "fixed timing" assumptions break on fast typists |
| Mouse dynamics as a behavioural biometric | Ahmed & Traoré, *A New Biometric Technology Based on Mouse Dynamics*, IEEE TDSC 4(3):165–179, 2007, doi:10.1109/TDSC.2007.70207 | Checked |
| Public mouse data | Balabit Mouse Dynamics Challenge data set (github.com/balabit/Mouse-Dynamics-Challenge), released 2016 | Checked that it exists; **licence not yet checked** |
| Movement time grows with distance, shrinks with target size (input-physics features) | Fitts, *The information capacity of the human motor system in controlling the amplitude of movement*, Journal of Experimental Psychology, 1954 | Known, not re-checked |
| Gradient-boosted trees as the main classifier | Chen & Guestrin, *XGBoost: A Scalable Tree Boosting System*, KDD 2016 | Known, not re-checked |
| Anomaly detector for unfamiliar bots | Liu, Ting & Zhou, *Isolation Forest*, ICDM 2008 | Known, not re-checked |
| Calibrated fusion (scores that mean real probabilities) | Platt, probabilistic outputs for SVMs (1999); Guo et al., *On Calibration of Modern Neural Networks*, ICML 2017 | Known, not re-checked |

## LLM safety (review service)

| Pattern | Source | Status |
|---|---|---|
| Attacker text inside data the LLM reads can take control (indirect prompt injection) | Greshake et al., *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection*, AISec@CCS 2023 (arXiv:2302.12173) | Checked |
| Prompt injection is the top LLM risk; mitigate with privilege control and separating untrusted content, since instructions alone don't hold | OWASP Top 10 for LLM Applications 2025, **LLM01 Prompt Injection** (read via secondary summaries; confirm wording on the OWASP GenAI site) | Checked via secondary sources |
| Keep untrusted content away from anything with power to act | Simon Willison, *The Dual LLM pattern* (simonwillison.net/2023/Apr/25/dual-llm-pattern/) | Checked |
| Security by design rather than by model behaviour: control flow fixed by trusted code, untrusted data can't change it | Debenedetti et al. (Google DeepMind, ETH Zurich), *Defeating Prompt Injections by Design* (CaMeL), arXiv:2503.18813, 2025; design-patterns follow-up summarised at simonwillison.net/2025/Jun/13/prompt-injection-design-patterns/ | Checked |
| How Sentinel applies these: the policy engine (trusted code) decides, the LLM only explains, and no LLM output can lift a ban (D-005, D-008) | Follows the principle of the three entries above; the specific split is ours | Our design |

## Privacy

| Pattern | Source | Status |
|---|---|---|
| Typing and movement patterns used to identify people are biometric data | EU GDPR Art. 4(14) and Art. 9; Illinois Biometric Information Privacy Act (740 ILCS 14) | Known, not re-checked; not legal advice |

## Still to source
- Free-text vs fixed-text keystroke verification accuracy (supports the fixed-text step-up).
- Licences of the CMU, Aalto and Balabit data sets before any use.
- Official OWASP GenAI page wording for LLM01.
