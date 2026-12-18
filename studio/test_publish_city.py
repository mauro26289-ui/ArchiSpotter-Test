"""Offline tests for publish_city.py, including the real food-guide.js in Node when available."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import publish_city

ROOT = Path(__file__).resolve().parent.parent


def make_package(folder, ready=True, key="si|Liubliana", slug="ljubljana", photo_ok=True):
    names = ["Kranjska klobasa", "Burek", "Štruklji"]
    entry = {"groups": [names[1:2], [names[0], names[2]]],
             "descriptions": [[f"{n} es", f"{n} en", f"{n} it"] for n in (names[1], names[0], names[2])],
             "stories": [None, None, None], "sources": [[], [], []],
             "photos": [{"src": f"./assets/images/food/{slug}/1.webp", "original": "https://commons.wikimedia.org/wiki/File:B.jpg",
                         "author": "Ana", "license": "CC BY 4.0", "licenseUrl": "https://creativecommons.org/licenses/by/4.0",
                         "modifications": "Resized and converted to WebP"}, None, None],
             "variableGroups": True, "venues": [], "tags": [], "fixed": [], "city": "Liubliana",
             "names": ["Liubliana", "Ljubljana", "Lubiana"], "country": "si", "countryNames": ["Eslovenia", "Slovenia", "Slovenia"],
             "address": "Liubliana, Eslovenia", "center": [46.05, 14.51], "cache": "archi-food-ljubljana-bot-v1"}
    (folder / "images" / slug).mkdir(parents=True)
    (folder / "images" / slug / "1.webp").write_bytes(b"RIFF0000WEBP" if photo_ok else b"<html>")
    (folder / "catalog-entry.json").write_text(json.dumps({"key": key, "slug": slug, "entry": entry}))
    (folder / "summary.json").write_text(json.dumps({"ready_to_publish": ready, "issues": [] if ready else ["Burek: photo none"]}))


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.preview = self.tmp / "preview"
        shutil.copytree(ROOT / "preview" / "assets" / "data", self.preview / "assets" / "data")
        shutil.copytree(ROOT / "preview" / "assets" / "js", self.preview / "assets" / "js")
        shutil.copy(ROOT / "preview" / "index.html", self.preview / "index.html")
        self.package = self.tmp / "package"
        self.package.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def catalog(self):
        return (self.preview / "assets" / "data" / "food-catalog.js").read_text()

    def test_publishes_entry_photos_and_bumps_cache(self):
        make_package(self.package)
        before = (self.preview / "index.html").read_text()
        self.assertEqual(publish_city.apply(self.package, self.preview), "si|Liubliana")
        self.assertIn("/*city-bot*/window.ArchiSpotterFoodCatalog['si|Liubliana']=", self.catalog())
        self.assertTrue(self.catalog().rstrip().endswith("})();"))
        self.assertTrue((self.preview / "assets" / "images" / "food" / "ljubljana" / "1.webp").exists())
        self.assertNotEqual(before, (self.preview / "index.html").read_text())

    def test_refuses_unready_packages_bad_photos_and_hand_written_cities(self):
        make_package(self.package, ready=False)
        with self.assertRaises(ValueError):
            publish_city.apply(self.package, self.preview)
        publish_city.apply(self.package, self.preview, allow_unverified=True)
        other = self.tmp / "p2"
        other.mkdir()
        make_package(other, photo_ok=False)
        with self.assertRaises(ValueError):
            publish_city.apply(other, self.preview, replace=True)
        vienna = self.tmp / "p3"
        vienna.mkdir()
        make_package(vienna, key="at|Viena", slug="vienna-bot")
        with self.assertRaises(ValueError):
            publish_city.apply(vienna, self.preview, replace=True)

    def test_republishing_requires_replace_and_keeps_one_line(self):
        make_package(self.package)
        publish_city.apply(self.package, self.preview)
        with self.assertRaises(ValueError):
            publish_city.apply(self.package, self.preview)
        publish_city.apply(self.package, self.preview, replace=True)
        self.assertEqual(self.catalog().count("['si|Liubliana']="), 1)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_food_guide_lists_and_renders_the_new_city(self):
        make_package(self.package)
        publish_city.apply(self.package, self.preview)
        script = r"""
        const fs=require('fs');const dir=process.argv[1];
        const els=[];function el(tag){const e={tag,children:[],textContent:'',hidden:false,style:{},dataset:{},
          append(...c){this.children.push(...c);},appendChild(c){this.children.push(c);return c;},
          replaceChildren(...c){this.children=c;},setAttribute(){},addEventListener(){},querySelector(){return null;},
          get classList(){return {add(){},remove(){},toggle(){}};}};els.push(e);return e;}
        global.window=global;global.sessionStorage={getItem(){return null;},setItem(){}};
        global.document={createElement:el,getElementById:()=>el('div'),createTextNode:t=>({textContent:t}),
          querySelector:()=>null,addEventListener(){}};
        for(const f of ['cities.js','countries.js','food-catalog.js'])eval(fs.readFileSync(dir+'/assets/data/'+f,'utf8'));
        eval(fs.readFileSync(dir+'/assets/js/food-guide.js','utf8'));
        const host=el('div');
        function click(label){const b=els.find(e=>e.tag==='button'&&e.textContent===label);if(!b)throw Error('missing button '+label);els.length=0;b.onclick();}
        window.ArchiSpotterFood.render(host,'en');
        click('Slovenia ›');click('Ljubljana ›');
        const texts=els.map(e=>e.textContent);
        for(const t of ['Burek','Kranjska klobasa','Štruklji','Burek en','Kranjska klobasa en','Štruklji en'])
          if(!texts.includes(t))throw Error('missing '+t);
        const img=els.find(e=>e.tag==='img'&&e.alt==='Burek');
        if(!img||img.src!=='./assets/images/food/ljubljana/1.webp')throw Error('photo not aligned');
        console.log('RENDER_OK');
        """
        out = subprocess.run(["node", "-e", script, str(self.preview)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("RENDER_OK", out.stdout)


if __name__ == "__main__":
    unittest.main()
