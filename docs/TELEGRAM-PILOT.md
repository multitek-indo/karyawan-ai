# TOSBOT owner-only Telegram pilot
The permanent Workforce pilot passed at 2d35ce3 and installed-handler QA passed at e4dee06. Do not reinstall it. This release adds a separate operator-triggered activation/rollback script. Activation intentionally stops and starts only tosbot-ai.service; schedule a short maintenance window, ensure no pending business operation and that existing normal business backups are current. No other service restart, no database migration, no second poller. Requires exact installed bot SHA, matching pilot release/adapter files, no existing adapter/Workforce drop-in and a private root-owned Git checkout. Uses separate manager-only environment (owner token never given to TosBot). Backup includes exact original bot.py with metadata, generated candidate, new drop-in and private manager config; no full DB backup or restore. Backups are root-only, never upload to GitHub. Existing drop-ins remain untouched. The installer tests real local manager HTTP and refusal of approval as tosbot-ai user. It checks process health after restart, exact candidate and effective environment. If activation fails after changes start, attempts guarded rollback; inspect any rollback error and backup path rather than retrying blindly. A service active for 10 seconds does not prove Telegram delivery.
Activation: bash deployment/tosbot-live.sh activate EXPECTED_SHA --restart-tosbot
Rollback: bash deployment/tosbot-live.sh rollback BACKUP_DIRECTORY --restart-tosbot
Use the same reviewed checkout; rollback refuses changed source/adapter/config and retains backups, Workforce data and services. Do not use pilot-stop alone while Telegram adapter is enabled.
Live owner smoke (private existing Telegram chat; synthetic media only):
1. /ai help (expect Workforce help, not fallback).
2. /ai jobs (three synthetic pilot jobs; no business data).
3. /ai marketing Uji internal Multitek - jangan publikasikan (expect job ID).
4. /ai status ID then /ai result ID after review; expect DRAFT TEMPLATE, not an LLM response.
5. Send a non-sensitive synthetic photo with caption /ai campaign Uji internal Multitek; verify three IDs and retrieve results individually.
6. Existing /help or known read-only command, verify normal response; no finance writes.
If unexpected routing, errors or production impact: rollback and return sanitized symptom. Do not share token, raw logs or customer uploads. Live Telegram acceptance is separate; no public publishing or real customer uploads yet.

## Systemd / HTTP activation accepted
See [operator evidence](acceptance/2026-12-13-v0.2-telegram-activation-pass.md). Activation succeeded at 3693d7f; do not repeat it. The next step is the existing private-owner Telegram smoke. Do not print credentials. Keep the original root-owned activation checkout and local backup for rollback.

## Partial live acceptance
Text and Marketing result PASS; single-photo poster submission PASS. [Evidence](acceptance/2026-12-13-v0.2-telegram-partial.md). Continue result and campaign tests; no reactivation needed.
