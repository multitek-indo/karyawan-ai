import os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from workforce.api import app

class CampaignAPI(unittest.TestCase):
    def test_atomic_campaign_and_upload_retry(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"WF_DATA":d,"WF_OWNER_TOKEN":"o"*32,"WF_TOSBOT_TOKEN":"t"*32}):
            c=TestClient(app)
            auth={"Authorization":"Bearer "+"t"*32}
            headers={**auth,"Content-Type":"image/png"}
            a=c.post("/assets",headers=headers,content=b"synthetic")
            if a.status_code==507:
                self.fail("QA volume requires 5 GiB free")
            self.assertEqual(a.status_code,201)
            b=c.post("/assets",headers=headers,content=b"synthetic")
            self.assertEqual(a.json()["id"],b.json()["id"])
            payload={"brief":"PCB","key":"project","asset":a.json()["id"]}
            p=c.post("/campaigns",headers=auth,json=payload)
            self.assertEqual(p.status_code,200)
            q=c.post("/campaigns",headers=auth,json=payload)
            self.assertEqual(p.json(),q.json())
            self.assertEqual(len(c.get("/jobs",headers=auth).json()),3)
            self.assertEqual(c.post("/campaigns",headers=auth,json={**payload,"brief":"changed"}).status_code,409)
