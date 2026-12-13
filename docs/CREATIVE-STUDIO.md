# Creative Studio v0.3A — offline brand renderer candidate

Base: v0.2 owner-only pilot. Keep deployed runtime unchanged until live v0.2 media acceptance and v0.3 staging pass. Stacked draft PR, no production migration.

## Implemented
- Three deterministic typography/color presets: industrial (default), light, minimal. Provisional brand name/site from existing app; not an official brand guideline or logo. No AI-generated images.
- Preserve full user photo (contain, EXIF orientation), adaptive headline typography, explicit rejection of overlong text. Poster PNG 1080x1350.
- Photo video uses a portrait branded still 1080x1920 rendered into 720x1280 H.264 MP4, silent 15 seconds. No animation/storyboard/audio. Existing MP4 clip processing remains unchanged and does not overlay the headline.
- Optional [style:light] prefix before headline; campaign Marketing removes this presentation directive. Explicit /ai status latest and /ai result latest resolve newest job, not most recent successful job; full ID remains safest for campaigns.
- Telegram stream/download and exact document delivery covered with synthetic mocks; no real Telegram calls during CI.

## Test candidate on target without touching live
Run as root from a verified root-owned checkout of feature/workforce-v0.3:
    bash deployment/stage.sh EXPECTED_SHA feature/workforce-v0.3
    bash deployment/smoke.sh EXPECTED_SHA 8877
Regression target 48 tests, no skips. Temporary loopback 8877, fresh synthetic data and credentials, temporary units only. Production API 8876 and six services must remain active. Staging uses one CPU worker, offline; avoid concurrent OCR/production heavy jobs. Synthetic artifacts retained under staging for visual QC.
Do not execute pilot-install or tosbot-live activation again. Upgrade and rollback of both runtime components must be prepared separately after acceptance. No schema changes.

## Example after future upgrade
Send one photo caption /ai poster [style:light] Servis PCB Mesin Jahit Industri. /ai status latest, /ai result latest. On current v0.2 these are NOT supported: use full job IDs and plain headlines.

## Next gates
Live v0.2 PNG/MP4 delivery, campaign and revision acceptance. Creative v0.3A target regression, alternate-port HTTP smoke and visual QC. Then controlled upgrade/rollback; v0.3B structured LLM planning with separate opt-in gateway and no media egress by default; later multi-clip timelines, subtitle, voice, notifications and safe publishing. LLM is off in this candidate, no claims of full AI creativity or automated social posting.

## Target QA hotfix
Operator run at be21f26 executed 48 tests, 47 successful and one error (7.116s, peak 185.9M, no swap). All six creative tests and document delivery/latest status mocks passed. Stream fixture failed before upload_media ran because ordinary Mock has no __enter__. GitHub CI for be21f26 also failed. Replace only the stream fixture with MagicMock, assert entry/exit, chunk iteration, upload and temporary-file cleanup. Runtime source unchanged. Keep gate at 48 tests. Alternate-port smoke did not run; rerun after CI success. No live deployment.

## Target automated acceptance PASS
See [acceptance](acceptance/2026-12-13-v0.3a-pass.md). Do not repeat 48-test regression or isolated campaign just to inspect its output. Run `bash deployment/creative-qc-export.sh` from a reviewed root-owned checkout of this documentation/QC revision; the script is intentionally bound to the accepted synthetic smoke directory and venv on this host. It verifies existing output hashes/format and produces a private contact sheet and exact file copies, no production modifications. Retrieve preview.png and video.mp4 using authorized SFTP/SSH; do not expose a public server or change data permissions. Human visual QC and live v0.2 media results remain open. This script itself requires target validation; no live upgrade yet.

## QC snapshot hotfix
Operator QC export at dce267a failed during first query (SQLite unable to open database file) under ProtectSystem=strict. Likely WAL/SHM read-only directory interaction; exact filesystem cause unconfirmed. Keep source protection; require stopped original smoke units, copy database and existing WAL to private temporary storage, rebuild SHM only on copy, verify source metadata before/after and quick_check, remove copy automatically. CI includes independent WAL and non-WAL snapshot regressions and missing-database rejection. Application 48-test acceptance unchanged; QC export target rerun required only. No production changes.

## QC artifact export target PASS
See [QC acceptance](acceptance/2026-12-13-v0.3a-qc-export-pass.md). Existing artifacts verified and exported, no new jobs, six services active. No further server rerun needed for this gate. Visual review still requires inspection of preview and video. CI runner dependency bootstrap failed on unrelated Microsoft apt HTTP 403 before tests; restrict fallback installation to signed Ubuntu sources. No application runtime changes. v0.3B remains a separate development stage.
