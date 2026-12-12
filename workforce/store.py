import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

KINDS = {"marketing": "marketing", "poster": "designer", "video": "video_editor"}
EXTS = {"image/jpeg": ".jpg", "image/png": ".png", "video/mp4": ".mp4"}
ID = re.compile(r"^[a-f0-9]{32}$")
MAX_ASSET = 50 * 1024 * 1024

class Conflict(ValueError):
    pass

class Store:
    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        for sub in ("assets", "outputs"):
            (self.root / sub).mkdir(mode=0o700, exist_ok=True)
        self.db = self.root / "workforce.sqlite"
        with self.connect() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY, mime TEXT NOT NULL, sha TEXT NOT NULL, size INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, idem TEXT UNIQUE NOT NULL,
                kind TEXT NOT NULL, role TEXT NOT NULL, brief TEXT NOT NULL, asset TEXT,
                status TEXT NOT NULL, output TEXT, digest TEXT, error TEXT, created REAL NOT NULL,
                updated REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY, job TEXT, actor TEXT NOT NULL,
                action TEXT NOT NULL, ts REAL NOT NULL);
            """)

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.db, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA busy_timeout=10000")
            with c:
                yield c
        finally:
            c.close()

    def log(self,c,job,actor,action):
        c.execute("INSERT INTO audit(job,actor,action,ts) VALUES(?,?,?,?)",(job,actor,action,time.time()))

    def asset(self, aid):
        if not ID.fullmatch(aid or ""):
            raise ValueError("invalid asset id")
        with self.connect() as c:
            row = c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone()
        if not row:
            raise ValueError("unknown asset")
        return dict(row)

    def asset_path(self, aid):
        row = self.asset(aid)
        return self.root / "assets" / (aid + EXTS[row["mime"]])

    def add_asset(self, aid, mime, digest, size):
        if not ID.fullmatch(aid) or mime not in EXTS or not 0 < size <= MAX_ASSET:
            raise ValueError("invalid asset")
        with self.connect() as c:
            c.execute("INSERT INTO assets VALUES(?,?,?,?)",(aid,mime,digest,size))
            self.log(c,None,"api","asset:"+aid)

    def register_upload(self, aid, mime, digest, size):
        """Deduplicate exact bytes and MIME while holding the write lock.
        Caller owns the new temporary file and removes it on reuse/failure."""
        if not ID.fullmatch(aid) or mime not in EXTS or not 0 < size <= MAX_ASSET:
            raise ValueError("invalid asset")
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            old=c.execute("SELECT * FROM assets WHERE sha=? AND mime=? AND size=? ORDER BY id LIMIT 1",
                          (digest,mime,size)).fetchone()
            if old:
                p=self.root/"assets"/(old["id"]+EXTS[mime])
                if not p.is_file() or hash_file(p)!=digest:
                    raise Conflict("existing asset integrity failure")
                return old["id"]
            c.execute("INSERT INTO assets VALUES(?,?,?,?)",(aid,mime,digest,size))
            self.log(c,None,"api","asset:"+aid)
            return aid

    def submit(self,kind,brief,key,asset=None,actor="tosbot"):
        if kind not in KINDS or not isinstance(brief,str) or not 1 <= len(brief.strip()) <= 4000:
            raise ValueError("invalid kind or brief")
        if not isinstance(key,str) or not 1 <= len(key) <= 128:
            raise ValueError("invalid idempotency key")
        if kind == "marketing":
            if asset is not None:
                raise ValueError("marketing does not read media")
        else:
            row = self.asset(asset)
            if kind == "poster" and not row["mime"].startswith("image/"):
                raise ValueError("poster needs image")
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            return self._submit_tx(c,kind,brief,key,asset,actor)

    def _submit_tx(self,c,kind,brief,key,asset,actor):
            old=c.execute("SELECT * FROM jobs WHERE idem=?",(key,)).fetchone()
            if old:
                if (old["kind"],old["brief"],old["asset"]) != (kind,brief,asset):
                    raise Conflict("idempotency key reused with different payload")
                return dict(old)
            jid=uuid.uuid4().hex
            now=time.time()
            c.execute("INSERT INTO jobs(id,idem,kind,role,brief,asset,status,created,updated) VALUES(?,?,?,?,?,?, 'queued',?,?)",
                      (jid,key,kind,KINDS[kind],brief,asset,now,now))
            self.log(c,jid,actor,"submit")
            return dict(c.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone())

    def campaign(self,brief,key,asset,actor="tosbot"):
        if not isinstance(brief,str) or not 1<=len(brief.strip())<=4000:
            raise ValueError("invalid brief")
        if not isinstance(key,str) or not 1<=len(key)<=100:
            raise ValueError("invalid project key")
        row=self.asset(asset)
        if not row["mime"].startswith("image/"):
            raise ValueError("campaign requires a photo")
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            jobs=[self._submit_tx(c,kind,brief,key+":"+kind,
                                 None if kind=="marketing" else asset,actor)
                  for kind in ("marketing","poster","video")]
        return {"project_key":key,"jobs":jobs}

    def get(self,jid):
        if not ID.fullmatch(jid or ""):
            raise ValueError("invalid job id")
        with self.connect() as c:
            row=c.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone()
        if not row:
            raise KeyError("unknown job")
        return dict(row)

    def list(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM jobs ORDER BY created DESC LIMIT 100")]

    def claim(self):
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
            if not row:
                return None
            c.execute("UPDATE jobs SET status='running',updated=? WHERE id=?",(time.time(),row["id"]))
            self.log(c,row["id"],"worker","claim")
            return dict(row)

    def recover(self):
        # Only call while holding the exclusive worker lock.
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            for row in c.execute("SELECT id FROM jobs WHERE status='running'").fetchall():
                c.execute("UPDATE jobs SET status='failed',error='interrupted; submit new key',updated=? WHERE id=?",(time.time(),row["id"]))
                self.log(c,row["id"],"worker","interrupted")

    def finish(self,jid,output=None,error=None):
        digest=None
        if output is not None:
            p=Path(output)
            if p.parent != self.root / "outputs" or p.stem != jid or not p.is_file():
                raise ValueError("invalid output")
            digest=hash_file(p)
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            result=c.execute("UPDATE jobs SET status=?,output=?,digest=?,error=?,updated=? WHERE id=? AND status='running'",
                ("failed" if error else "review",Path(output).name if output else None,digest,error,time.time(),jid))
            if result.rowcount != 1:
                raise Conflict("job not running")
            self.log(c,jid,"worker","failed" if error else "review")

    def review(self,jid,decision,digest):
        if decision not in ("approved","rejected"):
            raise ValueError("invalid decision")
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone()
            if not row:
                raise KeyError("unknown job")
            if row["status"] != "review" or not digest or digest != row["digest"]:
                raise Conflict("review state or digest mismatch")
            if hash_file(self.root/"outputs"/row["output"]) != digest:
                raise Conflict("output changed")
            c.execute("UPDATE jobs SET status=?,updated=? WHERE id=?",(decision,time.time(),jid))
            self.log(c,jid,"owner",decision)
        return self.get(jid)

def hash_file(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def get_store():
    return Store(os.environ.get("WF_DATA","~/.local/share/multitek-workforce"))
