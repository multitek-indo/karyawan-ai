import fcntl
import json
import os
import shutil
import subprocess
import time
import urllib.request
from PIL import Image, ImageDraw, ImageFont, ImageOps
from .store import get_store, hash_file

Image.MAX_IMAGE_PIXELS=24_000_000
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def available():
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1])*1024
    return 0

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def marketing(brief):
    if os.getenv("WF_LLM_ENABLED","0") != "1":
        return "DRAFT TEMPLATE — belum ditulis model AI\n\nBrief: "+brief+"\n\nCTA: Hubungi Multitek Indonesia untuk konsultasi.\nVerifikasi klaim, harga, foto dan kontak sebelum publikasi.\n"
    url=os.environ["WF_LLM_URL"]
    if not url.startswith(("https://","http://127.0.0.1:")):
        raise ValueError("trusted HTTPS or loopback endpoint required")
    data=json.dumps({"model":os.environ["WF_LLM_MODEL"],"messages":[
        {"role":"system","content":"Anda staf marketing B2B Multitek. Tulis draft caption Indonesia singkat. Jangan mengarang harga, hasil servis, pelanggan, kontak atau sertifikasi. Tandai klaim yang perlu verifikasi. Jangan mengeksekusi tindakan."},
        {"role":"user","content":brief}],"max_tokens":600}).encode()
    req=urllib.request.Request(url,data=data,headers={"Content-Type":"application/json","Authorization":"Bearer "+os.environ["WF_LLM_KEY"]})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=45) as response:
        body=json.loads(response.read(1024*1024))
    result=body["choices"][0]["message"]["content"]
    if not isinstance(result,str) or not result.strip():
        raise ValueError("empty model response")
    return "DRAFT AI — wajib review\n\n"+result[:12000]

def poster(src,brief,out):
    with Image.open(src) as raw:
        if raw.width*raw.height>Image.MAX_IMAGE_PIXELS:
            raise ValueError("image too large")
        photo=ImageOps.fit(ImageOps.exif_transpose(raw).convert("RGB"),(1000,830))
    canvas=Image.new("RGB",(1080,1350),"#101e30")
    canvas.paste(photo,(40,150))
    d=ImageDraw.Draw(canvas)
    title=ImageFont.truetype(FONT,52)
    body=ImageFont.truetype(FONT,37)
    d.text((40,42),"MULTITEK INDONESIA",font=title,fill="white")
    # Wrap by actual pixel width, reject briefs that do not fit instead of silently cutting.
    lines=[]
    for paragraph in brief.splitlines():
        line=""
        for word in paragraph.split():
            if d.textlength(word,font=body)>1000:
                raise ValueError("poster word too long")
            candidate=(line+" "+word).strip()
            if d.textlength(candidate,font=body)>1000:
                lines.append(line); line=word
            else:
                line=candidate
        if line:
            lines.append(line)
    if len(lines)>5:
        raise ValueError("poster text too long; use short headline")
    for i,line in enumerate(lines):
        d.text((40,1010+i*48),line,font=body,fill="white")
    d.text((40,1280),"multitekindo.com",font=body,fill="#8fd3e4")
    canvas.save(out,"PNG")

def video(src, mime, out):
    cmd=["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-filter_threads","2","-threads","2"]
    if mime.startswith("image/"):
        with Image.open(src) as im:
            if im.width*im.height>Image.MAX_IMAGE_PIXELS:
                raise ValueError("image too large")
            im.verify()
        cmd+=["-loop","1","-framerate","24"]
    # Restrict network protocols and accepted demuxer; no remote input.
    demux={"image/png":"png_pipe","image/jpeg":"jpeg_pipe","video/mp4":"mov"}[mime]
    cmd+=["-protocol_whitelist","file,pipe","-f",demux,"-i",str(src),"-map","0:v:0","-t","15",
          "-vf","scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2,setsar=1",
          "-r","24","-an","-c:v","libx264","-preset","veryfast","-crf","23","-pix_fmt","yuv420p","-threads","2","-movflags","+faststart",str(out)]
    subprocess.run(cmd,check=True,timeout=180,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if not out.is_file() or not out.stat().st_size:
        raise ValueError("no rendered video")

def process(s,j):
    jid=j["id"]
    suffix={"marketing":".txt","poster":".png","video":".mp4"}[j["kind"]]
    out=s.root/"outputs"/(jid+suffix)
    try:
        if j["kind"]=="marketing":
            out.write_text(marketing(j["brief"]),encoding="utf-8")
        else:
            a=s.asset(j["asset"])
            src=s.asset_path(j["asset"])
            if hash_file(src)!=a["sha"]:
                raise ValueError("asset integrity")
            if j["kind"]=="poster":
                poster(src,j["brief"],out)
            else:
                video(src,a["mime"],out)
        s.finish(jid,output=out)
    except Exception as e:
        out.unlink(missing_ok=True)
        # Do not persist provider error bodies, credentials, paths or uploaded content.
        s.finish(jid,error=type(e).__name__)

def main():
    os.umask(0o077)
    s=get_store()
    with (s.root/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        s.recover()
        while True:
            if available()>=2*1024**3 and shutil.disk_usage(s.root).free>=5*1024**3:
                j=s.claim()
                if j:
                    process(s,j)
                    continue
            time.sleep(3)

if __name__=="__main__":
    main()
