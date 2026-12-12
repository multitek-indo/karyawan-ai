import tempfile
import unittest
from pathlib import Path
from workforce.store import Store, Conflict

class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.s=Store(self.tmp.name)

    def test_idempotent(self):
        j=self.s.submit("marketing","PCB","key")
        self.assertEqual(j["id"],self.s.submit("marketing","PCB","key")["id"])
        with self.assertRaises(Conflict):
            self.s.submit("marketing","different","key")

    def test_claim_review_digest(self):
        j=self.s.submit("marketing","PCB","key")
        self.assertEqual(self.s.claim()["id"],j["id"])
        self.assertIsNone(self.s.claim())
        out=self.s.root/"outputs"/(j["id"]+".txt")
        out.write_text("draft")
        self.s.finish(j["id"],output=out)
        row=self.s.get(j["id"])
        self.assertEqual(row["status"],"review")
        with self.assertRaises(Conflict):
            self.s.review(j["id"],"approved","bad")
        self.assertEqual(self.s.review(j["id"],"approved",row["digest"])["status"],"approved")
        with self.assertRaises(Conflict):
            self.s.review(j["id"],"approved",row["digest"])

    def test_recovery(self):
        j=self.s.submit("marketing","PCB","key")
        self.s.claim()
        self.s.recover()
        self.assertEqual(self.s.get(j["id"])["status"],"failed")

    def test_invalid_assets(self):
        with self.assertRaises(ValueError):
            self.s.submit("poster","PCB","key","../secret")
        with self.assertRaises(ValueError):
            self.s.submit("publish","PCB","key")

    def test_tamper(self):
        j=self.s.submit("marketing","PCB","key")
        self.s.claim()
        out=self.s.root/"outputs"/(j["id"]+".txt")
        out.write_text("draft")
        self.s.finish(j["id"],output=out)
        digest=self.s.get(j["id"])["digest"]
        out.write_text("changed")
        with self.assertRaises(Conflict):
            self.s.review(j["id"],"approved",digest)

if __name__=="__main__":
    unittest.main()
