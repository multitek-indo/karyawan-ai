"""Create a reviewable candidate patch, never edit live TosBot.
Usage: python -m integrations.prepare_tosbot_patch BOT_PY NEW_OUTPUT_DIR
Run as an unprivileged developer. The output is a candidate package overlay.
"""
import ast
import hashlib
import json
import shutil
import sys
from pathlib import Path

ANCHOR="    if not text:\n        tg.say(chat_id,'Untuk saat ini TosBot menerima pesan teks. Kirim /help untuk contoh.');return\n"
INSERT="    from .workforce_adapter.telegram_route import route as workforce_route\n    if workforce_route(update,tg,s):\n        return\n"
AUTH="    if (user_id!=s.owner_id or chat.get('type')!='private' or chat_id!=s.owner_id"
def candidate(text):
    if text.count(ANCHOR)!=1 or text.count(AUTH)!=1 or text.index(AUTH)>text.index(ANCHOR) or "workforce_adapter" in text:
        raise ValueError("Unsupported TosBot source or already patched; manual review required")
    out=text.replace(ANCHOR,INSERT+ANCHOR,1)
    ast.parse(out)
    return out

def main():
    if len(sys.argv)!=3:
        raise SystemExit(__doc__)
    src,dest=map(Path,sys.argv[1:])
    raw=src.read_bytes()
    patched=candidate(raw.decode("utf-8"))
    dest.mkdir(mode=0o700,parents=False,exist_ok=False)
    (dest/"bot.py").write_text(patched,encoding="utf-8")
    package=dest/"workforce_adapter"; package.mkdir()
    for name in ("__init__.py","telegram_route.py","tosbot_client.py"):
        shutil.copyfile(Path(__file__).with_name(name),package/name)
    manifest={"original_bot_sha256":hashlib.sha256(raw).hexdigest(),
              "candidate_bot_sha256":hashlib.sha256((dest/"bot.py").read_bytes()).hexdigest()}
    (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("CANDIDATE CREATED — no live files changed")
if __name__=="__main__":
    main()
