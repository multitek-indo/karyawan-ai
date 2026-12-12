# Open-source shortlist (12 Dec 2026)
Prefer minimum dependencies. Free source does not mean free inference, storage, API quota or commercial model rights. Review upstream tags/license, security and transitive dependencies before pinning.

| Tool | Source | License / notes | Plan |
|---|---|---|---|
| FastAPI | https://github.com/fastapi/fastapi | MIT | v0.1 API |
| SQLite | https://github.com/sqlite/sqlite | public domain | v0.1 queue |
| Pillow | https://github.com/python-pillow/Pillow | HPND-style | v0.1 poster |
| FFmpeg | https://github.com/FFmpeg/FFmpeg | LGPL/GPL depends on build | v0.1 video |
| Playwright | https://github.com/microsoft/playwright | Apache-2.0 | fixed browser tasks later |
| noVNC | https://github.com/novnc/noVNC | MPL-2.0 | private workstation later |
| browser-use | https://github.com/browser-use/browser-use | MIT library; cloud/LLM may cost | optional, not installed |
| faster-whisper | https://github.com/SYSTRAN/faster-whisper | MIT; model rights separately | CPU INT8 small later |
| Piper | https://github.com/OHF-Voice/piper1-gpl | GPL-3.0-or-later; each voice license separately | optional, not installed |
| python-telegram-bot | https://github.com/python-telegram-bot/python-telegram-bot | LGPL-3.0 | reuse existing TosBot ingress after review |
| Postiz | https://github.com/gitroomhq/postiz-app | AGPL-3.0; social APIs may cost | evaluate on separate host; not required |
| Ollama | https://github.com/ollama/ollama | MIT engine, model license separate | remote/GPU worker only initially |

No need for Redis/Kubernetes or separate agent framework in initial single-server queue. No vendor cloud mandatory for media; marketing uses existing model gateway if configured (or clearly labeled template fallback). No automatic model download or installation scripts from upstream.
