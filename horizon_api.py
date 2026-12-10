"""Local-only Horizon API client. No redirects or arbitrary endpoints."""
import json
import urllib.request
from urllib.parse import urlsplit

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("redirect refused")

class HorizonAPI:
    ROUTES={("GET","status"),("GET","players"),("GET","mods"),("GET","metrics"),
            ("POST","start"),("POST","stop"),("POST","restart")}
    def __init__(self,address,token):
        url=urlsplit(address)
        if url.scheme!="http" or url.hostname not in {"127.0.0.1","::1"} or url.username or url.password or url.path not in {"","/"} or url.query or url.fragment or not url.port:
            raise ValueError("explicit loopback HTTP address and port required")
        if not token or "\r" in token or "\n" in token:
            raise ValueError("invalid upstream token")
        self.address=address.rstrip("/")
        self.token=token
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def request(self,method,route):
        if (method,route) not in self.ROUTES:
            raise ValueError("unsupported operation")
        req=urllib.request.Request(self.address+"/api/v1/"+route,
            data=b"{}" if method=="POST" else None,method=method,
            headers={"Authorization":"Bearer "+self.token,"Accept":"application/json","Content-Type":"application/json"})
        with self.opener.open(req,timeout=10) as response:
            data=response.read(1024*1024+1)
            if len(data)>1024*1024:
                raise ValueError("response too large")
            return json.loads(data)
