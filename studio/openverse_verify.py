import json,sys
from pathlib import Path
from photo_license import inspect,photo_id
from openverse_filter import filter_rows
from commons_license import inspect as inspect_commons
def main():
    report=filter_rows(json.loads(Path(sys.argv[1]).read_text()))
    for dish in report["dishes"]:
        for row in dish["candidates"]:
            if row.get("provider")=="wikimedia":
                try:
                    row["license_check"]=inspect_commons(row)
                except Exception as exc:
                    row["license_check"]={"status":"error","error":type(exc).__name__}
                continue
            if not photo_id(row.get("source") or ""):
                row["license_check"]={"status":"provider_verification_pending"}
                continue
            try:
                check=inspect(row)
                if check.get("status")=="license_candidate":
                    author=check.get("author")
                    if not (isinstance(author,dict) and author.get("name") or isinstance(author,str) and author.strip()):
                        check["status"]="missing_attribution"
                    elif check.get("license_url","").rstrip("/")!=row.get("license_url","").rstrip("/"):
                        check["status"]="license_mismatch"
                row["license_check"]=check
            except Exception as exc:
                row["license_check"]={"status":"error","error":type(exc).__name__}
    Path(sys.argv[2]).write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
