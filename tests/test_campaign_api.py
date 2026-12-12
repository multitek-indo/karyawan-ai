import os
import shutil
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from workforce.api import app

GIB = 1024**3

class CampaignAPI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(os.environ, {
            "WF_DATA": self.tmp.name,
            "WF_OWNER_TOKEN": "o"*32,
            "WF_TOSBOT_TOKEN": "t"*32,
        })
        env.start()
        self.addCleanup(env.stop)
        self.c = TestClient(app)
        self.addCleanup(self.c.close)
        self.auth = {"Authorization": "Bearer "+"t"*32}
        self.headers = {**self.auth, "Content-Type": "image/png"}

    def test_atomic_campaign_and_upload_retry(self):
        # Isolate the simulated capacity from the host /tmp filesystem.
        # The real guard is exercised separately, and actual disk is checked in smoke.sh.
        with patch("workforce.api.shutil.disk_usage",
                   return_value=shutil._ntuple_diskusage(20*GIB, 10*GIB, 10*GIB)):
            a = self.c.post("/assets", headers=self.headers, content=b"synthetic")
            self.assertEqual(a.status_code, 201, a.text)
            b = self.c.post("/assets", headers=self.headers, content=b"synthetic")
            self.assertEqual(b.status_code, 201, b.text)
        self.assertEqual(a.json()["id"], b.json()["id"])
        payload = {"brief": "PCB", "key": "project", "asset": a.json()["id"]}
        p = self.c.post("/campaigns", headers=self.auth, json=payload)
        self.assertEqual(p.status_code, 200, p.text)
        q = self.c.post("/campaigns", headers=self.auth, json=payload)
        self.assertEqual(p.json(), q.json())
        self.assertEqual(len(self.c.get("/jobs", headers=self.auth).json()), 3)
        self.assertEqual(self.c.post("/campaigns", headers=self.auth,
                                     json={**payload, "brief": "changed"}).status_code, 409)

    def test_storage_reserve_blocks_upload(self):
        with patch("workforce.api.shutil.disk_usage",
                   return_value=shutil._ntuple_diskusage(10*GIB, 5*GIB+1, 5*GIB-1)):
            r = self.c.post("/assets", headers=self.headers, content=b"synthetic")
        self.assertEqual(r.status_code, 507)
        self.assertEqual(r.json()["detail"], "storage reserve")
        from pathlib import Path
        self.assertEqual(list((Path(self.tmp.name)/"assets").iterdir()), [])
        self.assertEqual(self.c.get("/jobs", headers=self.auth).json(), [])
