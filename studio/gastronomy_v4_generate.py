"""Opt-in AI illustrations, never automatically published."""
import base64,hashlib,io,json,os,urllib.request
from pathlib import Path
from PIL import Image
from gastronomy_v4 import save

LABELS={"es":"Imagen ilustrativa generada por IA","en":"AI-generated illustrative image","it":"Immagine illustrativa generata con IA"}

def request(prompt):
    payload={"model":os.getenv("OPENAI_IMAGE_MODEL","gpt-image-1"),"prompt":prompt,"size":"1024x1024","quality":"medium","n":1}
    req=urllib.request.Request("https://api.openai.com/v1/images/generations",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=180) as response:
        return base64.b64decode(json.load(response)["data"][0]["b64_json"],validate=True)

def generate(path,budget=0,transport=request):
    if type(budget) is not int or budget < 0:
        raise ValueError("Image budget must be a nonnegative integer")
    path=Path(path)
    report=json.loads(path.read_text())
    ledger=report.setdefault("ai_image_attempts",{})
    for dish in report["dishes"]:
        if budget<=0: break
        if dish.get("image") or dish.get("ai_image") or dish.get("review_ready_candidates"): continue
        # Only explicit editorial confirmation that real-photo options are exhausted.
        if dish.get("real_photo_search_exhausted") is not True: continue
        key=hashlib.sha256(json.dumps([report["city"],report["country"],dish["name"],dish.get("languages",{})],sort_keys=True).encode()).hexdigest()
        if key in ledger: continue
        folder=path.parent/"ai-images"
        folder.mkdir(exist_ok=True)
        target=folder/(key+".webp")
        prompt="Create a realistic editorial food illustration of "+dish["name"]+" in "+report["country"]+". Faithfully represent traditional ingredients and presentation. No text, logos or invented restaurant identity. Reference description: "+json.dumps(dish.get("languages",{}).get("en",{}),ensure_ascii=False)
        ledger[key]={"status":"started","dish":dish["name"]}
        save(path,report)
        budget-=1
        try:
            data=transport(prompt)
            with Image.open(io.BytesIO(data)) as im:
                im.thumbnail((1000,1000))
                im.convert("RGB").save(target.with_suffix(".tmp"),format="WEBP",quality=85)
            target.with_suffix(".tmp").replace(target)
            dish["ai_image"]={"asset":str(target.relative_to(path.parent)),"origin":"AI-generated","credit":"OpenAI","labels":LABELS,"status":"pending_visual_review","publication_allowed":False}
            ledger[key]["status"]="generated"
        except (OSError,ValueError,RuntimeError,KeyError,IndexError) as exc:
            ledger[key].update(status="failed_or_uncertain",error=type(exc).__name__)
        save(path,report)
    return report
