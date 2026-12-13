import hashlib
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock,Mock,patch
from PIL import Image
from workforce.creative import parse_brief,render,STYLES
from workforce.worker import marketing,video
from integrations.telegram_route import route,upload_media,deliver

class CreativeTest(unittest.TestCase):
    def test_presets(self):
        for name in STYLES:
            self.assertEqual(parse_brief(f"[style:{name}] Servis PCB"),(name,"Servis PCB"))
        self.assertEqual(parse_brief("Servis PCB"),("industrial","Servis PCB"))

    def test_bad_preset(self):
        for brief in ("[style:bad] PCB","[style:light]","[style:light PCB"):
            with self.assertRaises(ValueError):parse_brief(brief)

    def test_photo_containment_and_distinct_presets(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"photo.png"; out=Path(d)/"poster.png"
            im=Image.new("RGB",(200,600),"#ff0000")
            im.paste("#00ff00",(0,0,200,60));im.paste("#0000ff",(0,540,200,600));im.save(src)
            backgrounds=set()
            for name in STYLES:
                render(src,f"[style:{name}] Servis PCB Mesin Jahit Industri",out)
                with Image.open(out) as poster:
                    self.assertEqual(poster.size,(1080,1350))
                    backgrounds.add(poster.getpixel((0,0)))
                    self.assertEqual(poster.getpixel((540,185)),(0,255,0))
                    self.assertEqual(poster.getpixel((540,855)),(0,0,255))
            self.assertEqual(len(backgrounds),3)

    def test_long_headline_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"photo.png"; Image.new("RGB",(40,40)).save(src)
            with self.assertRaises(ValueError):
                render(src,"W"*200,Path(d)/"poster.png")

    def test_branded_photo_video(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"photo.png"; out=Path(d)/"result.mp4"
            Image.new("RGB",(320,240),"red").save(src)
            video(src,"image/png",out,"[style:light] Servis PCB")
            self.assertGreater(out.stat().st_size,1000)

    def test_marketing_removes_style_metadata(self):
        with patch.dict(os.environ,{"WF_LLM_ENABLED":"0"}):
            result=marketing("[style:light] Servis PCB")
        self.assertIn("Brief: Servis PCB",result)
        self.assertNotIn("[style:",result)

class TransportTest(unittest.TestCase):
    def test_latest_status(self):
        tg=Mock(); client=Mock(); owner=SimpleNamespace(owner_id=123)
        job={"id":"a"*32,"kind":"poster","status":"review"}
        client.jobs.return_value=[job];client.status.return_value=job
        update={"update_id":1,"message":{"text":"/ai status latest","from":{"id":123},"chat":{"id":123,"type":"private"}}}
        with patch.dict(os.environ,{"WF_TOSBOT_ENABLED":"1"}):
            self.assertTrue(route(update,tg,owner,client))
        client.status.assert_called_once_with(job["id"])

    def test_real_upload_adapter_stream_mock(self):
        tg=Mock();tg.api="https://api.telegram.org/bot123:fake_token/"
        tg.call.return_value={"file_path":"photos/file_1.jpg"}
        stream=MagicMock()
        tg.client.stream.return_value=stream
        response=stream.__enter__.return_value
        response.iter_bytes.return_value=[b"one",b"two"]
        client=Mock()
        uploaded=[]
        def upload(path,mime):
            uploaded.append(path)
            self.assertEqual(path.read_bytes(),b"onetwo")
            self.assertEqual(mime,"image/jpeg")
            return {"id":"a"*32}
        client.upload.side_effect=upload
        self.assertEqual(upload_media(tg,client,{"photo":[{"file_id":"f","file_size":6}]},"poster"),"a"*32)
        tg.client.stream.assert_called_once_with("GET","https://api.telegram.org/file/bot123:fake_token/photos/file_1.jpg",follow_redirects=False,timeout=30)
        stream.__enter__.assert_called_once_with()
        stream.__exit__.assert_called_once_with(None,None,None)
        response.raise_for_status.assert_called_once_with()
        response.iter_bytes.assert_called_once_with(chunk_size=65536)
        client.upload.assert_called_once()
        self.assertEqual(len(uploaded),1)
        self.assertFalse(uploaded[0].exists(), "temporary media must be cleaned up")

    def test_document_delivery_preserves_bytes(self):
        for kind,mime,suffix in (("poster","image/png","png"),("video","video/mp4","mp4")):
            tg=Mock();tg.api="https://api.telegram.org/bot123:fake_token/"
            tg.client.post.return_value.json.return_value={"ok":True}
            client=Mock();data=b"synthetic result"
            job={"id":"a"*32,"kind":kind,"status":"review","digest":hashlib.sha256(data).hexdigest()}
            client.status.return_value=job;client.output.return_value=data
            deliver(tg,123,client,job["id"])
            args=tg.client.post.call_args
            self.assertEqual(args.args[0],tg.api+"sendDocument")
            name,body,actual=args.kwargs["files"]["document"]
            self.assertEqual((name,body.read(),actual),(job["id"]+"."+suffix,data,mime))
            self.assertFalse(args.kwargs["follow_redirects"])
