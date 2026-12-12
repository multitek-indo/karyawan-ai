import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from workforce.store import Store,Conflict,hash_file
from integrations.telegram_route import route
from integrations.prepare_tosbot_patch import candidate

class ManagerTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.s=Store(self.tmp.name)
        self.a="a"*32
        self.s.add_asset(self.a,"image/png","f"*64,1)

    def test_campaign_atomic_and_idempotent(self):
        a=self.s.campaign("PCB","project",self.a)
        b=self.s.campaign("PCB","project",self.a)
        self.assertEqual([j["id"] for j in a["jobs"]],[j["id"] for j in b["jobs"]])
        self.assertEqual({j["kind"] for j in a["jobs"]},{"poster","video","marketing"})
        with self.assertRaises(Conflict):
            self.s.campaign("different","project",self.a)
        self.assertEqual(len(self.s.list()),3)

    def test_campaign_rolls_back_partial(self):
        self.s.submit("poster","different","key:poster",self.a)
        with self.assertRaises(Conflict):
            self.s.campaign("PCB","key",self.a)
        self.assertEqual(len(self.s.list()),1)

    def test_upload_dedup(self):
        aid="b"*32; p=self.s.root/"assets"/(aid+".png")
        p.write_bytes(b"test")
        digest=hash_file(p)
        self.assertEqual(self.s.register_upload(aid,"image/png",digest,4),aid)
        self.assertEqual(self.s.register_upload("c"*32,"image/png",digest,4),aid)

    def test_campaign_invalid_media(self):
        self.s.add_asset("b"*32,"video/mp4","f"*64,1)
        with self.assertRaises(ValueError):
            self.s.campaign("PCB","project","b"*32)
        self.assertEqual(self.s.list(),[])

class TelegramTest(unittest.TestCase):
    def setUp(self):
        self.tg=Mock(); self.client=Mock(); self.s=SimpleNamespace(owner_id=123)
        self.client.submit.return_value={"id":"a"*32,"kind":"marketing","status":"queued"}
        p=patch.dict(os.environ,{"WF_TOSBOT_ENABLED":"1"})
        p.start();self.addCleanup(p.stop)

    def update(self,text="/ai marketing PCB",uid=123,chat_type="private",caption=False):
        msg={"from":{"id":uid},"chat":{"id":123,"type":chat_type},"message_id":9}
        msg["caption" if caption else "text"]=text
        return {"update_id":42,"message":msg}

    def test_non_workforce_unchanged(self):
        self.assertFalse(route(self.update("buat invoice"),self.tg,self.s,self.client))
        self.client.submit.assert_not_called()

    def test_unauthorized(self):
        self.assertFalse(route(self.update(uid=456),self.tg,self.s,self.client))
        self.assertFalse(route(self.update(chat_type="group"),self.tg,self.s,self.client))
        self.client.submit.assert_not_called()

    def test_disabled(self):
        with patch.dict(os.environ,{"WF_TOSBOT_ENABLED":"0"}):
            self.assertFalse(route(self.update(),self.tg,self.s,self.client))
        self.client.submit.assert_not_called()

    def test_marketing(self):
        self.assertTrue(route(self.update(),self.tg,self.s,self.client))
        self.client.submit.assert_called_once_with("marketing","PCB","telegram:42:marketing",None)

    def test_photo_campaign(self):
        update=self.update("/ai campaign Servis PCB",caption=True)
        with patch("integrations.telegram_route.upload_media",return_value="b"*32):
            self.client.campaign.return_value={"jobs":[{"id":"a"*32,"kind":"poster","status":"queued"}]}
            self.assertTrue(route(update,self.tg,self.s,self.client))
        self.client.campaign.assert_called_once_with("Servis PCB","telegram:42:campaign","b"*32)

    def test_revision(self):
        self.client.status.return_value={"kind":"poster","asset":"b"*32,"status":"review"}
        route(self.update("/ai revise "+"a"*32+" New"),self.tg,self.s,self.client)
        self.client.submit.assert_called_once_with("poster","New","telegram:42:revise:"+"a"*32,"b"*32)

    def test_no_approval_route(self):
        route(self.update("/ai approve "+"a"*32),self.tg,self.s,self.client)
        self.client.assert_not_called()

    def test_output_hash(self):
        self.client.status.return_value={"id":"a"*32,"kind":"marketing","status":"review","digest":"0"*64}
        self.client.output.return_value=b"modified"
        route(self.update("/ai result "+"a"*32),self.tg,self.s,self.client)
        self.assertNotIn("modified",self.tg.say.call_args.args[1])

    def test_patch_anchor(self):
        source="""def process_update(update,tg,s):
    if (chat_id != s.owner_id or
        chat.get('type') != 'private' or user_id != s.owner_id
        or user.get('is_bot')):
        return
    if not text:
        tg.say(chat_id, "Different installed message")
        return
"""
        result=candidate(source)
        self.assertIn("workforce_route(update,tg,s)",result)
        self.assertIn('Different installed message',result)
        self.assertEqual(result.replace("    from .workforce_adapter.telegram_route import route as workforce_route\n    if workforce_route(update,tg,s):\n        return\n",""),source)

    def test_patch_reject_missing_gate(self):
        with self.assertRaises(ValueError):
            candidate("def process_update(update,tg,s):\n    pass\n")

    def test_patch_reject_incomplete_gate(self):
        with self.assertRaises(ValueError):
            candidate("def process_update(update,tg,s):\n    if user_id != s.owner_id:\n        return\n")

    def test_patch_reject_ambiguous_gate(self):
        gate="    if user_id != s.owner_id or chat.get('type') != 'private' or chat_id != s.owner_id:\n        return\n"
        with self.assertRaises(ValueError):
            candidate("def process_update(update,tg,s):\n"+gate+gate)

    def test_patch_reject_non_rejecting_gate(self):
        with self.assertRaises(ValueError):
            candidate("def process_update(update,tg,s):\n    if user_id != s.owner_id or chat.get('type') != 'private' or chat_id != s.owner_id:\n        pass\n")

    def test_patch_reject_and_gate(self):
        with self.assertRaises(ValueError):
            candidate("def process_update(update,tg,s):\n    if user_id != s.owner_id and chat.get('type') != 'private' and chat_id != s.owner_id:\n        return\n")

    def test_patch_legacy_two_predicate_gate(self):
        src="""def process_update(update,tg,s):
    if user_id != s.owner_id or chat.get('type') != 'private':
        return
    if not text:
        return
"""
        self.assertIn("workforce_route(update,tg,s)",candidate(src))

    def test_patch_reject_intervening_guard(self):
        src="""def process_update(update,tg,s):
    if user_id != s.owner_id or chat.get('type') != 'private':
        return
    if blocked:
        return
    if not text:
        return
"""
        with self.assertRaises(ValueError):
            candidate(src)

    def test_patch_reject_no_text_gate(self):
        src="""def process_update(update,tg,s):
    if user_id != s.owner_id or chat.get('type') != 'private':
        return
    do_other_work()
"""
        with self.assertRaises(ValueError):
            candidate(src)

    def test_adapter_reject_wrong_chat_id(self):
        update=self.update()
        update["message"]["chat"]["id"]=999
        self.assertFalse(route(update,self.tg,self.s,self.client))
        self.client.submit.assert_not_called()

    def test_adapter_reject_bot_or_sender_chat(self):
        for field,value in (("sender_chat",{"id":123}),("from",{"id":123,"is_bot":True})):
            update=self.update()
            update["message"][field]=value
            self.assertFalse(route(update,self.tg,self.s,self.client))
        self.client.submit.assert_not_called()
