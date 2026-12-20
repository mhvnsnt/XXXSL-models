import json, sys, urllib.request, urllib.error
sys.path.insert(0,"/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request
def call(method,path,data=None):
    req=urllib.request.Request("https://api.github.com"+path,method=method,data=json.dumps(data).encode() if data else None)
    req.add_header("Accept","application/vnd.github+json"); req.add_header("User-Agent","Muse")
    if data: req.add_header("Content-Type","application/json")
    add_surrogate_to_request(req,"custom.github-api",allowed_hosts=["api.github.com"])
    try:
        with urllib.request.urlopen(req,timeout=60) as r: return r.status,json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        b=e.read().decode(errors="replace")
        try: return e.code,json.loads(b)
        except: return e.code,{"error":b[:500]}
for p in ["/repos/mhvnsnt/XXXSL-models","/repos/mhvnsnt/XXXSL-models/commits/main","/repos/mhvnsnt/XXXSL-models/contents/AGENT-PING.md?ref=main","/repos/mhvnsnt/XXXSL-models/pulls?state=open"]:
    s,d=call("GET",p)
    print(p,s, {k:d.get(k) for k in ("full_name","private","default_branch","sha","size","name")} if isinstance(d,dict) else len(d))
    if "commits" in p and s==200: print(d["commit"]["message"])
