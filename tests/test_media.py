import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from workforce.worker import marketing, poster, video, FONT

class MediaTest(unittest.TestCase):
    def test_template(self):
        with patch.dict(os.environ,{"WF_LLM_ENABLED":"0"}):
            self.assertIn("DRAFT TEMPLATE",marketing("PCB"))

    @unittest.skipUnless(Path(FONT).is_file(),"DejaVu font required")
    def test_poster(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"in.png"; out=Path(d)/"out.png"
            Image.new("RGB",(320,240),"red").save(src)
            poster(src,"Servis PCB",out)
            with Image.open(out) as im:
                self.assertEqual(im.size,(1080,1350))

    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg required")
    def test_video(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"in.png"; out=Path(d)/"out.mp4"
            Image.new("RGB",(320,240),"red").save(src)
            video(src,"image/png",out)
            self.assertGreater(out.stat().st_size,1000)
