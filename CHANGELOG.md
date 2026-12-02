# Changelog

Changes to the mnemEcho Pronunciation API, newest first. Within v1, fields and
flags may be added; existing ones keep working.

## 2026-12-02

- Stricter scoring: `clear` now starts at 78 (was 75) and `try_again` runs from 55
  to 77.9 (was 74.9). `native_like` (95 and up) and `far` (under 55) are unchanged.
  The same recording can score slightly lower than before. `model` is now
  `nl-2026-12`.

## 2026-11-09

- `POST /score/text` (and its first name `POST /score`) is now `POST /attempt/text`,
  and the response's `score` is now `match`: how close this recording is to native
  speakers saying the same sentence. The 422 error code `not_scorable` is now
  `unprocessable`. The example scripts are now `attempt.sh`, `attempt.py` and
  `attempt.mjs`.
- `verdict` is now `band`, and its values are `native_like` (95 and up), `clear`
  (75 to 94.9), `try_again` (55 to 74.9) and `far` (under 55). A band is practice
  feedback on one recording, not an assessment of the speaker. These renames break
  the v1 promise above; no client was live on the old names.

## 2026-10-24

- Self-serve keys: make, list and revoke them at https://account.mnemecho.com/keys.
  An account holds up to five keys sharing one quota.
- Tiers: no key (3 scores an hour per address), free (5 an hour, 10 a day), both on
  five example sentences (403 `fixed_texts_only` otherwise) with an hourly limit shared
  by all callers. Paid plans follow.
- `POST /score/text`: the new name of `POST /score`, which keeps working.
- `GET /usage`: each plan and what is left in each window.
- `POST /feedback`: needs, bugs and payment methods wanted; no key needed.
- 402 `quota_exhausted` and `no_plan`, with `resets_at` and where to get more.
- Every error carries a stable `error` code beside `detail`.
- Responses carry `model` and `tier`; scored responses carry `X-RateLimit-*` headers.
- Failed requests no longer cost quota (they count toward the minute rate only).

## 2026-10-23

- `GET /status`: no key, any origin, `{"ok": true}` when the service answers.
- Public documentation, OpenAPI description, examples and this repository.

## 2026-10-23 (scoring)

- `words[].wrong_word`: a word heard as a different word (maart for februari) is
  marked, the word's `ok` is false, and the attempt cannot pass. New flag
  `wrong_word=N`.

## 2026-10-17

- v1 opens for early access: `POST /score`, `GET /health`.
