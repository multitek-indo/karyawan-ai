import hashlib
import os
import secrets
import shutil
import uuid
from typing import Literal
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from .store import Conflict, EXTS, MAX_ASSET, get_store, hash_file

app=FastAPI(title="Multitek AI Workforce",version="0.2.0-alpha",docs_url=None,redoc_url=None,openapi_url=None)

def auth(authorization: str = Header(default="")):
    owner=os.getenv("WF_OWNER_TOKEN","")
    tos=os.getenv("WF_TOSBOT_TOKEN","")
    if min(len(owner),len(tos)) < 32 or owner == tos:
        raise HTTPException(503,"configure separate tokens")
    token=authorization.removeprefix("Bearer ") if authorization.startswith("Bearer ") else ""
    if secrets.compare_digest(token.encode(),owner.encode()):
        return "owner"
    if secrets.compare_digest(token.encode(),tos.encode()):
        return "tosbot"
    raise HTTPException(401,"unauthorized")

def owner_only(actor=Depends(auth)):
    if actor != "owner":
        raise HTTPException(403,"owner required")
    return actor

def call(fn,*args):
    try:
        return fn(*args)
    except Conflict as e:
        raise HTTPException(409,str(e))
    except ValueError as e:
        raise HTTPException(400,str(e))
    except KeyError:
        raise HTTPException(404,"not found")

class Job(BaseModel):
    kind: Literal["marketing","poster","video"]
    brief: str = Field(min_length=1,max_length=4000)
    key: str = Field(min_length=1,max_length=128)
    asset: str | None = None

class Campaign(BaseModel):
    brief: str = Field(min_length=1,max_length=4000)
    key: str = Field(min_length=1,max_length=100)
    asset: str

class Review(BaseModel):
    decision: Literal["approved","rejected"]
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")

@app.get("/healthz")
def health(actor=Depends(auth)):
    get_store()
    return {"ok":True,"publication_enabled":False}

@app.post("/assets",status_code=201)
async def upload(request:Request,actor=Depends(auth)):
    mime=request.headers.get("content-type","").split(";")[0].strip()
    if mime not in EXTS:
        raise HTTPException(415,"JPEG, PNG or MP4 only")
    s=get_store()
    if shutil.disk_usage(s.root).free < 5*1024**3:
        raise HTTPException(507,"storage reserve")
    aid=uuid.uuid4().hex
    p=s.root/"assets"/(aid+EXTS[mime])
    h=hashlib.sha256()
    size=0
    try:
        with p.open("xb") as f:
            async for chunk in request.stream():
                size+=len(chunk)
                if size > MAX_ASSET:
                    raise HTTPException(413,"asset exceeds 50 MiB")
                h.update(chunk)
                f.write(chunk)
        if not size:
            raise HTTPException(400,"empty asset")
        registered=call(s.register_upload,aid,mime,h.hexdigest(),size)
        if registered!=aid:
            p.unlink(missing_ok=True)
            aid=registered
    except BaseException:
        p.unlink(missing_ok=True)
        raise
    return {"id":aid,"sha256":h.hexdigest(),"size":size}

@app.post("/jobs")
def submit(job:Job,actor=Depends(auth)):
    return call(get_store().submit,job.kind,job.brief,job.key,job.asset,actor)

@app.post("/campaigns")
def campaign(body:Campaign,actor=Depends(auth)):
    return call(get_store().campaign,body.brief,body.key,body.asset,actor)

@app.get("/jobs")
def jobs(actor=Depends(auth)):
    return get_store().list()

@app.get("/jobs/{jid}")
def job(jid:str,actor=Depends(auth)):
    return call(get_store().get,jid)

@app.get("/jobs/{jid}/output")
def output(jid:str,actor=Depends(auth)):
    s=get_store()
    row=call(s.get,jid)
    if row["status"] not in ("review","approved","rejected") or not row["output"]:
        raise HTTPException(409,"not ready")
    p=s.root/"outputs"/row["output"]
    if not p.is_file() or hash_file(p)!=row["digest"]:
        raise HTTPException(409,"output integrity failure")
    return FileResponse(p,filename=p.name)

@app.post("/jobs/{jid}/review")
def review(jid:str,request:Review,actor=Depends(owner_only)):
    return call(get_store().review,jid,request.decision,request.digest)
