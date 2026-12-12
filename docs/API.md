# API contract — v0.1 staging

All endpoints are local/private and require Authorization: Bearer token. Tokens >=32 characters, distinct; owner may do all, TosBot may submit/read/upload/download but not approve. All are shared internal roles; no multi-tenant isolation. Do not expose API publicly.
- GET /healthz, GET /jobs (last 100), GET /jobs/{id}
- POST /assets raw bytes Content-Type image/jpeg, image/png, video/mp4; limit 50 MiB; returns asset id and sha256. Type is asserted by uploader; decoder verifies on render. Untrusted media requires isolated worker before production.
- POST /jobs JSON kind marketing/poster/video, brief, key, optional asset. Same key + same payload returns same job; conflict on different payload.
- GET /jobs/{id}/output returns output file after review state.
- POST /jobs/{id}/review JSON decision approved/rejected, digest exact SHA256; owner token only.

Example (owner-controlled test asset):
    curl -fsS -H "Authorization: Bearer $WF_TOSBOT_TOKEN" -H 'Content-Type: image/png' --data-binary @photo.png http://127.0.0.1:8876/assets

Copy returned ID into payload:
    curl -fsS -H "Authorization: Bearer $WF_TOSBOT_TOKEN" -H 'Content-Type: application/json' -d '{"kind":"poster","brief":"Servis PCB industri","key":"poster-001","asset":"REPLACE_ASSET_ID"}' http://127.0.0.1:8876/jobs

Poll by returned ID. Download preview with owner token and inspect; approve exact digest:
    curl -fsS -H "Authorization: Bearer $WF_OWNER_TOKEN" -H 'Content-Type: application/json' -d '{"decision":"approved","digest":"REPLACE_SHA256"}' http://127.0.0.1:8876/jobs/REPLACE_JOB_ID/review

Future TOSBOT adapter: use existing authenticated owner-only Telegram routing. Download user files via Telegram API into temporary private dir; never forward bot token, filenames, customer metadata or documents to LLM. Send approved file bytes to /assets, then use returned ID. Generate stable idempotency key from Telegram update ID plus job kind. Poll asynchronously; reply with real job state and preview. Use separate owner approval path, not manager token. Current repo does not modify TosBot handlers and no social adapter is active.
