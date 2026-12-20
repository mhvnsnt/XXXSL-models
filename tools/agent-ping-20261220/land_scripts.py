import base64, hashlib, json, sys, time, urllib.request, urllib.error, os
sys.path.insert(0,"/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request
REPO="mhvnsnt/XXXSL-models"; BR="agent-ping-scripts-20261220"
FILES=[("tools/agent-ping-20261220/check.py","/home/hatch/workspace/xxxsl-models-ping-20261220/check.py"),
("tools/agent-ping-20261220/land_ping.py","/home/hatch/workspace/xxxsl-models-ping-20261220/land_ping.py")]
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
def blob(d): return hashlib.sha1(b"blob "+str(len(d)).encode()+b"\0"+d).hexdigest()
s,main=call("GET",f"/repos/{REPO}/commits/main"); assert s==200; print("main",main["sha"])
s,ref=call("POST",f"/repos/{REPO}/git/refs",{"ref":f"refs/heads/{BR}","sha":main["sha"]}); print("branch",s)
if s not in (200,201):
    s2,r2=call("GET",f"/repos/{REPO}/git/ref/heads/{BR}"); assert s2==200,(s,ref)
for path,local in FILES:
    data=open(local,"rb").read()
    s,cur=call("GET",f"/repos/{REPO}/contents/{path}?ref={BR}")
    if s==200 and cur.get("sha")==blob(data): print(path,"identical skip"); continue
    body={"message":f"Agent ping 2026-12-20: land local {os.path.basename(local)}","content":base64.b64encode(data).decode(),"branch":BR}
    if s==200 and cur.get("sha"): body["sha"]=cur["sha"]
    s,res=call("PUT",f"/repos/{REPO}/contents/{path}",body); assert s in (200,201),(s,res); print("put",path,res["content"]["sha"],len(data))
s,prs=call("GET",f"/repos/{REPO}/pulls?head=mhvnsnt:{BR}&state=open"); assert s==200
if prs: pr=prs[0]
else:
    s,pr=call("POST",f"/repos/{REPO}/pulls",{"title":"Agent ping: land local ping scripts (2026-12-20)","head":BR,"base":"main","body":"Mars ping again 11:29 CST 2026-12-20: all local XXXSL-models work into repo PR-only, additions only, 0 deletions. Lands the 2 local ping scripts. AGENT-PING.md already verified on main via PR #1."})
    assert s in (200,201),(s,pr)
print("PR",pr["number"],pr["html_url"])
for i in range(20):
    s,pr=call("GET",f"/repos/{REPO}/pulls/{pr['number']}"); print("mergeable",pr.get("mergeable"),pr.get("mergeable_state"))
    if pr.get("mergeable") is not None: break
    time.sleep(5)
s,files=call("GET",f"/repos/{REPO}/pulls/{pr['number']}/files?per_page=100")
print("files",[(f["filename"],f["status"],f["deletions"]) for f in files])
assert all(f["status"]!="removed" and f["deletions"]==0 for f in files)
for i in range(20):
    s,ch=call("GET",f"/repos/{REPO}/commits/{pr['head']['sha']}/check-runs?per_page=100")
    runs=ch.get("check_runs",[]) if s==200 else []; print("checks",[(r["name"],r["status"],r["conclusion"]) for r in runs])
    if all(r["status"]=="completed" for r in runs): break
    time.sleep(10)
assert not [r for r in runs if r["conclusion"] in ("failure","cancelled","timed_out")]
assert all(r["status"]=="completed" for r in runs)
s,merged=call("PUT",f"/repos/{REPO}/pulls/{pr['number']}/merge",{"merge_method":"squash"})
assert s==200 and merged.get("merged"),(s,merged); print("merged",merged["sha"])
for path,local in FILES:
    data=open(local,"rb").read()
    s,cur=call("GET",f"/repos/{REPO}/contents/{path}?ref=main")
    assert s==200 and cur["sha"]==blob(data) and cur["size"]==len(data),(path,s,cur)
    print("VERIFIED",path,cur["sha"],cur["size"])
s,m2=call("GET",f"/repos/{REPO}/commits/main"); print("main head",m2["sha"])
