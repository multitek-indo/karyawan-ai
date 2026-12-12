# Start here: server staging

Target Ubuntu 26.04.1 / Python 3.14.4 / FFmpeg 8.0.1, 10 vCPU, 7.2 GiB RAM. Baseline passed; see acceptance record. Current services remain untouched.

## Fresh staging or existing verified staging
1. Read deployment scripts in the reviewed PR and choose exact commit SHA. Use a root-owned checkout in a private directory, not the staging account checkout. Example (replace EXPECTED with reviewed commit):
    
    umask 077
    git clone --branch feature/workforce-v0.1 https://github.com/multitek-indo/karyawan-ai.git /root/workforce-qa
    git -C /root/workforce-qa checkout --detach EXPECTED
    test "$(git -C /root/workforce-qa rev-parse HEAD)" = EXPECTED

2. For fresh OS dependency install, first review output of:
    
    bash /root/workforce-qa/deployment/os-deps.sh plan

   Then run with argument install if no removal/upgrade proposed. Existing server already has dependencies.
3. Run:
    
    bash /root/workforce-qa/deployment/stage.sh EXPECTED
    bash /root/workforce-qa/deployment/smoke.sh EXPECTED

   Each invocation checks exact checkout and required prerequisites. Stage reuses the existing dedicated staging user only when home and ownership match. It refuses a dirty checkout or unexpected origin. Does not reset or delete data. On a failed dependency install inspect output before retrying. Stage installs the target snapshot into a new SHA-specific venv; previously tested venv remains unchanged. Smoke keeps synthetic output, stops only its own transient services and deletes temporary credentials.
4. Return sanitized PASS/FAIL summary and metrics. No tokens or raw customer data. New scripts have not yet been executed on target; earlier acceptance used equivalent inline scripts.

Production deployment is NOT authorized by this runbook. No permanent services or integration to Telegram. See DEPLOY.md for future release gates.
