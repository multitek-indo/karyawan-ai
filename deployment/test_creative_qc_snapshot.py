"""QC snapshot regression, independent of the 48 application tests."""
import hashlib
import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path

spec=importlib.util.spec_from_file_location("creative_qc_export",Path(__file__).with_name("creative-qc-export.py"))
qc=importlib.util.module_from_spec(spec)
spec.loader.exec_module(qc)

class SnapshotTest(unittest.TestCase):
    def check_snapshot(self,wal):
        with tempfile.TemporaryDirectory() as root:
            data=Path(root)/"source"
            data.mkdir()
            conn=sqlite3.connect(data/"workforce.sqlite")
            try:
                if wal:
                    conn.execute("PRAGMA journal_mode=WAL")
                    conn.execute("PRAGMA wal_autocheckpoint=0")
                conn.execute("CREATE TABLE jobs (idem TEXT, kind TEXT)")
                conn.executemany("INSERT INTO jobs VALUES (?,?)",[("smoke-campaign:"+kind,kind) for kind in ("marketing","poster","video")])
                conn.commit()
                if wal:
                    # Leave committed rows in WAL, including schema.
                    self.assertTrue((data/"workforce.sqlite-wal").stat().st_size>0)
                else:
                    conn.close()
                before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in data.iterdir()}
                rows=qc.snapshot_rows(data)
                self.assertEqual({r["kind"] for r in rows},{"marketing","poster","video"})
                self.assertEqual(before,{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in data.iterdir()})
            finally:
                conn.close()
    def test_wal(self):
        self.check_snapshot(True)
    def test_without_wal(self):
        self.check_snapshot(False)
    def test_missing_database(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(FileNotFoundError):
                qc.snapshot_rows(Path(root))
if __name__=="__main__":
    unittest.main()
