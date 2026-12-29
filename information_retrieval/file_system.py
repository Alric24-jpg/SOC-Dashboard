"""Module 17: Targeted file metadata/hash/signature scan.
Requires an explicit root path; does not recursively scan the whole drive by default.
"""
import argparse, hashlib
from pathlib import Path
from common import ps_json, collect, save_or_print

def sha256(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def scan(root, max_files):
    root=Path(root).expanduser()
    if not root.exists(): return {"error":f"Path does not exist: {root}"}
    script=r"""
param($Root)
Get-ChildItem -LiteralPath $Root -File -Recurse -Force -ErrorAction SilentlyContinue |
 Select-Object -First MAX FullName,Name,Extension,Length,CreationTime,LastWriteTime,LastAccessTime,Attributes
"""
    # PowerShell emits base metadata; Python adds SHA-256 for the bounded result set.
    result=ps_json(f"$Root={json.dumps(str(root))}; "+script.replace("param($Root)","").replace("MAX",str(max_files)),90)
    rows=result if isinstance(result,list) else ([result] if isinstance(result,dict) and "FullName" in result else result)
    if isinstance(rows,list):
        for row in rows:
            try: row["sha256"]=sha256(row["FullName"])
            except Exception as e: row["sha256_error"]=str(e)
    return {"root":str(root),"files":rows,"max_files":max_files,
            "note":"Owner, ACLs, ADS, Zone.Identifier and file-change history are not included in this basic metadata pass."}

def main():
    p=argparse.ArgumentParser(); p.add_argument("--root",required=True); p.add_argument("--max-files",type=int,default=200)
    p.add_argument("--output"); a=p.parse_args()
    save_or_print(collect("17_file_system",scan(a.root,max(1,min(a.max_files,5000)))),a.output)
if __name__=="__main__": main()
