import os
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from workforce.api import app

class APITest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p=patch.dict(os.environ,{"WF_DATA":self.tmp.name,"WF_OWNER_TOKEN":"o"*32,"WF_TOSBOT_TOKEN":"t"*32})
        p.start(); self.addCleanup(p.stop)
        self.c=TestClient(app)
        self.t={"Authorization":"Bearer "+"t"*32}

    def test_auth_and_roles(self):
        self.assertEqual(self.c.get("/jobs").status_code,401)
        r=self.c.post("/jobs",headers=self.t,json={"kind":"marketing","brief":"PCB","key":"one"})
        self.assertEqual(r.status_code,200)
        jid=r.json()["id"]
        self.assertEqual(self.c.post("/jobs/"+jid+"/review",headers=self.t,json={"decision":"approved","digest":"a"*64}).status_code,403)
        self.assertEqual(self.c.get("/jobs/"+jid,headers=self.t).json()["status"],"queued")

    def test_upload_mime(self):
        self.assertEqual(self.c.post("/assets",headers={**self.t,"Content-Type":"text/plain"},content=b"x").status_code,415)
