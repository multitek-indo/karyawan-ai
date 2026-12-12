# Permanent owner-only Workforce pilot (before Telegram activation)
This is a first-install pilot, not a general production release. The candidate handler passed separately, but no live TosBot code or configuration is changed here. Use reviewed GitHub SHA and rerun stage.sh (39 tests, no skips) on target before calling pilot-install.sh. Run as root from a root-owned clean detached checkout. The installer refuses existing paths, account, units or port conflicts; it creates dedicated account, root-owned code, independent private data and credentials, builds venv as staging account, installs two systemd units and runs the actual HTTP campaign smoke. It enables the units after the smoke and existing service checks pass. On failure it stops/disables units it created where possible, retains files for investigation, and is deliberately not a re-install/update script. No root pip install. No secrets printed or committed.
Commands:
    bash deployment/stage.sh EXPECTED_SHA feature/workforce-v0.2
    bash deployment/pilot-install.sh EXPECTED_SHA --install-pilot
API 127.0.0.1:8876, manager/owner tokens separate in root-only /etc/multitek-workforce/workforce.env. Worker has neither token and no external network, LLM disabled. Limits API 512M/0.5 CPU, worker 2G/2 CPU. Root-owned /opt/multitek-workforce, runtime /var/lib/multitek-workforce, fresh SQLite and three retained synthetic QA jobs. Do not use real customer data until approved; no aggregate quota, retention, hash-locked wheel supply-chain or full load/media sandbox acceptance. Keep local only. No Cloudflare routes or social publishing. Synthetic jobs are approved only within local QA.
Rollback before Telegram activation:
    bash deployment/pilot-stop.sh --stop-pilot
Stops and disables only matching reviewed units, preserves code/data/config/account. No automated data deletion. Restore/recovery, upgrades and live adapter rollout require separately reviewed procedures. Never print tokens or upload DB. Existing TosBot source and PID must be unchanged.

The frozen application and dependency tree is readable/executable by the dedicated service user, but not writable. Credentials and data are separate, mode 0600/0700. Installer verifies imports as service user before starting units.

## Target pilot accepted
See [operator acceptance](acceptance/2026-12-13-v0.2-pilot-pass.md). Do not repeat first-install. Next [Telegram owner-only pilot](TELEGRAM-PILOT.md).
