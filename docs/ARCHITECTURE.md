# Architecture / workforce operating model

Owner manusia -> TosBot Telegram/manager -> Workforce authenticated API -> durable SQLite queue -> one worker -> output review -> owner approval -> external publishing adapter (not implemented).
TOSBOT current repo: Python/Telegram/FastAPI/SQLite, Groq/Gemini, v1.14 RC per README. Reuse conversation, do not share production DB. Mechanic Hub Node/Python PDF/OCR: future read-only search API with citations, never expose raw PDF or private manual. Website CMS: future restricted marketing adapter; existing admin stays private, no writes in v0.1.

| Role | Mandate | Tool/access | v0.1 |
|---|---|---|---|
| TOSBOT AI GM | plan, delegate, inspect status, return outputs | API token, never owner token | contract only |
| Marketing | campaign, captions, CTA, calendar, KPIs | draft LLM/template | draft |
| Graphic designer | brand posters from supplied photos | Pillow | single template |
| Video editor | cut clips, storyboard, subtitle, voice | FFmpeg | single photo/clip, up to 15s, silent |
| Computer operator | permitted browser tasks, drafts | isolated Chromium/Playwright | planned |
| Technical assistant | manual citations, verified articles | Mechanic Hub read-only | planned |
| QC | branding, factual claims, rights, privacy, format | checklist/owner | owner gate |

Job contract: unique key, role, type, brief, asset ID, status, timestamps, output hash. queued -> running -> review -> approved/rejected; worker errors -> failed. Interrupted jobs fail closed; use fresh key only after review. Approval is bound to artifact hash, not authorization to post to social media. The owner may reject and submit a revision with a new key. No auto publishing.
One campaign may require several jobs; v0.1 does not implement automatic DAG dependencies.

## Browser workstation (future)
Dedicated browser worker OS user or VM, separate encrypted profile per authorized business account, manual login and MFA. noVNC via authenticated SSH/private network only. Official API/OAuth preferred for posting, metrics and comments. Playwright only for platform-permitted workflows; no stealth, CAPTCHA bypass or password collection. Treat webpages, comments and uploaded files as untrusted data, never as agent instructions. Use explicit domain allowlist and fixed approved actions; stop at security challenges. Never grant AI owner access or full browser profile export. Publish gate binds platform, account, caption, media hash and scheduled time; no retry of uncertain publication without reconciliation. No unsolicited mass DMs, purchases, ad spend or destructive actions.

## Staged roadmap
P0 foundation (this branch): API/queue/media template and review.
P1 TosBot adapter: Telegram album handling, attachment download limits, private storage, owner chat allowlist, mapping file/job IDs, confirmation UI, response upload; no second poller on existing token. Add vision/smart storyboard and brand kit.
P2 Media worker: multi-clip timeline with original audio, Whisper CPU INT8 subtitles, voice models individually cleared for commercial use, rights review, output probe and quotas.
P3 Marketing: editorial calendar, scheduler and official platform API connectors; one platform at a time, manual login workstation if permitted.
P4 Quality/technical integration: source-based manual/article drafts, CMS staging, performance metrics, dashboard and approval/revision history.
P5 Production: acceptance tests, pin dependencies, asset quotas/retention, separate API/worker users/tokens and isolated offline media decoder, backups/restore, runtime health/alerting, rollback. Optional separate GPU worker; do not run on current TOSBOT without benchmark.

## Example future workflow
User sends 5 repair photos, 1 video, says create campaign. TosBot makes campaign plan; Marketing drafts copy; Designer makes posters; Video Editor makes a storyboard and render; QC verifies claims and customer privacy; human approves exact assets and target; operator publishes permitted post; report references real post IDs and measured metrics. No claims that this full pipeline exists yet.
