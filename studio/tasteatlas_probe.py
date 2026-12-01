"""Read-only TasteAtlas extraction diagnostic. No OpenAI calls."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

URL="https://www.tasteatlas.com/bacalla-a-la-llauna"
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    response=page.goto(URL,wait_until="domcontentloaded",timeout=45000)
    page.wait_for_timeout(3000)
    out={"url":page.url,"status":response.status if response else None,"title":page.title(),
         "paragraphs":page.locator("p").all_inner_texts(),
         "metadata":page.locator('meta[name="description"],meta[property="og:description"],meta[property="og:image"]').evaluate_all("(xs)=>xs.map(x=>({key:x.name||x.getAttribute('property'),value:x.content}))"),
         "structured_data":page.locator('script[type="application/ld+json"]').all_text_contents(),
         "body":page.locator("body").inner_text()}
    browser.close()
Path("tasteatlas-probe.json").write_text(json.dumps(out,ensure_ascii=False,indent=2))
print("HTTP",out["status"],"paragraphs",len(out["paragraphs"]),"body chars",len(out["body"]))
