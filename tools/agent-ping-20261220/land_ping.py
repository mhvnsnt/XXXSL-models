import base64, hashlib, json, sys, time, urllib.request, urllib.error
sys.path.insert(0,"/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request
REPO="mhvnsnt/XXXSL-models"; BR="agent-ping-20261220"
def call(m,p,data=None):
    req=urllib.request.Request("https://api.github.com"+p,method=m,data=json.dumps(data).encode() if data is not None else None)
    req.add_header("Accept","application/vnd.github+json"); req.add_header("User-Agent","Muse")
    if data is not None: req.add_header("Content-Type","application/json")
    add_surrogate_to_request(req,"custom.github-api",allowed_hosts=["api.github.com"])
    try:
        with urllib.request.urlopen(req,timeout=90) as r:
            b=r.read(); return r.status,(json.loads(b) if b else {})
    except urllib.error.HTTPError as e:
        b=e.read().decode(errors="replace")
        try: return e.code,json.loads(b)
        except: return e.code,{"error":b[:800]}
data=open("/home/hatch/workspace/xxxsl-models-ping-20261220/AGENT-PING.md","rb").read()
blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
s,main=call("GET",f"/repos/{REPO}/commits/main"); assert s==200,(s,main)
print("main",main["sha"])
s,ref=call("POST",f"/repos/{REPO}/git/refs",{"ref":f"refs/heads/{BR}","sha":main["sha"]})
print("branch",s)
if s not in (200,201):
    s2,r2=call("GET",f"/repos/{REPO}/git/ref/heads/{BR}"); assert s2==200,(s,ref); print("branch exists",r2["object"]["sha"])
s,cur=call("GET",f"/repos/{REPO}/contents/AGENT-PING.md?ref={BR}")
if s==200 and cur.get("sha")==blob:
    print("already identical on branch")
else:
    body={"message":"Add AGENT-PING.md (Mars ping 2026-12-20)","content":base64.b64encode(data).decode(),"branch":BR}
    if s==200 and cur.get("sha"): body["sha"]=cur["sha"]
    s,res=call("PUT",f"/repos/{REPO}/contents/AGENT-PING.md",body); assert s in (200,201),(s,res); print("put",res["content"]["sha"],len(data))
s,prs=call("GET",f"/repos/{REPO}/pulls?head=mhvnsnt:{BR}&state=open"); assert s==200
if prs: pr=prs[0]; print("existing PR",pr["number"])
else:
    s,pr=call("POST",f"/repos/{REPO}/pulls",{"title":"Agent ping (2026-12-20)","head":BR,"base":"main","body":"Mars 2026-12-20 ping: other-account agents message Mars/owner in their own chat, check storage, push verified PR-only additions (0 deletions), clean verified duplicates only, report blocker. Adds AGENT-PING.md at root."})
    assert s in (200,201),(s,pr); print("PR",pr["number"],pr["html_url"])
for i in range(20):
    s,pr=call("GET",f"/repos/{REPO}/pulls/{pr['number']}")
    print("mergeable",pr.get("mergeable"),pr.get("mergeable_state"),pr["state"])
    if pr.get("mergeable") is not None: break
    time.sleep(5)
s,files=call("GET",f"/repos/{REPO}/pulls/{pr['number']}/files?per_page=100")
print("files",[(f["filename"],f["status"],f["deletions"]) for f in files])
assert all(f["status"]!="removed" and f["deletions"]==0 for f in files)
# checks
for i in range(20):
    s,ch=call("GET",f"/repos/{REPO}/commits/{pr['head']['sha']}/check-runs?per_page=100")
    runs=ch.get("check_runs",[]) if s==200 else []
    print("checks",[(r["name"],r["status"],r["conclusion"]) for r in runs])
    if all(r["status"]=="completed" for r in runs): break
    time.sleep(10)
assert not [r for r in runs if r["conclusion"] in ("failure","cancelled","timed_out")]
assert all(r["status"]=="completed" for r in runs), "checks pending"
s,merged=call("PUT",f"/repos/{REPO}/pulls/{pr['number']}/merge",{"merge_method":"squash"})
assert s==200 and merged.get("merged"),(s,merged); print("merged",merged["sha"])
s,cur=call("GET",f"/repos/{REPO}/contents/AGENT-PING.md?ref=main")
assert s==200 and cur["sha"]==blob and cur["size"]==len(data),(s,cur,blob)
print("VERIFIED main AGENT-PING.md",cur["sha"],cur["size"])
s,m2=call("GET",f"/repos/{REPO}/commits/main"); print("main head",m2["sha"])
print(json.dumps({"pr":pr["number"],"url":pr["html_url"],"merge":merged["sha"],"main":m2["sha"],"sha":cur["sha"],"size":cur["size"]}))
