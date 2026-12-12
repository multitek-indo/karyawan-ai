"""Local, synchronous adapter for TosBot; call in a background thread from async Telegram handlers.
No owner approval capability; never give the general manager an owner token.
"""
import json
import urllib.request
from pathlib import Path

class WorkforceClient:
    def __init__(self, token, port=8876):
        if not isinstance(port,int) or not 1 <= port <= 65535:
            raise ValueError("invalid port")
        if len(token)<32:
            raise ValueError("token too short")
        self.base=f"http://127.0.0.1:{port}"
        self.token=token

    def _request(self,path,data=None,mime=None,limit=64*1024*1024):
        headers={"Authorization":"Bearer "+self.token}
        if mime:
            headers["Content-Type"]=mime
        req=urllib.request.Request(self.base+path,data=data,headers=headers)
        # Local trusted server only, never follow redirects with credentials.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):
                return None
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=60) as response:
            raw=response.read(limit+1)
            if len(raw)>limit:
                raise ValueError("response too large")
            return raw

    def upload(self,path,mime):
        if mime not in ("image/jpeg","image/png","video/mp4"):
            raise ValueError("unsupported media")
        p=Path(path)
        with p.open("rb") as f:
            data=f.read(50*1024*1024+1)
        if not 0<len(data)<=50*1024*1024:
            raise ValueError("invalid size")
        return json.loads(self._request("/assets",data,mime,limit=65536))

    def submit(self,kind,brief,key,asset=None):
        data=json.dumps({"kind":kind,"brief":brief,"key":key,"asset":asset}).encode()
        return json.loads(self._request("/jobs",data,"application/json",limit=65536))

    def campaign(self,brief,key,asset):
        data=json.dumps({"brief":brief,"key":key,"asset":asset}).encode()
        return json.loads(self._request("/campaigns",data,"application/json",limit=262144))

    def jobs(self):
        return json.loads(self._request("/jobs",limit=4*1024*1024))

    def status(self,jid):
        import re
        if not re.fullmatch(r"[a-f0-9]{32}",jid):
            raise ValueError("invalid job ID")
        return json.loads(self._request("/jobs/"+jid,limit=65536))

    def output(self,jid):
        import re
        if not re.fullmatch(r"[a-f0-9]{32}",jid):
            raise ValueError("invalid job ID")
        return self._request("/jobs/"+jid+"/output")
