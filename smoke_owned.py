"""Normal owned example: create, review, export and verify exact original bytes."""
import tempfile,pathlib,subprocess,sys,zipfile,json,hashlib
root=pathlib.Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(prefix="guard-owned-example-")as temp:
 p=pathlib.Path(temp);r=p/"repo";r.mkdir()
 def git(*a):return subprocess.check_output(["git","-C",str(r),*a])
 def cli(*a):return subprocess.check_output([sys.executable,str(root/"__main__.py"),*a])
 git("init","-q");git("config","user.name","Guard Demo");git("config","user.email","demo@example.invalid")
 (r/"duration.txt").write_text("Minutes: 1.5\n");git("add",".");git("commit","-qm","base");a=git("rev-parse","HEAD").decode().strip()
 (r/"duration.txt").write_text("Minutes: 1.50\n");(r/"notes.txt").write_text("Display two decimals.\n");git("add",".");git("commit","-qm","normal review");b=git("rev-parse","HEAD").decode().strip()
 common=["--repo",str(r),"--base",a,"--candidate",b];packet=p/"review.zip";blobs=p/"originals.zip"
 cli("packet","create",*common,"--packet",str(packet));cli("packet","review",*common,"--packet",str(packet));cli("blobs",*common,"--packet",str(packet),"--out",str(blobs))
 checked=0
 with zipfile.ZipFile(blobs)as z:
  idx=json.loads(z.read("blob-index.json"));assert not idx["approval_transferred"]
  for e in idx["entries"]:
   for side,c in [("before",a),("after",b)]:
    q=e.get(side)
    if q is None:continue
    raw=git("show",c+":"+e["path"]);assert raw==z.read(q["entry"]);assert hashlib.sha256(raw).hexdigest()==q["sha256"];checked+=1
 assert checked==3
 print("PASS: two changed files, three independent original Git byte comparisons; no approval or code execution.")
