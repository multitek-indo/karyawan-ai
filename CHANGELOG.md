# Changelog

## v0.3A QC export target acceptance
- WAL-aware private snapshot and artifact export passed at c5a173e. Human visual review pending.
- CI runner failed before tests on Microsoft apt HTTP 403. Use preinstalled media tools when available; otherwise use signed Ubuntu sources only. No server changes or runtime code changes.


## v0.3A QC export snapshot correction
- QC export failed on SQLite read under a read-only sandbox; preserve sandbox and read a private snapshot including existing WAL, with source stability and quick_check validation. Add three standalone snapshot tests in CI. Prior 48-test and HTTP acceptance unchanged; no runtime changes.


## v0.3A automated target acceptance
- 48/48 tests and isolated HTTP campaign PASS at 23930a8, GitHub CI success. Six existing services active. Add private read-only synthetic artifact QC export; no runtime code changes or production upgrade. Human visual review pending.


## v0.3A stream fixture correction
- Target be21f26: 47/48 tests succeeded; download fixture failed on Mock.__enter__ before exercising transport. CI failed too. Use MagicMock for stream context manager, assert exit and cleanup, keep 48-test gate. No runtime changes; isolated HTTP smoke pending.


## v0.3A Creative Studio candidate
- Offline brand layouts, full-photo containment, adaptive typography, photo-video branded still; explicit style presets and latest job lookup. Nine additional tests, alternative-port isolated smoke. No runtime deployment, no LLM activation or schema migration.


## v0.2 partial live Telegram acceptance
- Existing help, Workforce help/jobs, Marketing queue/status/result and photo poster submission confirmed by operator. Media render/delivery and campaign still pending; no production changes.


## v0.2 Telegram systemd/HTTP acceptance
- Operator activation at 3693d7f PASS: exact source validation, backup, controlled TosBot restart, manager HTTP authentication and owner separation, effective environment, existing services active. GitHub CI success.
- Live Telegram smoke pending; rollback not exercised. Documentation only, no runtime changes.


## v0.2 Telegram pilot preparation
- Permanent Workforce pilot 2d35ce3 passed target 39/39 and real HTTP campaign; both services active/enabled, original TosBot unchanged.
- Add explicit SHA-bound TosBot activation/rollback script, private manager-only configuration, live service identity checks and manual Telegram smoke runbook. Requires controlled TosBot restart; target execution pending.


## v0.2 permanent pilot preparation
- Installed TosBot candidate e4dee06 passed all extracted-handler acceptance checks, source and PID unchanged. Record evidence.
- Add first-install permanent local-only pilot units, installer, stop/disable rollback and runbook. No live TosBot edits or deployment executed. Target stage regression and pilot smoke pending.


## v0.2 extracted handler Path dependency fix
- Target 4c74d2a identified a missing pathlib.Path in the original extracted handler namespace. Supply explicit dependency; add global audit, regression fixture and pinned upstream handler CI check. 39 regression tests. No production source changes.


## v0.2 candidate checker correction
- Target candidate generation and identity gate PASS; disabled route simulation failed, exact exception not exposed by old harness.
- Mock upstream brain/briefing dependencies, compare original versus candidate existing routes, reject swallowed handler exceptions and emit bounded structural diagnostic. Add three end-to-end checker fixture tests (38 total). No live modifications.


## v0.2 legacy handler compatibility
- Use tosbot-agent upstream and history as reference; installed SHA differs from all 15 inspected default-branch bot.py revisions. Preserve installed source and existing authentication.
- Require unique sender/private OR rejection immediately before text-only gate; independently enforce strict chat ID, owner, bot and sender_chat checks. Add five tests and bounded structural diagnostics. Target QA pending.


## v0.2 integration AST hotfix
- Operator candidate QA stopped before generation because the exact source anchor did not match; installed source SHA matched, no runtime changes.
- Replace literal matching with strict structural private-owner gate check and AST-diff verification; reject unsupported or ambiguous handlers. Add five negative regression cases. New regression gate 30 tests; target candidate verification pending.


## v0.2 integration candidate QA
- Operator inventory completed: existing service active, source handler found, no adapter, loopback 8876 free, adequate memory and disk.
- Add SHA-bound isolated candidate generation and extracted handler compatibility checks with no production import/network/restart. Target execution pending.


## v0.2 inventory hotfix
- Disable systemd pager and truncation for unattended/read-only inventory; previous operator output stopped at interactive pager before source discovery. No runtime change.


## v0.2 target acceptance record
- Baseline e74f20c passed 25/25 and real campaign HTTP smoke on target; recorded evidence and read-only TosBot inventory script. Integration still pending.


## v0.2 staging QA fix
- Target regression at 328d6d6: 23/24 passed; campaign API test received HTTP 507 because test data volume had less than 5 GiB available. Historical target /tmp is tmpfs ~3.6 GiB; exact current test mount not measured.
- Unit test now simulates sufficient capacity and adds explicit below-reserve rejection test; application storage guard unchanged. Real smoke checks actual WF_DATA capacity and executes campaign, repeat/conflict, upload dedup and output review.
- Check each existing service individually. New gate 25 tests, no skips. Target revalidation pending.


## v0.2.0-alpha — General Manager candidate
- Atomic 3-role campaign and upload dedup, Telegram explicit command adapter, revision/result lookup, guarded TosBot candidate generator, mocked integration tests.
- Stage script accepts branch argument; no production activation. Target acceptance pending.


## v0.1.0-alpha — staging acceptance (2026-12-12)
- API, SQLite queue, role separation, marketing draft, poster, video, owner review, local TosBot client.
- Application baseline ebf1d9ec53f519b13904da0e870751ae6b981dc2: GitHub CI 10/10, target regression 10/10, target HTTP end-to-end PASS (user-provided logs).
- Added versioned staging bootstrap, smoke runner/client, dependency snapshot, acceptance record, repository policy and runbook. New scripts require their own validation.
- No production activation, social publishing, or Telegram handler modification.
