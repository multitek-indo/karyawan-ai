"""Export only the existing synthetic staging campaign; no new jobs or live data."""
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

def main():
    data,out=map(Path,sys.argv[1:])
    assert data.is_dir() and out.is_dir() and not any(out.iterdir())
    with sqlite3.connect((data/"workforce.sqlite").as_uri()+"?mode=ro",uri=True) as db:
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        assert db.execute("SELECT count(*) FROM jobs").fetchone()[0]==3
        rows=db.execute("SELECT * FROM jobs WHERE idem IN ('smoke-campaign:marketing','smoke-campaign:poster','smoke-campaign:video')").fetchall()
    assert len(rows)==3 and {r["kind"] for r in rows}=={"marketing","poster","video"}
    report={}
    for row in rows:
        kind=row["kind"]
        ext={"marketing":".txt","poster":".png","video":".mp4"}[kind]
        assert row["status"]=="approved"
        assert row["output"]==row["id"]+ext
        src=data/"outputs"/row["output"]
        assert src.is_file() and not src.is_symlink()
        assert 0<src.stat().st_size<=50*1024*1024
        digest=hashlib.sha256(src.read_bytes()).hexdigest()
        assert digest==row["digest"]
        dest=out/(kind+ext)
        shutil.copyfile(src,dest)
        assert hashlib.sha256(dest.read_bytes()).hexdigest()==digest
        report[kind]={"sha256":digest,"bytes":dest.stat().st_size}
    with Image.open(out/"poster.png") as im:
        assert im.size==(1080,1350)
        im.verify()
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"video.mp4")],timeout=20))
    streams=probe["streams"]
    v=[s for s in streams if s["codec_type"]=="video"]
    assert len(v)==1 and v[0]["codec_name"]=="h264" and (v[0]["width"],v[0]["height"])==(720,1280)
    assert 14.9<=float(probe["format"]["duration"])<=15.1
    assert not any(s["codec_type"]=="audio" for s in streams)
    subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-threads","2","-ss","5","-i",str(out/"video.mp4"),"-frames:v","1",str(out/"video-frame.png")],check=True,timeout=30)
    assert (out/"marketing.txt").read_text().startswith("DRAFT TEMPLATE")
    canvas=Image.new("RGB",(1300,1100),"#e9edf1")
    d=ImageDraw.Draw(canvas)
    bold=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",30)
    normal=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",22)
    d.text((40,25),"MULTITEK | Creative Studio v0.3A — actual staging outputs",font=bold,fill="#172b40")
    for x,name,label in [(40,"poster.png","Poster • 1080 × 1350"),(670,"video-frame.png","Video frame at 5 s • 720 × 1280")]:
        with Image.open(out/name) as im:
            thumb=ImageOps.contain(im.convert("RGB"),(590,920))
        d.text((x,85),label,font=normal,fill="#172b40")
        canvas.paste(thumb,(x+(590-thumb.width)//2,125))
    canvas.save(out/"preview.png")
    (out/"manifest.json").write_text(json.dumps(report,indent=2)+"\n")
    print("EXISTING ARTIFACT HASH / FORMAT: PASS")
    print("VISUAL PREVIEW: "+str(out/"preview.png"))
    print("Human visual review still required.")
if __name__=="__main__":
    main()
