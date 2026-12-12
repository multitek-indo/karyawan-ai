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
