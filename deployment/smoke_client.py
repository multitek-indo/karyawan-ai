"""Synthetic target acceptance, invoked from root-owned reviewed checkout."""
import hashlib
import json
import subprocess
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

def main():
    envfile, data, user = sys.argv[1:]
    data = Path(data)
    env = dict(line.split("=",1) for line in Path(envfile).read_text().splitlines())
    owner,manager=env["WF_OWNER_TOKEN"],env["WF_TOSBOT_TOKEN"]
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):
            return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def request(path,token=None,body=None,mime=None,raw=False):
        headers={}
        if token:
            headers["Authorization"]="Bearer "+token
        if isinstance(body,dict):
            body=json.dumps(body).encode()
            mime="application/json"
        if mime:
            headers["Content-Type"]=mime
        req=urllib.request.Request("http://127.0.0.1:8876"+path,data=body,headers=headers)
        with opener.open(req,timeout=15) as r:
            content=r.read(64*1024*1024+1)
            assert len(content)<=64*1024*1024
            return content if raw else json.loads(content)
    for _ in range(30):
        try:
            health=request("/healthz",manager)
            assert health["ok"] and not health["publication_enabled"]
            break
        except OSError:
            time.sleep(1)
    else:
        raise RuntimeError("API not ready")
    print("API HEALTH: PASS",flush=True)
    try:
        request("/jobs")
        raise AssertionError("unauthenticated access")
    except urllib.error.HTTPError as e:
        assert e.code==401
    print("AUTHENTICATION: PASS",flush=True)
    asset=request("/assets",manager,(data/"sample.png").read_bytes(),"image/png")
    print("ASSET UPLOAD: PASS",flush=True)
    for kind,brief in [("marketing","Promosi servis PCB industri"),("poster","Servis PCB mesin jahit"),("video","Video promosi Multitek")]:
        payload={"kind":kind,"brief":brief,"key":"smoke-"+kind}
        if kind!="marketing":
            payload["asset"]=asset["id"]
        job=request("/jobs",manager,payload)
        jid=job["id"]
        assert request("/jobs",manager,payload)["id"]==jid
        started=time.monotonic()
        while time.monotonic()-started<210:
            job=request("/jobs/"+jid,manager)
            if job["status"]=="review":
                break
            if job["status"]=="failed":
                raise RuntimeError(f"{kind}: {job['error']}")
            time.sleep(2)
        else:
            raise RuntimeError(f"{kind}: timeout")
        output=request("/jobs/"+jid+"/output",manager,raw=True)
        assert hashlib.sha256(output).hexdigest()==job["digest"]
        if kind=="poster":
            assert output.startswith(b"\x89PNG\r\n\x1a\n")
            assert int.from_bytes(output[16:20],"big")==1080
            assert int.from_bytes(output[20:24],"big")==1350
        elif kind=="video":
            # Decode/probe using non-root account.
            info=json.loads(subprocess.check_output(["runuser","-u",user,"--","ffprobe","-v","error","-show_streams","-show_format","-of","json",str(data/"outputs"/(jid+".mp4"))],timeout=30))
            videos=[s for s in info["streams"] if s["codec_type"]=="video"]
            assert len(videos)==1
            assert videos[0]["codec_name"]=="h264"
            assert (videos[0]["width"],videos[0]["height"])==(720,1280)
            assert 14.9<=float(info["format"]["duration"])<=15.1
            assert not any(s["codec_type"]=="audio" for s in info["streams"])
        else:
            assert b"DRAFT TEMPLATE" in output
        review={"decision":"approved","digest":job["digest"]}
        try:
            request("/jobs/"+jid+"/review",manager,review)
            raise AssertionError("manager approved job")
        except urllib.error.HTTPError as e:
            assert e.code==403
        assert request("/jobs/"+jid+"/review",owner,review)["status"]=="approved"
        print(f"{kind.upper()}: PASS | {len(output)} bytes | {time.monotonic()-started:.2f}s",flush=True)
    print("OWNER PERMISSIONS: PASS\nDUPLICATE PROTECTION: PASS\nOUTPUT INTEGRITY: PASS\nEND-TO-END: PASS")
if __name__=="__main__":
    main()
