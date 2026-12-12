# Multitek AI Workforce v0.3A candidate

Fondasi karyawan AI untuk Multitek Indonesia. TOSBOT adalah AI General Manager; manusia tetap owner. Tidak mengubah tiga repo produksi. Pilot internal berjalan; bukan release produksi umum.

## General Manager v0.2 candidate
Atomic campaign delegation, duplicate upload protection, explicit owner-only Telegram commands, revision and result retrieval, candidate TosBot overlay generator. See [General Manager runbook](docs/GENERAL-MANAGER.md). Adapter terpasang pada pilot TOSBOT; API dan worker aktif. Core baseline e74f20c passed target 25/25 and real HTTP smoke; [acceptance evidence](docs/acceptance/2026-12-12-v0.2-pass.md). Live Telegram text and photo submission passed; media delivery and campaign acceptance remain pending. See [latest evidence](docs/acceptance/2026-12-13-v0.2-telegram-partial.md).

## Creative Studio v0.3A candidate
See [Creative Studio](docs/CREATIVE-STUDIO.md). Separate staging branch, not deployed.

## Implementasi
- SQLite WAL: antrean durable, idempotency key, audit, claim transaksional, review dan persetujuan owner.
- FastAPI loopback: dua token berbeda (TosBot submit/read; owner juga approve/reject), upload aset maksimal 50 MiB, download hasil terautentikasi.
- Worker tunggal: marketing draft via OpenAI-compatible gateway opsional (template jika tidak dikonfigurasi), poster 1080x1350 dari foto (Pillow), video portrait 720x1280 15 detik dari foto atau klip (FFmpeg), review manusia. Video awal tanpa audio; tidak mengklaim auto subtitle atau generative AI.
- Browser workstation, official publishing API, multi-attachment intake, campaign scheduling, multi-agent LLM planning: spesifikasi tahap berikutnya, bukan fitur aktif. Tidak ada auto-post dan tidak ada login otomatis.
- Pilot systemd terpasang dengan resource limit; deployment berikutnya memerlukan review dan rollback.

## Master repository & server acceptance

Seluruh perubahan AI Workforce wajib masuk Git terlebih dahulu. Server hanya menjalankan revision yang telah ditinjau. Tidak menyimpan token, profil login, database bisnis, media customer atau log mentah di Git (repo publik).

Baseline aplikasi `ebf1d9ec53f519b13904da0e870751ae6b981dc2` lulus CI 10/10, regression target 10/10 dan end-to-end target pada 12 Desember 2026. Bukti ringkas: [acceptance](docs/acceptance/2026-12-12-v0.1.md). Penambahan script operasional setelah baseline harus diuji kembali; bukan bukti production readiness.

- [START HERE — runbook server](docs/START-HERE.md)
- [Kebijakan Git dan release](docs/REPOSITORY-POLICY.md)
- [Changelog](CHANGELOG.md)
- `deployment/stage.sh`: bootstrap/reuse staging checkout, venv dan regression.
- `deployment/smoke.sh`: pengujian API/worker sementara dan synthetic media.
- `deployment/smoke_client.py`: acceptance HTTP.
- `requirements-target-20261212.txt`: snapshot versi dependency target yang lulus, bukan lock hash.

## Staging lokal
Ubuntu/Python >=3.11; install FFmpeg dan font DejaVu dari paket OS yang sudah ditinjau. Jangan gunakan user root untuk runtime.

    python3 -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python -m unittest discover -s tests -v
    umask 077
    export WF_DATA="$HOME/.local/share/multitek-workforce"
    export WF_OWNER_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
    export WF_TOSBOT_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
    .venv/bin/python -m uvicorn workforce.api:app --host 127.0.0.1 --port 8876

Di terminal lain dengan WF_DATA sama, jalankan:

    .venv/bin/python -m workforce.worker

Gunakan token dari environment yang aman. Jangan menempelkan token ke chat atau Git. Contoh job internal:

    curl -fsS -H "Authorization: Bearer $WF_TOSBOT_TOKEN" -H 'Content-Type: application/json' \
      -d '{"kind":"marketing","brief":"Promosi servis PCB mesin jahit","key":"demo-001"}' \
      http://127.0.0.1:8876/jobs

Lihat docs/API.md untuk unggah file, poster/video dan review. Default LLM off; marketing menghasilkan draft template secara transparan. Jika gateway diaktifkan, brief marketing dikirim ke penyedia model: hanya gunakan informasi yang memang boleh dikirim.

## Referensi
- [Arsitektur, SOP dan roadmap](docs/ARCHITECTURE.md)
- [Tools open-source dan lisensi](docs/TOOLS.md)
- [Kontrak integrasi TOSBOT](docs/API.md)
- [Staging, preflight, backup, rollback](docs/DEPLOY.md)

Kode original ini belum menetapkan lisensi distribusi; jangan menafsirkan lisensi upstream sebagai lisensi kode Multitek.
