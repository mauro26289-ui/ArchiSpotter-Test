import json,sys
from pathlib import Path
from city_discovery import search
if __name__=="__main__":
    folder=Path("studio-city");folder.mkdir(exist_ok=True)
    result,urls=search("Search the web for one traditional local dish. Return a JSON object with name and sources (URL array). City and country: "+json.dumps(sys.argv[1:],ensure_ascii=False))
    if not isinstance(result.get("name"),str) or not result["name"].strip() or not isinstance(result.get("sources"),list) or not result["sources"]: raise ValueError("Unexpected probe schema")
    (folder/"probe.json").write_text(json.dumps({"result":result,"cited_urls":urls,"publication_allowed":False},ensure_ascii=False,indent=2))
