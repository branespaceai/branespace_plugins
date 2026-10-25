# Higgsfield skill command reference

This page lists every command the skill may run, in full, and nothing else.
Any other command word, option or script is forbidden.

## How a command is sent

Each command is one Branespace computer action:

- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits. `/usr/bin/env` runs its first argument, `/usr/bin/python3`, as
  the program.
- `arguments`: literal argv entries. No shell parses them, so quotes,
  spaces, `$`, `;` and line breaks inside an argument are passed as they are.
- `cwd`: the working directory from the bound computer plan (shown below as
  WORK_DIR), which is the turn's `work` folder.

Branespace runs the command with a sealed environment:
`PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `HOME`, `USER`, `LOGNAME`, `LANG=C`,
`LC_ALL=C`, `PWD` and `TMPDIR=/tmp`, with no terminal and empty input. The
scripts read `HOME`, to find their files, and `PWD`: `HOME` must be the
account's home folder, and for `estimate`, `generate`, `cancel` and `attach`
`PWD` must name the real working folder. OpenSSL and the system's library
loader still read some variables despite `-I`, so the scripts refuse to run
when any of them is set (see the fixed prefix below). Never add `NAME=value`
arguments.

Limits per command: at most 8,192 bytes per argument (a prompt of up to
2,000 characters fits); stdout is cut off at 786,432 bytes, and the scripts
print at most 65,536; Branespace stops a command after 120 seconds. A script
aims to end within 90 seconds, starts no request with less than 15 seconds
left, no final price check with less than 30 and no generation request with
less than 20, and makes at most 17 requests. Each command also uses one unit
of the Run's computer allowance (often 16), and an approval lives 300
seconds.

Placeholders: WORKSPACE is this skill's `workspace_path` from its own read,
and WORK_DIR is the plan's working directory. In a tail, RECEIPT, SECONDS,
N, PROFILE, TEXT, RATIO, FORMAT, RES, AUDIO, MARK, STAMP, CODE, PARTIES,
AMOUNT and the fixed texts are values you fill in, as SKILL.md says.

## Fixed prefix

Every command starts with these five arguments, in this order, each exactly
once:

| Argument | Why |
| --- | --- |
| `/usr/bin/python3` | The system's Python 3.9 or later, by its fixed path. |
| `-I` | Isolated mode: ignores `PYTHON*` variables and the user's site-packages and keeps the script's folder off the import path. |
| `-S` | Does not import `site`, so no `.pth` file or `sitecustomize` runs in the process that holds the key. |
| `-B` | Writes no bytecode into the skill copy. macOS's /usr/bin/python3 3.9 has bytecode writing off already, so there the scripts cannot tell whether `-B` was given; the checklist still asks for it. |
| `WORKSPACE/hf_rest.py`, `WORKSPACE/hf_review.py` or `WORKSPACE/hf_write.py` | This skill's own entry script, never a path from anywhere else. It loads the skill's other files from its own folder by explicit path. |

Before it loads OpenSSL, touches any file or uses the network, each script
checks, in this order:

1. `bad_prefix` (exit code 2): `-I`, `-S` and `-B` are set, `-O` and `-OO`
   are not (a check never depends on an `assert`), and Python is 3.9 or
   later.
2. `unexpected_environment` (exit code 2), naming the variable, never its
   value: none of `SSL_CERT_FILE`, `SSL_CERT_DIR`, `OPENSSL_CONF`,
   `OPENSSL_CONF_INCLUDE`, `OPENSSL_MODULES`, `OPENSSL_ENGINES` or
   `DEVELOPER_DIR`, and no variable whose name starts with `LD_` or `DYLD_`,
   is set.
3. `unsupported_platform` (exit code 2): the Agent scripts run only on POSIX
   systems such as macOS or Linux; `hf_terminal.py` also runs on Windows.
4. `unexpected_environment` with `variable` `HOME` (POSIX): `HOME` is the
   account's home folder.
5. `bad_cwd` (exit code 2), for `estimate`, `generate`, `cancel` and
   `attach`: the folder is a turn's `work` folder, `PWD` names that same
   folder, and the script is that turn's own copy. Branespace sets `PWD` to
   the folder it chose, while `/usr/bin/env -C` or a wrapper's `cd` moves a
   command without it.
6. `terminal_required` (exit code 2), for the words that run only in the
   user's terminal: a terminal on input and output, no turn workspace in the
   script's or the folder's path, and (POSIX) `PWD` naming the real folder.

A refusal by these checks prints only the result line.

## Values

Options follow the command word, each once, in the order shown, written
`--name=value`. The scripts refuse a repeated option, an abbreviation, a
split `--name value`, a positional argument, the options in another order or
anything else (exit code 2, `bad_arguments`, with `option` and, for a broken
value, `rule`).

| Placeholder | Rule | `rule` on failure |
| --- | --- | --- |
| RECEIPT | 16 lowercase hex digits | shape |
| SECONDS (`--wait=`) | `0` or 1 to 60 without a leading zero | shape, range |
| N (`--image=`) | one digit from 1 to 4 | shape |
| PROFILE | `recraft`, `ideogram`, `grok`, `seedance`, `kling` or `minimax` | choice |
| TEXT (`--prompt=`) | 3 to 2,000 characters, at most 7,000 UTF-8 bytes; line breaks only as LF, at most 20; no tab, carriage return, control, format, private-use, unassigned, line or paragraph separator character, no invisible character and no space other than the plain space; no space or line break at either end; NFC; no word that mixes letters of two look-alike alphabets among Latin, Cyrillic, Greek, Armenian, Cherokee, Coptic and the fullwidth, halfwidth and mathematical forms | length, characters, lines, mixed_scripts |
| RATIO (`--aspect=`) | image profiles: `1:1`, `16:9`, `9:16`, `4:3`, `3:4`, `3:2`, `2:3`; video profiles: `16:9`, `9:16`, `1:1` | choice |
| FORMAT (`--format=`, recraft) | `jpg`, `webp`, `png` | choice |
| SECONDS (`--duration=`) | `5` or `10` | choice |
| RES (`--resolution=`) | seedance `720p`, `480p`; kling `720p`, `1080p` | choice |
| AUDIO (`--audio=`, seedance) | `off`, `on` | choice |
| MARK (`--watermark=`, minimax) | `off`, `on` | choice |
| STAMP (`--expect=`) | `g-` and 32 lowercase hex digits, from the estimate | shape |
| CODE (`--confirm=`) | 10 characters of `A-Z` and `2-7`, from the estimate | shape |
| PARTIES (`--send-prompt-to=`) | exactly the profile's text below, such as `Higgsfield and ByteDance` | (code `acknowledgement_mismatch`) |
| AMOUNT (`--max-usd=`) | one digit without a leading zero, a point and two digits, at least `0.01` | shape, range |
| SPEND (`--spend=`) | exactly `up to AMOUNT USD of my Higgsfield balance`, AMOUNT byte-identical to `--max-usd=` | (code `acknowledgement_mismatch`) |
| SEND_IMAGE (`--send-image-to=`) | exactly `my model provider on later turns` | (code `acknowledgement_mismatch`) |
| IMAGES (`caps --images=`) | `0` or 1 to 50 without a leading zero | shape, range |
| VIDEOS (`caps --videos=`) | `0` or 1 to 10 without a leading zero | shape, range |

`--max-usd=` above 5.00 is `max_above_ceiling` (exit code 2), not
`bad_arguments`; in `estimate` it is checked before anything is sent. After
the shape is found, `estimate` and `generate` check that the options are
exactly the named profile's, in its order; otherwise `bad_arguments` with
`rule` `profile_options` and `option` the first name that differs.

## Profiles and prices

| Profile | Route | Kind | Model (provider) | Options, first value suggested | Fixed values | Parties |
| --- | --- | --- | --- | --- | --- | --- |
| `recraft` | `recraft/v4.1/text-to-image` | image | Recraft V4.1 (Recraft) | `--aspect=` 1:1, 16:9, 9:16, 4:3, 3:4, 3:2, 2:3; `--format=` jpg, webp, png | resolution 1k | Higgsfield and Recraft |
| `ideogram` | `ideogram/v4.0` | image | Ideogram 4.0 (Ideogram) | `--aspect=` as recraft | rendering_speed DEFAULT | Higgsfield and Ideogram |
| `grok` | `xai/grok-imagine-image-2.0` | image | Grok Imagine 2.0 (xAI) | `--aspect=` as recraft | quality medium, resolution 1k | Higgsfield and xAI |
| `seedance` | `bytedance/seedance-2.0/text-to-video` | video | Seedance 2.0 (ByteDance) | `--aspect=` 16:9, 9:16, 1:1; `--duration=` 5, 10; `--resolution=` 720p, 480p; `--audio=` off, on | none | Higgsfield and ByteDance |
| `kling` | `kling-video/v3.0-turbo/text-to-video` | video | Kling 3.0 Turbo (Kling) | `--aspect=` 16:9, 9:16, 1:1; `--duration=` 5, 10; `--resolution=` 720p, 1080p | none | Higgsfield and Kling |
| `minimax` | `minimax/h3/text-to-video` | video | MiniMax H3 (MiniMax) | `--aspect=` 16:9, 9:16, 1:1; `--duration=` 5, 10; `--watermark=` off, on | resolution 2K | Higgsfield and MiniMax |

Exact bodies, with the first values and the prompt P (canonical JSON, keys
sorted; a non-ASCII character travels as a `\uXXXX` escape):

| Profile | Body |
| --- | --- |
| recraft | `{"aspect_ratio":"1:1","output_format":"jpg","prompt":"P","resolution":"1k"}` |
| ideogram | `{"aspect_ratio":"1:1","prompt":"P","rendering_speed":"DEFAULT"}` |
| grok | `{"aspect_ratio":"1:1","prompt":"P","quality":"medium","resolution":"1k"}` |
| seedance | `{"aspect_ratio":"16:9","duration":5,"generate_audio":false,"prompt":"P","resolution":"720p"}` |
| kling | `{"aspect_ratio":"16:9","duration":5,"prompt":"P","resolution":"720p"}` |
| minimax | `{"aigc_watermark":false,"aspect_ratio":"16:9","duration":5,"prompt":"P","resolution":"2K"}` |

Published prices on Higgsfield's own pages, 2026-10-15 (discounts are
promotional; the estimate is what counts):

| Profile | Published price |
| --- | --- |
| recraft | 0.035 USD per image at 1k |
| ideogram | 0.03 USD per image |
| grok | from 0.04 USD per image |
| seedance | from 0.0985 USD per second at 480p; the 720p rate is not published |
| kling | 0.056 USD per second at 720p, 0.07 USD per second at 1080p |
| minimax | 0.065 USD per second |

The first estimate prices these settings with the fixed placeholder prompt
neutral-v1, "A plain white ceramic cup on a wooden table in soft
daylight.", and never sends yours; generate prices the exact request again
just before it submits and refuses (not_sent) above --max-usd. Whether an
estimate call itself is free is not documented.

## 1. Check the setup

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_rest.py", "check"], "cwd": "WORK_DIR"}
```

No request, nothing created. `data`: `python`, `isolated`, `no_site`,
`optimize`, `dont_write_bytecode`, `ssl_library`, `tls_minimum`,
`ca_certificates`, `platform`, `store` (`kind`, `status` of `present`,
`missing`, `locked`, `ambiguous`, `unreadable` or `unavailable`, and
`reason`; the store is probed, the key is never loaded), `state_folder`
(`ok`, `missing` or `unsafe`), `results_root`, `unresolved`, `reflected` and
`last_24_hours` (as in `receipts`; null when the state folder is unsafe).
Exit code 0 when the store is `present` and the state folder is
`ok` or `missing`; otherwise exit code 3 with `key_missing`, `store_locked`,
`store_ambiguous`, `store_unreadable`, `store_unavailable` or
`state_unsafe`, and the same `data`; `store_unavailable` and `store_locked`
also carry the store's `reason`.

## 2. List receipts

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_rest.py", "receipts"], "cwd": "WORK_DIR"}
```

No request, no lock, never creates the state folder. `data`: `rows` (newest
first, at most 50, then `truncated` is true), `unresolved`, `state_folder`
and `last_24_hours` (`since`, the start of the 24-hour window, and `images`
and `videos`, each with `used` and `cap`). Each row: `receipt`, `profile`,
`kind`, `created`, `state`, `reason`,
`provider_status`, `request_id`, `estimate_usd`, `fresh_usd`, `max_usd`,
`cancellation`, `saved`, `resolution` and `blocking`. A `not_sent` row shows
that the prompt went, or may have gone, to Higgsfield for the final price
check although nothing was generated.

## 3. Estimate a generation

The first turn. One request per profile (the options follow the profile's
row above):

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py", "estimate", "--profile=recraft", "--aspect=RATIO", "--format=FORMAT", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py", "estimate", "--profile=ideogram", "--aspect=RATIO", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py", "estimate", "--profile=grok", "--aspect=RATIO", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py", "estimate", "--profile=seedance", "--aspect=RATIO", "--duration=SECONDS", "--resolution=RES", "--audio=AUDIO", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py", "estimate", "--profile=kling", "--aspect=RATIO", "--duration=SECONDS", "--resolution=RES", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py", "estimate", "--profile=minimax", "--aspect=RATIO", "--duration=SECONDS", "--watermark=MARK", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py", "estimate", "--max-usd=AMOUNT", "--repeat-of=RECEIPT", "--profile=kling", "--aspect=RATIO", "--duration=SECONDS", "--resolution=RES", "--prompt=TEXT"], "cwd": "WORK_DIR"}
```

The last one shows where the two optional options go: `--max-usd=` (the most
the user said they accept) right after `estimate`, and `--repeat-of=` (a
deliberate repeat) right before `--profile=`.

The placeholder: `neutral-v1`, "A plain white ceramic cup on a wooden table
in soft daylight." It is one fixed constant for every profile, never derived
from your prompt, not even from its length. Steps:

1. The self-check, the turn-folder rule and the values; `--max-usd=` above
   5.00 is `max_above_ceiling` before anything else.
2. The key from the operating system's store (`key_missing`, `store_*`).
3. The state folder (made when missing), its lock (`busy`), and the
   settling of records of dead commands; a reflected-key marker is
   `credential_reflected`.
4. Both bodies: the real one with your prompt, and the priced one with the
   placeholder; they must differ only in `prompt`.
5. Local guards, before any request: an unresolved generation
   (`generation_blocked`), the kind's cap over the last 24 hours
   (`daily_cap_reached`), an identical generation of the last hour
   (`duplicate`; `--repeat-of=` must then name its newest receipt, else
   `repeat_mismatch`), and 20 open estimates (`reviews_full`).
6. The last price check: when a final price check of this exact request in
   the last hour was above its agreed most, that price counts too.
7. One request `POST /estimate/<route>` with the priced body, no
   Idempotency-Key. Your prompt is used only locally here: for its digest,
   its checks and its fence. Higgsfield's reply: 200 with an estimate
   continues; another 200 is `bad_response`; 400 or 422 `estimate_refused`;
   401 `key_rejected`; 403 `insufficient_credits`; 404, 423 or 503
   `model_unavailable`; 3xx, 429 or another 5xx `higgsfield_unavailable`;
   anything else `bad_response`.
8. The price is the estimate, or the last check when higher; above 5.00 is
   `estimate_above_ceiling` and nothing is recorded. The suggested amount is
   the price rounded up to cents. A `--max-usd=` below it is
   `max_below_estimate` (with `max_usd` and `usd`); otherwise it is the
   agreed amount, and without it the suggested amount is.
9. A review record (no prompt, no body; keyed digests only), the stamp and
   the confirmation code, which covers the real body, the placeholder's ID
   and digest, the estimate and the agreed amount.

`data`: `action`, `profile`, `title`, `vendor`, `kind`, `route`, `settings`,
`prompt` (printed once), `fence`, `text_checks`, `body_to_send` (the exact
body generate will send, with its prompt shown as `(the prompt above)`),
`placeholder`, `priced_body` (the body this request sent, as sent),
`estimate` (`usd`, `credits`), `last_check` (`receipt`, `usd`, `created`, or
null), `published_price`, `max_usd`, `parties`, `spend`, `last_24_hours`
(`since`, `kind`, `used`, `cap`), `repeat_of`, `review`, `expect`, `confirm`,
`expires_in_seconds` (900), `generate_tail` (the generate command, with
`--prompt=(the prompt above)` last and `--repeat-of=` after `--confirm=`
when the estimate had one) and `disclosure`:

```text
This estimate sent Higgsfield only these settings, with a fixed placeholder in place of your prompt; your prompt has not been sent to Higgsfield. If you reply with the code, the generate command sends your prompt and these settings to Higgsfield, which uses {VENDOR}'s model to make the {KIND}: first for a final price check of the exact request, then for the generation, and it stops before generating if that price is above the most you accept. The charge comes from your prepaid Higgsfield API balance. Higgsfield documents that failed and moderated requests are not charged and that a canceled queued request is refunded. Higgsfield may use prompts and outputs to train its models unless you have an Enterprise agreement, and keeps outputs for at least seven days. Never put a real person's full name, contact details or other sensitive personal data in a prompt, never ask for a real, identifiable person without their permission, and never ask for anything sexual or harmful about minors.
```

`untrusted` is false: nothing in the result is Higgsfield's text but the two
numbers. A review expires after 15 minutes.

## The agreement

The Agent answers with SKILL.md's template, which ends with the line "Reply
with the code CODE to go ahead.", and ends the turn. The go-ahead counts only
if the user's latest message contains that code: the scripts cannot see the
user's messages, and Branespace can start a later turn without the user
answering (a message typed while a turn runs is sent when it ends, and a
scheduled prompt can run in the same conversation). With every line
at its longest the agreement is about 4,700 characters with a 2,000-character
prompt and about 8,700 with a prompt made only of backticks. Branespace
starts the next turn only while the user's message and the agreement
together stay under 12,000 characters, so the user's message should stay
under about 7,300 characters, or 3,300 in the backtick case.

## 4. Generate the agreed request

A later turn, and only when the user's latest message contains the
agreement's confirmation code. One request per profile:

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_write.py", "generate", "--max-usd=AMOUNT", "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=Higgsfield and Recraft", "--expect=STAMP", "--confirm=CODE", "--profile=recraft", "--aspect=RATIO", "--format=FORMAT", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_write.py", "generate", "--max-usd=AMOUNT", "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=Higgsfield and Ideogram", "--expect=STAMP", "--confirm=CODE", "--profile=ideogram", "--aspect=RATIO", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_write.py", "generate", "--max-usd=AMOUNT", "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=Higgsfield and xAI", "--expect=STAMP", "--confirm=CODE", "--profile=grok", "--aspect=RATIO", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_write.py", "generate", "--max-usd=AMOUNT", "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=Higgsfield and ByteDance", "--expect=STAMP", "--confirm=CODE", "--profile=seedance", "--aspect=RATIO", "--duration=SECONDS", "--resolution=RES", "--audio=AUDIO", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_write.py", "generate", "--max-usd=AMOUNT", "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=Higgsfield and Kling", "--expect=STAMP", "--confirm=CODE", "--profile=kling", "--aspect=RATIO", "--duration=SECONDS", "--resolution=RES", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_write.py", "generate", "--max-usd=AMOUNT", "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=Higgsfield and MiniMax", "--expect=STAMP", "--confirm=CODE", "--profile=minimax", "--aspect=RATIO", "--duration=SECONDS", "--watermark=MARK", "--prompt=TEXT"], "cwd": "WORK_DIR"}
```

With `--repeat-of=RECEIPT` from the agreement, it comes right after
`--confirm=`. Write exactly the agreement's command, with the user's prompt
in place of `(the prompt above)`.

Phase L, local; nothing is sent:

1. The self-check, the turn-folder rule and the values.
2. `--spend=` and `--send-prompt-to=` exactly as above
   (`acknowledgement_mismatch` with `option`).
3. `--max-usd=` at most 5.00 (`max_above_ceiling`).
4. The key from the store.
5. The state folder, its lock, the settling of dead commands, the marker.
6. `generation_blocked`, then `daily_cap_reached`.
7. Both bodies and their digests.
8. The review of this exact request, key and repeat: none is
   `review_missing`; an expired one `review_expired`; one from this turn, or
   from a turn whose folder was made in the same second or earlier,
   `review_same_turn`.
9. The duplicate guard of the last hour (`duplicate`, `repeat_mismatch`).
10. `--max-usd=` equal to the agreed amount, else `max_not_agreed` (with
    the agreed `max_usd`): to allow another amount, estimate again with it.
11. The confirmation code recomputed from the arguments and the review, and
    its hash, else `confirm_mismatch`.
12. At least 30 seconds left, else `deadline_exceeded`.

Phase P, the final price check, the first time the prompt is sent to
Higgsfield:

13. A new receipt in state `pricing`, with a fresh Idempotency-Key, saved
    durably before anything is sent (`receipt_not_writable`).
14. One request `POST /estimate/<route>` with the exact body, no
    Idempotency-Key.
15. The outcome:

| Final price check | Receipt | Review | Result |
| --- | --- | --- | --- |
| 200 with an estimate at most `--max-usd` | continues | kept | - |
| 200 with an estimate above `--max-usd` | `not_sent`, reason `price_above_max`, the price recorded | voided | `not_sent` (exit code 10) with `reason`, `usd`, `max_usd`, `receipt` |
| 400 or 422 | `not_sent`, reason `estimate_refused` | voided | `not_sent` (exit code 10) with `reason`, `http_status`, `correlation_id`, `receipt` |
| any other reply, a network or TLS failure, the time, or a reply that holds the key | `not_sent`, reason `price_check_failed` | kept | the code of the estimate's reply table, `network_error`, `tls_failed`, `deadline_exceeded` or `credential_reflected`, with `receipt` |

16. A stop signal, or less than 20 seconds left: `not_sent` (reason
    `stopped` or `deadline`).

Phase W:

17. The receipt moves to `dispatching` with the exact body kept for a
    replay, saved durably before anything more is sent
    (`receipt_not_writable`; the receipt then stays `pricing` until the next
    lock settles it as `not_sent`).
18. The review is consumed (else `not_sent`, reason `review_not_consumed`).
19. `{"event":"claimed","receipt":"..."}` is printed.
20. The stop and time checks again (`not_sent`).
21. One request `POST /<route>` with the same exact body and the
    Idempotency-Key, never retried, never a webhook.
22. The classification:

| Reply or event | Receipt state | Exit | Code |
| --- | --- | --- | --- |
| 200, 201 or 202 with a request ID, a provider status, and status and cancel URLs absent or the pinned ones | `submitted` | 0 | none |
| 200, 201 or 202 otherwise | `accepted_unverified` | 5 | `accepted_unverified` |
| 400 or 422 | `refused` | 7 | `submit_refused` |
| 401 | `refused` | 4 | `key_rejected` |
| 403 | `refused` | 4 | `insufficient_credits` |
| 404 or 423 | `refused` | 4 | `model_unavailable` |
| 3xx, 429, any 5xx or any other status | `outcome_unknown` | 5 | `outcome_unknown` |
| a failure after the connection was made | `outcome_unknown` | 5 | `outcome_unknown` |
| the connection failed | `not_sent`, reason `connect_failed` | 10 | `not_sent` |
| the TLS handshake or its certificate check failed | `not_sent`, reason `tls_failed` | 10 | `not_sent` |
| the final receipt could not be saved | stays `dispatching` until the next lock settles it | 5 | `receipt_not_finalized` |

The pinned URLs are `https://api.higgsfield.ai/requests/<request_id>/status`
and `.../cancel`. A 400 may also mean that the account's limit of requests
running at once is reached. Success `data`: `receipt`, `state`
(`submitted`), `request_id`, `provider_status`, `profile`, `kind`,
`estimate_usd`, `fresh_usd`, `max_usd`, `http_status`, `correlation_id` and
`next` (`status`).

## 5. Read the status

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_rest.py", "status", "--receipt=RECEIPT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_rest.py", "status", "--receipt=RECEIPT", "--wait=SECONDS"], "cwd": "WORK_DIR"}
```

Only for a `submitted` receipt with a request ID (else `no_request_id`
before any request). `GET /requests/{id}/status`; the first read is
immediate, then, while the request is `queued` or `in_progress`, after 2,
3, 4.5, 6.75 and then 10 seconds, plus up to half a second, only while the
waited time stays within `--wait=` and at most 12 reads. A failed read ends
the command. 200 with a valid status updates the receipt (forward only; a
contradiction is `status_conflict`); another 200 is `bad_response`; 401
`key_rejected`; 404 `request_not_found`; 3xx, 429 or 5xx
`higgsfield_unavailable`. Statuses: `queued`, `in_progress`, `completed`,
`failed`, `nsfw` and `canceled`; an unknown one is never taken for any of
them. `data`: `receipt`, `request_id`, `profile`, `kind`, `status`,
`outputs`, `error` (Higgsfield's text, scrubbed, then cut to 300 printed
characters), `error_cut`, `error_redacted`, `fence`, `reads`,
`waited_seconds`, `checked`, `cancellation` and `next` (`save`, `status` or
null).

## 6. Cancel a queued request

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_write.py", "cancel", "--receipt=RECEIPT"], "cwd": "WORK_DIR"}
```

From a turn folder, for a `submitted` receipt with a request ID whose cancel
was never sent (`cancel_done` otherwise). One fresh status read: anything
but `queued` is `not_queued`. The cancel is recorded durably as
`dispatching`, then one `POST /requests/{id}/cancel` with an empty body:

| Reply or event | Cancellation | Exit | Code |
| --- | --- | --- | --- |
| 202 | `accepted` | 0 | none; `next` is `status` |
| 400 | `too_late` | 2 | `cancel_too_late` |
| 401 | `refused` | 4 | `key_rejected` |
| 404 | `refused` | 6 | `request_not_found` |
| the connection failed | `not_sent`; a new cancel is allowed | 8 | `network_error` or `tls_failed` |
| any other reply, or a failure after the connection | `unknown` | 8 | `cancel_unknown` |
| the command was stopped before its reply | `unknown`, set by the next lock | - | later `cancel_done` |

A cancel is never sent twice; `accepted` is not yet `canceled`: run
`status`.

## 7. Save the outputs

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_rest.py", "save", "--receipt=RECEIPT"], "cwd": "WORK_DIR"}
```

For a `submitted` receipt. When every output is already saved and unchanged,
nothing is requested. Otherwise one status read (`not_completed` with
`status`, or `no_outputs`), then each output not yet saved is downloaded into
`results/<receipt>/` under the state folder: the address is checked, the
bytes go to a private part file, their type and size are checked, the result
is recorded in the receipt, and only then does the part get its final name
(`image-1.jpg` ... `image-4.webp`, `video.mp4` or `video.mov`), which never
replaces an existing file.

Download rules, every hop:

- The address: `https`, a DNS host name (no IP literal, no trailing dot),
  port 443, no user name or password, no fragment, a path, at most 16,384
  printable characters; else `download_refused` with `host`, before any
  connection.
- The name's 1 to 32 addresses must all be public by explicit checks (no
  private, loopback, link-local, documentation, multicast, 6to4, Teredo,
  NAT64, ISATAP or reserved range); else `download_refused`.
- The addresses are tried in the system's own order, duplicates removed, at
  most four: a connection that cannot be made (refused, unreachable or timed
  out after 5 seconds) moves on to the next address; a TLS or certificate
  failure is `tls_failed` with `host` and is never retried on another
  address. The socket is pinned to the checked address while TLS 1.2 or
  later verifies the host name.
- The request sends only `Accept`, `Accept-Encoding: identity` and
  `User-Agent`: never the key, a cookie or a referrer.
- 301, 302, 303, 307 or 308 with exactly one `Location` is followed, checked
  again in full, at most 3 times; anything else but 200 is
  `download_failed` with `host` and `http_status`.
- The 200: `Content-Encoding` absent or `identity`; not `text/html`
  (`unexpected_content`); at most 24 MiB for an image and 80 MiB for a video
  (`download_too_large`); the bytes read in chunks within the command's time
  (`deadline_exceeded`); exactly the stated `Content-Length`.

Content checks: PNG (an `IHDR` first, each side 1 to 16,384), JPEG (the size
from its first frame header within 1 MiB, when present), WebP (`VP8 `,
`VP8L` or `VP8X`), MP4 (major brand `isom`, `iso2`, `iso4`, `iso5`, `iso6`,
`mp41`, `mp42`, `avc1`, `M4V `, `dash` or `msnv`) or MOV (`qt  `), of the
profile's kind; a declared `Content-Type` other than an octet stream must be
the same type; anything else is `unexpected_content`. The bytes are kept
exactly as received. A failed save leaves no file and may simply be run
again. `data`: `receipt`, `request_id`, `folder` (with `~` for the home
folder), `files` (`file`, `bytes`, `sha256`, `type`, `width`, `height`,
`attachable`, `reason`), `downloaded`, `download` (`hosts`, `redirects`) and
`notice`. `untrusted` is true whenever host names are printed.

## 8. Attach a saved image

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_rest.py", "attach", "--send-image-to=my model provider on later turns", "--receipt=RECEIPT", "--image=N"], "cwd": "WORK_DIR"}
```

From a turn folder. Only an image (`wrong_kind`) that was saved
(`not_saved`) and is unchanged (`result_missing`), of type JPEG, PNG or
WebP, at most 786,432 bytes, with a known size of at most 8,000 pixels a
side and 40 million in all (`not_attachable` with `reason` `type`,
`too_large` or `dimensions`). The turn's outputs folder must be private,
hold fewer than 4 regular files with one link each and at most 2 MiB with
this one (`outputs_unavailable` with `reason` `count`, `size` or `unsafe`),
and not hold the name already (`output_exists`). The image is copied, never
linked, as `higgsfield-<receipt>-<N>.<jpg|png|webp>`. `data`: `attached`,
`bytes`, `sha256`, `type`, `width`, `height` and `notice`.

## Receipts and what they keep

A receipt is written before the prompt is first sent to Higgsfield, at the
final price check, and again, durably, before the generation request; so
`receipts` shows each time the prompt went to Higgsfield. It keeps in clear
IDs, times, the states, the reasons and the amounts (the estimate,
the final price and the agreed most); the request body only as a keyed
digest, except `pending_body` while an outcome is unresolved, which holds
the exact body with the prompt for a replay and is removed once the outcome
is settled; the Idempotency-Key; and for each saved file its name, size,
SHA-256, type and size in pixels. Never a key, a URL or an output byte. A
`not_sent` receipt records a final price check that sent, or may have sent,
the prompt although nothing was generated: `price_above_max` and
`estimate_refused` (Higgsfield received it), `price_check_failed` and a
settled `stopped` (it may have reached Higgsfield), and `review_not_consumed`,
`stopped`, `deadline`, `connect_failed` and `tls_failed` after the price
check (Higgsfield received it at the price check). In every case no
generation request was sent. An uncertain receipt (`dispatching`,
`outcome_unknown`, `accepted_unverified`) without the user's verdict blocks
every generation.

## Words that run only in the user's terminal

`hf_terminal.py signin`, `signout`, `caps` and `resolve --receipt=RECEIPT`
are the user's own, in their own terminal ([setup.md](setup.md)). They
refuse without a terminal on input and output, whenever the script or the
folder lies in a turn's workspace, and (POSIX) when `PWD` is missing or names
another folder (`terminal_required`). Never run them, and never wrap a
command in `script`, `expect` or anything else that provides a terminal.

- `signin` checks the user's new key with one status read of a request that
  does not exist, then saves it in the operating system's credential store.
- `signout` deletes it.
- `caps` shows the counts of the last 24 hours and the caps, or sets them
  (images 0 to 50, videos 0 to 10). An attempt counts for 24 hours from when
  it was made, never by calendar day: every receipt that may have been
  charged (`dispatching`, `submitted`, `accepted_unverified` or
  `outcome_unknown`) from its `created` time, and every replay that may have
  started a generation from its start; never `pricing`, `refused` or
  `not_sent`.
- `resolve` settles an unclear generation: a replay (within 1 hour, at most 3
  times, with the same key, priced first and refused above the agreed most),
  a status check of a recorded request ID, or the user's verdict `created` or
  `not_created`. While it waits for the user, the commands of this skill
  answer `busy`.

## Output

stdout holds two lines: the script's own line, then the result; `generate`,
and a replay in `resolve`, print the `claimed` line between them once the
receipt is saved. A refusal by the prefix checks prints only the result
line.

```text
{"event":"script","name":"hf_write.py","version":"0.1.0","sha256":{"hf_model.py":"...","hf_profiles.py":"...","hf_rest.py":"...","hf_results.py":"...","hf_review.py":"...","hf_store.py":"...","hf_terminal.py":"...","hf_wire.py":"...","hf_write.py":"...","os_vault.py":"..."}}
{"event":"claimed","receipt":"0123456789abcdef"}
{"schema":"branespace.skill.higgsfield.result.v1","command":"generate","status":"ok","exit":0,"calls":[...],"untrusted":true,"data":{...},"truncated":false}
{"schema":"branespace.skill.higgsfield.result.v1","command":"generate","status":"error","exit":10,"calls":[...],"untrusted":false,"error":{"code":"...","message":"..."},"truncated":false}
```

`calls` names each request by its template, `POST /estimate/<route>`, `POST
/<route>`, `GET /requests/{id}/status`, `POST /requests/{id}/cancel` or `GET
download` with its `host`, never an ID or a link, with the HTTP status or
null, and `prompt`: `placeholder` for the first estimate, `exact` for the
final price check, the generation and a replay's check and request, null for
the others. `untrusted` is true whenever the result carries text taken from
a reply: Higgsfield's `error` text, a correlation ID or a download host name.
`truncated` is true only when `receipts` cut its rows at 50. Every
non-ASCII, bidirectional or invisible character appears as a `\uXXXX`
escape. If the lines would exceed 65,536 bytes, the result is replaced by
`output_too_large`, which keeps `receipt` and `receipt_state` when the
command has a receipt.

## Errors and extras

Each code has one exit code and one fixed message:

| Exit | Code | Message |
| --- | --- | --- |
| 1 | `bad_response` | Higgsfield returned a reply this script does not accept; nothing was kept. |
| 1 | `status_conflict` | Higgsfield reported a status that contradicts the recorded one; nothing was changed. |
| 1 | `estimate_refused` | Higgsfield refused to price this request (HTTP 400 or 422); nothing was generated. |
| 1 | `output_too_large` | The result does not fit the output limit; nothing else was printed. |
| 1 | `internal_error` | Unexpected internal error. |
| 2 | `bad_prefix` | Run only as /usr/bin/python3 -I -S -B SCRIPT, or py -3 -I -S -B in a Windows terminal, with Python 3.9 or later and without -O. |
| 2 | `unexpected_environment` | A refused variable is set, or HOME is not the account home. |
| 2 | `unsupported_platform` | This command runs only on POSIX systems such as macOS or Linux; on Windows only hf_terminal.py runs. |
| 2 | `bad_arguments` | Not a documented form or value; give each option once as --name=value, in the documented order. |
| 2 | `bad_cwd` | Run only from this turn's work folder with this turn's own script copy. |
| 2 | `terminal_required` | This runs only in the user's own terminal, never in a turn folder. |
| 2 | `input_invalid` | The answer typed in the terminal was not accepted, or came too late; nothing was changed. |
| 2 | `key_format` | The key ID or secret is not in the accepted format; nothing was saved. |
| 2 | `key_not_rotated` | This is the key that a Higgsfield reply held; create a new key in the console, revoke this one, then run signin. |
| 2 | `confirm_mismatch` | The confirmation code does not fit this exact request and amount; estimate again. |
| 2 | `acknowledgement_mismatch` | --spend, --send-prompt-to or --send-image-to is not the exact text required. |
| 2 | `max_below_estimate` | --max-usd is below Higgsfield's estimate for this request; nothing was recorded. |
| 2 | `max_above_ceiling` | --max-usd is above this skill's ceiling of 5.00 USD per generation. |
| 2 | `max_not_agreed` | --max-usd is not the amount in the agreement; to allow another amount, estimate again with it. |
| 2 | `no_request_id` | This receipt has no confirmed Higgsfield request ID: it was never submitted, or the user resolves it in their own terminal. |
| 2 | `not_queued` | The request is no longer queued, so it can no longer be canceled. |
| 2 | `cancel_done` | A cancel was already sent for this request; it is never sent twice. |
| 2 | `cancel_too_late` | Higgsfield says the request has already started (HTTP 400); it cannot be canceled. |
| 2 | `not_completed` | The request has not completed; there is nothing to save yet. |
| 2 | `wrong_kind` | Only a saved image can be attached; videos never are. |
| 3 | `key_missing` | No Higgsfield key is saved; the user runs signin in their own terminal. |
| 3 | `store_unavailable` | The operating system's credential store cannot be reached; see setup.md. |
| 3 | `store_locked` | The credential store or its collection is locked; the user unlocks it. |
| 3 | `store_ambiguous` | More than one saved item matches; the user removes the extra one. |
| 3 | `store_unreadable` | The saved item is not one this skill wrote; the user runs signin again. |
| 3 | `store_failed` | The credential store did not save or read back the key; nothing was used. |
| 3 | `state_unsafe` | The state folder or a file in it is a link, not private or unreadable. |
| 3 | `busy` | Another command of this skill, or the user's terminal dialog, holds the lock; try again later. |
| 3 | `receipt_unreadable` | A receipt or review record cannot be read. |
| 3 | `receipt_not_writable` | The receipt could not be saved; the generation request was not sent. |
| 3 | `review_missing` | No review fits this exact request, key and repeat; estimate again. |
| 3 | `review_expired` | The review has expired; estimate again. |
| 3 | `review_same_turn` | The review is from this same turn; the user answers first, and generate runs in a later turn. |
| 3 | `reviews_full` | Too many open estimates; they expire 15 minutes after they were made. |
| 3 | `duplicate` | An identical generation exists from the last hour; tell the user, never repeat it. |
| 3 | `repeat_mismatch` | --repeat-of must name the newest identical generation of the last hour. |
| 3 | `unknown_receipt` | No receipt with this ID here, or it needs no resolution. |
| 3 | `results_unsafe` | The results folder or a file in it is a link, not private or not the recorded one. |
| 3 | `result_missing` | The saved file is missing or changed; run save again. |
| 3 | `not_saved` | This image has not been saved yet; run save first. |
| 3 | `not_attachable` | This image does not fit the conversation's limits; it stays in the results folder. |
| 3 | `outputs_unavailable` | The turn's outputs folder is full, unsafe or over its limits. |
| 3 | `output_exists` | This image is already in the turn's outputs folder. |
| 3 | `replay_closed` | A replay is no longer allowed for this receipt; record a verdict instead. |
| 4 | `key_rejected` | Higgsfield refused the saved key (HTTP 401); the user checks it and runs signin. |
| 4 | `insufficient_credits` | Higgsfield reported insufficient credits (HTTP 403); nothing was charged. |
| 4 | `model_unavailable` | This model is not available to this account now (HTTP 404, 423 or 503). |
| 4 | `credential_reflected` | A Higgsfield reply held this key; nothing of it was printed. The user rotates the key and runs signin. |
| 5 | `outcome_unknown` | The generation may have started; never repeat it; every generation is now blocked. |
| 5 | `accepted_unverified` | Higgsfield accepted without a checkable reply; every generation is now blocked. |
| 5 | `receipt_not_finalized` | Higgsfield answered; the receipt was not finalized; every generation is now blocked. |
| 6 | `request_not_found` | Higgsfield has no such request for this key's account (HTTP 404). |
| 7 | `daily_cap_reached` | The cap for this kind of output in the last 24 hours is reached; another is allowed from frees_at unless the cap is 0; only the user can change the cap. |
| 7 | `estimate_above_ceiling` | Higgsfield's price is above this skill's ceiling of 5.00 USD per generation. |
| 7 | `submit_refused` | Higgsfield refused the request before accepting it (HTTP 400 or 422): invalid settings, a refused prompt, or too many requests already running for this account; nothing was charged. |
| 7 | `replay_price_changed` | Higgsfield's price for this request is now above the agreed most; nothing was sent. |
| 8 | `network_error` | The network request failed; no retry was made. |
| 8 | `tls_failed` | The certificate check of the connection failed; no retry was made. |
| 8 | `deadline_exceeded` | The command ran out of time; no retry was made. |
| 8 | `higgsfield_unavailable` | Higgsfield sent a redirect or a server error; no retry was made. |
| 8 | `signin_unverified` | The key could not be checked with Higgsfield; nothing was saved. |
| 8 | `cancel_unknown` | The cancel may or may not have reached Higgsfield; it is never repeated; run status. |
| 9 | `download_refused` | The output address or its host is not allowed; it was not contacted. |
| 9 | `download_failed` | The download failed or ended early; nothing was kept. |
| 9 | `download_too_large` | The output is larger than this skill keeps; nothing was kept. |
| 9 | `unexpected_content` | The download is not the expected image or video; nothing was kept. |
| 9 | `no_outputs` | The completed request lists no output of this profile's kind. |
| 10 | `not_sent` | The generation request was not sent, so no generation was charged; the prompt had already gone to Higgsfield for the final price check. |
| 11 | `generation_blocked` | An unresolved generation blocks every generation; the user runs resolve in their own terminal. |

The only keys an error may add to `code` and `message`:

| Extra | Codes |
| --- | --- |
| `option`, `rule` | `bad_arguments` |
| `rule` | `key_format` |
| `variable` (the name only) | `unexpected_environment` |
| `option` | `acknowledgement_mismatch` |
| `max_usd`, `usd` | `max_below_estimate`, `replay_price_changed`, and `not_sent` with reason `price_above_max` |
| `max_usd`, `ceiling` | `max_above_ceiling` |
| `usd`, `ceiling` | `estimate_above_ceiling` |
| `max_usd` (the agreed amount) | `max_not_agreed` |
| `status` (a provider status) | `not_queued`, `not_completed` |
| `http_status`, `correlation_id` | `estimate_refused`, `key_rejected`, `insufficient_credits`, `model_unavailable`, `request_not_found`, `submit_refused`, `higgsfield_unavailable`, `cancel_too_late`, `outcome_unknown`, and `not_sent` with reason `estimate_refused` |
| `reason` | `store_unavailable`, `store_locked`, `store_failed`, `outputs_unavailable`, `not_attachable`, `not_sent` |
| `kind`, `used`, `cap`, `frees_at` (when another is allowed; null for a cap of 0) | `daily_cap_reached` |
| `receipts` (at most 10 IDs) | `duplicate`, `generation_blocked` |
| `receipt` | `outcome_unknown`, `accepted_unverified`, `receipt_not_finalized`, `not_sent`; and, when generate's final price check failed, `key_rejected`, `insufficient_credits`, `model_unavailable`, `higgsfield_unavailable`, `bad_response`, `network_error`, `tls_failed`, `deadline_exceeded` |
| `host` (a host name's shape only) | `download_refused`, `download_failed`, `unexpected_content`, and `tls_failed` from a download |
| `http_status` | `download_failed`, `signin_unverified` |
| `credential` (`key_id`, `key_secret` or `pair`), with a receipt also `receipt` and `receipt_state` | `credential_reflected` |
| `receipt`, `receipt_state` | `output_too_large` |
| `type` (a class name) | `internal_error` |

`reason` values: `store_unavailable` `platform`, `no_login_keychain`,
`tool_missing`, `tool_unsafe`, `timeout`, `failed`, `line_too_long`,
`no_session_bus`, `bus_unsafe`, `library_missing`, `no_secret_service`,
`no_default_collection` or `no_logon_session`; `store_locked` `keychain`,
`collection` or `item`; `store_failed` `failed`, `unchanged` or `removed`;
`outputs_unavailable` `count`, `size` or `unsafe`; `not_attachable`
`too_large`, `type` or `dimensions`; `not_sent` `price_above_max`,
`estimate_refused`, `review_not_consumed`, `stopped`, `deadline`,
`connect_failed` or `tls_failed`. `correlation_id` is Higgsfield's
`X-Correlation-ID`, only after the key check and only when it is 1 to 128 of
`A-Za-z0-9._:-`, else null. No error ever carries a key, a URL, a path, a
prompt or Higgsfield's `detail` text.

## Exit codes and failures

| Exit | Meaning | What to do |
| --- | --- | --- |
| 0 | Success. | Read `data`. |
| 1 | Higgsfield sent something unacceptable or refused to price these settings, the result did not fit, or the script failed. | Stop and report it; after `output_too_large` with a receipt, run `receipts`. |
| 2 | Refused locally. | Fix it only within the forms, or estimate again, as SKILL.md says. |
| 3 | A local file, the store, the lock or a precondition. | Each code has its own next step in SKILL.md; the user fixes the store and files in their own terminal ([setup.md](setup.md)). |
| 4 | Higgsfield refused the key or access, or a reply held the key. | Stop; for `credential_reflected` the user rotates the key. |
| 5 | A generation may have started. | Never repeat it; the user runs `resolve`. |
| 6 | No such request for this key. | Check that the receipt came from this skill's output. |
| 7 | A cap, the ceiling, a price above the agreed most at a replay, or Higgsfield's refusal before acceptance. | Stop and tell the user; nothing was charged. |
| 8 | Network, TLS, time or server error; no retry was made. | Try once more only if the user agrees; for `tls_failed`, stop. |
| 9 | The download cannot be kept. | Stop; `download_refused` names the host. |
| 10 | The generation request was not sent (the prompt had gone to the final price check). | Tell the user; a new generation needs a new estimate. |
| 11 | An unresolved generation blocks every generation. | Tell the user; offer `receipts`. |
| deadline exceeded | Branespace stopped the command after 120 seconds. | Tell the user; never repeat a generate; run `receipts`. |
| 127 or 126, stderr starts with `env:` | `/usr/bin/env` could not start `/usr/bin/python3`. | Tell the user: [setup.md](setup.md). |
| 1 or another code, stdout empty, stderr starts with `xcrun:` or `xcode-select:` | On macOS, `/usr/bin/python3` hands off to Xcode or the Command Line Tools, which are missing or not set up; the script never started. | Do not retry. Tell the user: [setup.md](setup.md). |
