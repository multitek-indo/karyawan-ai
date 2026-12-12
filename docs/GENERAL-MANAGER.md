# v0.2.0-alpha — TOSBOT General Manager candidate

TosBot's existing single polling loop remains authoritative. The adapter is opt-in (WF_TOSBOT_ENABLED=1) and recognizes only explicit /ai commands in the verified private owner chat. Group and existing finance/service commands are not intercepted. No second getUpdates poller, no owner approval token and no auto publication. Feature disabled by default.

## Commands
- /ai marketing <brief>: enqueue caption draft (template if model off).
- One photo with caption /ai poster <headline>: enqueue single photo poster.
- One photo or MP4 with caption /ai video <brief>: enqueue basic silent rendering.
- One photo with caption /ai campaign <short headline>: atomically enqueue three jobs with common project key (marketing, poster, video). Same brief is reused; short text required for poster. Not an LLM planning engine.
- /ai jobs: recent 10 jobs.
- /ai status <full job ID>: check.
- /ai result <full job ID>: download hash-verified result.
- /ai revise <full job ID> <new brief>: submit new job using original asset, retain prior output.

Media downloaded by existing Telegram client from validated official file path; max 20 MiB per input, one file, no album. Output document preserves original bytes. Uploads deduplicate by exact bytes + MIME; idempotency uses Telegram update ID. A manually resent message receives a new update ID, so check jobs first after ambiguous failures. No automatic completion notifications, scheduling, AI vision, multi-clip, or natural language routing yet. Owner approval remains separate local API.

## Integration preparation
Source reviewed: tosbot-agent main src/tosbot_ai/bot.py process_update has private owner gate immediately before text-only rejection. Candidate inserts adapter after owner gate and before rejection. Other upstream versions may differ. Do not patch live system in this release. From Workforce checkout as unprivileged user:
    python -m integrations.prepare_tosbot_patch /path/to/staging/tosbot_ai/bot.py /path/to/new-candidate
Inspect manifest, diff and full TosBot regression in isolated checkout with package overlay. Adapter uses only manager token. Runtime settings supplied separately, not in Git. Never set Telegram credentials in test or run two pollers on same token. Before live deployment: verify installed bot SHA, backup and rollback, isolate outbound file decoder, real target regression with mocked Telegram transport, then explicit owner-approved live smoke with a harmless sample. No production installation or restart has been performed.

## API
POST /campaigns {brief,key,asset} atomically creates three jobs. Existing /jobs endpoints unchanged. Exact upload dedup is transactional; interrupted upload can leave an orphan file, retention/quotas still pending. No automatic retry of failed jobs. Project key encoded in job idempotency keys; no dedicated project status table yet.

## Target QA correction
See [initial target failed gate](acceptance/2026-12-13-v0.2-initial.md). Re-run stage (25 tests, no skips) and smoke (real filesystem reserve, duplicate asset, campaign retry/conflict, three outputs, owner review). Do not lower runtime reserve or disable PrivateTmp to make unit tests pass.

## Target acceptance and integration inventory
Application baseline e74f20c passed target 25/25 and live HTTP campaign smoke; see [PASS record](acceptance/2026-12-12-v0.2-pass.md). Next: run deployment/tosbot-inventory.sh (read-only, no credentials or environment values) to locate actual installed bot source and runtime before constructing the isolated candidate. No live patch yet.

## Installed handler candidate QA
Run deployment/tosbot-candidate-qa.sh with reviewed Workforce commit and the operator-observed installed bot SHA256. It verifies the live source, copies only bot.py and Workforce adapter into private staging, constructs a candidate with the existing guarded generator, then executes only extracted process_update in a mock namespace under an unprivileged network-isolated transient service. No real Telegram, production imports, credentials, data writes, service changes or restarts. It checks disabled behavior, owner-only route, existing text routing, group/callback and media caption dispatch. It does not prove full TosBot regression or runtime integration. If the installed handler differs from expected anchors or tests fail, stop. Use the resulting sanitized runtime mapping to design a reversible deployment. Never upload copied proprietary source or candidate runtime files to the public repository.

## AST candidate compatibility hotfix
Installed source SHA verified but original exact-text anchor rejected the handler. This does not establish which literal or structural condition differed. Generator now identifies a unique top-level private-owner rejection gate in process_update using AST predicates, preserves original source text and verifies that only two adapter statements are inserted. Missing, ambiguous, AND-joined or non-returning gates fail closed with sanitized structural diagnostics. Extracted handler compatibility tests still required on the installed candidate. No deployment. Regression gate: 30 tests.

## Upstream reference and legacy handler compatibility
Canonical upstream: https://github.com/multitek-indo/tosbot-agent (read-only reference). Reviewed main at bb60b4c553b371ba5909074ce72ed3beb3178120 and 15 default-branch bot.py historical revisions; no UTF-8 source SHA256 matched the operator's installed file. Do not replace installed source with upstream main. Operator AST diagnostics show sender-owner and private chat predicates, no exact match for third predicate; unknown actual condition preserved. Candidate may accept a unique two-predicate top-level OR rejection gate only immediately followed by the text-only rejection; independent adapter still requires sender ID AND chat ID equal owner, private chat, non-bot and no sender_chat. Original handler AST must remain identical apart from the insertion. Negative tests for missing adjacent anchor and wrong chat ID; target extracted-handler test remains required. Diagnostic reports local import names without source literals if installed handlers differ. No production change. Regression gate 35 tests.

## Candidate checker correction
Operator target at 5fad5ee: original hash, candidate creation, manifest/syntax and independent adapter identity gate PASS; extracted handler test failed on disabled route. Exact caught exception was hidden by existing handler; no evidence of live runtime error. Previous test assumed Engine.handle and did not mock brain.dispatch. New checker uses a typed fake Engine, explicit brain and briefing mocks, compares original and candidate observable behavior and rejects any caught exception in exercised handler frames. Diagnostic emits exception type/line/identifier only; no exception messages or secrets. Three subprocess regression tests exercise real checker for brain/engine dispatch and suppressed errors. Target rerun required; no production changes.

## Extracted handler standard-library dependency fix
Operator target at 4c74d2a: generator, manifest and independent identity gate PASS. Differential check failed in **original** handler at line 360: NameError Path. The extracted function did not inherit module-level imports; not evidence of production failure. Explicitly supply pathlib.Path and known upstream business-answer mock, add global-name audit (advisory, not auto-mocking) and regression fixture. CI also checks the actual upstream handler at pinned commit bb60b4c553b371ba5909074ce72ed3beb3178120, without importing or executing upstream runtime. Gate 39 tests; installed-source QA still required since upstream hash differs. No production edits or restart.

## Installed candidate accepted
See [operator acceptance record](acceptance/2026-12-13-v0.2-candidate-pass.md). Next step is [permanent owner-only Workforce pilot](PILOT.md), without modifying or restarting TosBot. Actual Telegram activation still pending; use a separately reviewed backup and rollback workflow.

## Permanent Workforce pilot accepted
Permanent pilot 2d35ce3 passed target regression 39/39 and real HTTP campaign, both services active/enabled. See [evidence](acceptance/2026-12-13-v0.2-pilot-pass.md). Next [Telegram activation and guarded rollback](TELEGRAM-PILOT.md). Actual Telegram still pending.

## Adapter activation accepted
TosBot activation at 3693d7f passed systemd/HTTP checks, with all existing services active. See [evidence](acceptance/2026-12-13-v0.2-telegram-activation-pass.md). Live Telegram command and media acceptance remains pending.

## Live Telegram partial acceptance
Text commands and Marketing result passed; single-photo poster submission confirmed. [Evidence](acceptance/2026-12-13-v0.2-telegram-partial.md). Media result delivery, live campaign and revision acceptance remain open. Development may continue on separate v0.3 candidate branch; do not upgrade this pilot without finishing gates.
