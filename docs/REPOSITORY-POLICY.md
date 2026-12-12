# Master repository policy

Canonical source: https://github.com/multitek-indo/karyawan-ai
Owner direction 12 Dec 2026: all AI Workforce development and operational work belongs in this repository.

Git contains source code, reproducible deployment/upgrade/QA/rollback scripts, sample configuration, role definitions, architecture, dependency/version inventory, runbooks, changelog and sanitized acceptance evidence. New work uses a feature branch/PR, exact commit verification, CI and target staging acceptance. Main is reviewed source; deployment is a separate explicit operation. Production release uses a versioned tag and recorded target SHA. Never force-push or overwrite local data.

Git must NOT contain tokens, passwords, cookies, OAuth credentials, browser profiles, raw customer uploads, private PDFs, production databases, unredacted logs or generated marketing assets unless specifically authorized and cleared. Repository is public. Keep runtime files private and back up independently. Other Multitek repositories remain their own source of truth; place Workforce-owned integration adapters and contracts here; separately review any necessary changes to upstream applications. No duplicate copies of their repositories.

Server commands should be short bootstrap/verification calls to reviewed scripts. Run root orchestration from a root-owned verified checkout/copy, never directly from a service-user-writable tree. Run app and tests as a dedicated non-root account. Never curl-pipe-shell. Avoid touching existing production services. Record evidence with date, application commit, tested environment, results, caveats and source of evidence. Never report a deployment or test that did not occur.
