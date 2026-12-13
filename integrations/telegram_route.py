"""Opt-in route for the existing TosBot poller. Never starts its own poller."""
import hashlib
import io
import json
import logging
import os
import re
import tempfile
from pathlib import Path
from .tosbot_client import WorkforceClient

log=logging.getLogger(__name__)
MAX_DOWNLOAD=20*1024*1024
MAX_OUTPUT=50*1024*1024
ID=re.compile(r"[a-f0-9]{32}")
COMMAND=re.compile(r"^/ai(?:\s+([\s\S]*))?$",re.IGNORECASE)
LABEL={"marketing":"Marketing","poster":"Graphic Designer","video":"Video Editor"}
HELP=(
    "AI Workforce — General Manager\n"
    "/ai marketing <brief> — caption\n"
    "Kirim satu foto dengan caption /ai poster <judul>\n"
    "Kirim satu foto/video dengan caption /ai video <brief>\n"
    "Kirim satu foto dengan caption /ai campaign <judul singkat>\n"
    "/ai jobs — 10 pekerjaan terakhir\n"
    "/ai status <ID atau latest> — status pekerjaan\n"
    "/ai result <ID atau latest> — unduh hasil\n"
    "/ai revise <ID> <brief baru> — pekerjaan revisi\n"
    "Output masih draft. Approval owner memakai kanal terpisah. "
    "Gaya poster/foto-video: [style:industrial], [style:light], [style:minimal] sebelum judul. "
    "Tidak ada publikasi otomatis. Album dan multi-klip belum didukung."
)

def media(msg):
    if msg.get("media_group_id"):
        raise ValueError("Kirim satu file, bukan album.")
    photos=msg.get("photo")
    if photos:
        if not isinstance(photos,list):
            raise ValueError("Foto tidak valid.")
        return photos[-1],"image/jpeg"
    video=msg.get("video")
    if video:
        if video.get("mime_type","video/mp4")!="video/mp4":
            raise ValueError("Gunakan MP4.")
        return video,"video/mp4"
    doc=msg.get("document")
    if doc and doc.get("mime_type") in ("image/jpeg","image/png","video/mp4"):
        return doc,doc["mime_type"]
    raise ValueError("Lampirkan satu foto JPEG/PNG atau video MP4.")

def upload_media(tg,client,msg,kind):
    item,mime=media(msg)
    if kind in ("poster","campaign") and not mime.startswith("image/"):
        raise ValueError("Poster/campaign memerlukan foto.")
    fid=item.get("file_id")
    size=item.get("file_size")
    if not isinstance(fid,str) or not fid or len(fid)>1024:
        raise ValueError("File Telegram tidak valid.")
    if isinstance(size,int) and not 0<size<=MAX_DOWNLOAD:
        raise ValueError("Batas file Telegram 20 MiB.")
    meta=tg.call("getFile",{"file_id":fid})
    path=meta.get("file_path")
    # Bot API default cloud file endpoint; no absolute path, query or traversal.
    if not isinstance(path,str) or len(path)>1024 or not re.fullmatch(r"[A-Za-z0-9_./-]+",path) or any(p in ("",".","..") for p in path.split("/")):
        raise ValueError("Path file tidak valid.")
    api=tg.api
    if not re.fullmatch(r"https://api\.telegram\.org/bot[0-9]+:[A-Za-z0-9_-]+/",api):
        raise ValueError("Telegram endpoint tidak didukung.")
    url=api.replace("/bot","/file/bot",1)+path
    with tempfile.TemporaryDirectory(prefix="wf-media-") as d:
        dest=Path(d)/"input"
        total=0
        with tg.client.stream("GET",url,follow_redirects=False,timeout=30) as response:
            response.raise_for_status()
            with dest.open("xb") as f:
                for chunk in response.iter_bytes(chunk_size=65536):
                    total+=len(chunk)
                    if total>MAX_DOWNLOAD:
                        raise ValueError("Batas file Telegram 20 MiB.")
                    f.write(chunk)
        if not total:
            raise ValueError("File kosong.")
        return client.upload(dest,mime)["id"]

def key_for(update,kind):
    uid=update.get("update_id")
    if type(uid) is not int or uid<0:
        raise ValueError("Update ID tidak valid.")
    return f"telegram:{uid}:{kind}"

def describe(job):
    return f"{LABEL.get(job['kind'],job['kind'])} | {job['status']}\nID: {job['id']}"

def deliver(tg,chat,client,jid):
    job=client.status(jid)
    if job["status"] not in ("review","approved","rejected"):
        tg.say(chat,describe(job)); return
    data=client.output(jid)
    if not data or len(data)>MAX_OUTPUT:
        raise ValueError("Output melebihi batas Telegram.")
    if hashlib.sha256(data).hexdigest()!=job["digest"]:
        raise ValueError("Integritas output gagal.")
    if job["kind"]=="marketing":
        tg.say(chat,describe(job)+"\n\n"+data.decode("utf-8")); return
    ext,mime=("png","image/png") if job["kind"]=="poster" else ("mp4","video/mp4")
    # sendDocument preserves exact bytes; do not use the existing PDF-only helper.
    response=tg.client.post(tg.api+"sendDocument",
        data={"chat_id":str(chat),"caption":describe(job)[:1000]},
        files={"document":(jid+"."+ext,io.BytesIO(data),mime)},follow_redirects=False,timeout=50)
    response.raise_for_status()
    if not response.json().get("ok"):
        raise RuntimeError("Telegram upload failed")

def route(update,tg,s,client=None):
    """Return True only for explicit /ai commands from the private owner.
    Non-Workforce updates continue through original TosBot handlers.
    No owner token is read or used here."""
    msg=update.get("message") or {}
    text=str(msg.get("text") or msg.get("caption") or "").strip()
    m=COMMAND.fullmatch(text)
    if not m:
        return False
    user=msg.get("from") or {}; chat=msg.get("chat") or {}
    owner=getattr(s,"owner_id",None)
    if type(owner) is not int or owner<=0 or chat.get("type")!="private" or chat.get("id")!=owner or user.get("id")!=owner or user.get("is_bot") or msg.get("sender_chat"):
        return False
    if os.getenv("WF_TOSBOT_ENABLED","0")!="1":
        return False
    args=(m.group(1) or "").strip()
    command,_,brief=args.partition(" ")
    command=command.lower(); brief=brief.strip()
    if not command or command=="help":
        tg.say(owner,HELP); return True
    try:
        if client is None:
            client=WorkforceClient(os.environ["WF_TOSBOT_TOKEN"],int(os.getenv("WF_PORT","8876")))
        if command=="jobs":
            jobs=client.jobs()[:10]
            tg.say(owner,"\n\n".join(describe(j) for j in jobs) or "Belum ada pekerjaan.")
        elif command in ("status","result"):
            if brief.lower()=="latest":
                jobs=client.jobs()
                if not jobs:
                    tg.say(owner,"Belum ada pekerjaan."); return True
                brief=jobs[0]["id"]
            if not ID.fullmatch(brief):
                raise ValueError("Gunakan ID pekerjaan lengkap.")
            if command=="status":
                tg.say(owner,describe(client.status(brief)))
            else:
                deliver(tg,owner,client,brief)
        elif command=="revise":
            jid,_,revision=brief.partition(" ")
            revision=revision.strip()
            if not ID.fullmatch(jid) or not 1<=len(revision)<=4000:
                raise ValueError("Gunakan /ai revise <ID> <brief baru>.")
            old=client.status(jid)
            if old["status"] not in ("review","approved","rejected","failed"):
                raise ValueError("Pekerjaan awal belum selesai.")
            job=client.submit(old["kind"],revision,key_for(update,"revise:"+jid),old["asset"])
            tg.say(owner,"Revisi terdaftar; hasil lama dipertahankan.\n"+describe(job))
        elif command in ("marketing","poster","video","campaign"):
            if not 1<=len(brief)<=4000:
                raise ValueError("Brief wajib diisi (maksimal 4000 karakter).")
            asset=None if command=="marketing" else upload_media(tg,client,msg,command)
            if command=="campaign":
                result=client.campaign(brief,key_for(update,command),asset)
                tg.say(owner,"Campaign terdaftar; pekerjaan berjalan bergantian.\n\n"+"\n\n".join(describe(j) for j in result["jobs"]))
            else:
                job=client.submit(command,brief,key_for(update,command),asset)
                tg.say(owner,"Tugas terdaftar.\n"+describe(job))
        else:
            tg.say(owner,HELP)
    except ValueError as exc:
        # Only local explicit input validation messages may be returned.
        # Do not expose provider URLs, tokens, filesystem paths or raw responses.
        log.info("workforce input rejected: %s",type(exc).__name__)
        tg.say(owner,"Permintaan tidak valid. Periksa ID, jenis file, ukuran dan brief. /ai help")
    except Exception as exc:
        log.warning("workforce route failed: %s",type(exc).__name__)
        tg.say(owner,"Workforce belum dapat mengonfirmasi tugas/hasil. Periksa /ai jobs sebelum mengirim ulang.")
    return True
