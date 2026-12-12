"""Exercise the exact candidate checker in CI, not just its syntax."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from integrations.prepare_tosbot_patch import candidate

ROOT=Path(__file__).resolve().parents[1]
SOURCE="""def process_update(update,tg,engine,s,terminal=None,group_assistant=None,bot_username='',db=None,trusted_routers=None,bot_user_id=0,business_bridge=None):
    from .intelligence import route
    if route(update,tg,s):
        return
    if 'callback_query' in update:
        _finance_callback(update,tg,engine,s)
        return
    msg=update.get('message') or {}
    if not msg:return
    user=msg.get('from') or {}
    chat=msg.get('chat') or {}
    chat_id=chat.get('id')
    user_id=user.get('id')
    text=str(msg.get('text') or '').strip()
    if chat.get('type') in {'group','supergroup'}:
        _process_group(update,tg,s)
        return
    from . import nextcloud_search
    if nextcloud_search.route(update,tg,s):
        return
    if user_id != s.owner_id or chat.get('type') != 'private':
        return
    if not text:
        return
    try:
        from .brain import dispatch
        reply,doc=dispatch(update,engine,text,s)
        _say_finance_aware(tg,chat_id,reply)
    except Exception:
        log.error('handler error')
        tg.say(chat_id,'error')
"""
class CandidateCheckerTest(unittest.TestCase):
    def run_checker(self,source):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            original=root/"original.py"; original.write_text(source)
            dest=root/"candidate"; dest.mkdir()
            bot=dest/"bot.py"; bot.write_text(candidate(source))
            package=dest/"workforce_adapter"; package.mkdir()
            for name in ("__init__.py","telegram_route.py","tosbot_client.py"):
                shutil.copyfile(ROOT/"integrations"/name,package/name)
            (dest/"manifest.json").write_text(json.dumps({
                "original_bot_sha256":hashlib.sha256(original.read_bytes()).hexdigest(),
                "candidate_bot_sha256":hashlib.sha256(bot.read_bytes()).hexdigest()}))
            return subprocess.run([sys.executable,"-I",str(ROOT/"deployment"/"check_tosbot_candidate.py"),str(original),str(dest)],capture_output=True,text=True,timeout=20)

    def test_checker_handles_brain_dispatch(self):
        r=self.run_checker(SOURCE)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertIn("EXTRACTED HANDLER COMPATIBILITY: PASS",r.stdout)

    def test_checker_handles_engine_dispatch(self):
        r=self.run_checker(SOURCE.replace("reply,doc=dispatch(update,engine,text,s)","reply,doc=engine.handle(text)"))
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)

    def test_checker_rejects_equivalent_suppressed_errors(self):
        r=self.run_checker(SOURCE.replace("reply,doc=dispatch(update,engine,text,s)","reply,doc=missing_helper(text)"))
        self.assertNotEqual(r.returncode,0)
        self.assertIn("exception=NameError identifier=missing_helper",r.stdout)
        self.assertNotIn("EXTRACTED HANDLER COMPATIBILITY: PASS",r.stdout)

    def test_checker_supplies_pathlib_global(self):
        # The installed handler's QA failed on a module-level Path reference.
        src="from pathlib import Path\n"+SOURCE.replace(
            "_say_finance_aware(tg,chat_id,reply)",
            "_say_finance_aware(tg,chat_id,reply)\n        if isinstance(doc,Path):\n            tg.file(chat_id,doc)")
        r=self.run_checker(src)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertIn("HANDLER GLOBAL AUDIT original: none unresolved",r.stdout)
        self.assertIn("EXTRACTED HANDLER COMPATIBILITY: PASS",r.stdout)
