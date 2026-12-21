"""Offline tests for publish_city.py, including the real food-guide.js in Node when available."""
import json
import re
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


def monument(name, n, slug="ljubljana", photos=1):
    langs = ("es", "en", "it")
    return {"names": [name, name + " EN", name + " IT"], "meta": ["Castillo · siglo XI", "Castle · 11th century", "Castello · XI secolo"],
            "coordinates": [46.049, 14.508], "official": "https://www.ljubljanskigrad.si/en/",
            "editorial": {"history": {k: f"{name} history {k}" for k in langs}, "curiosity": {k: f"{name} curiosity {k}" for k in langs},
                          "architecture": {k: [f"{name} detail {i} {k}" for i in range(3)] for k in langs},
                          "sources": ["https://www.visitljubljana.com/en/castle"]},
            "photos": [{"url": f"./assets/images/monuments/{slug}/{n}-{i}.webp", "source": "https://commons.wikimedia.org/wiki/File:C.jpg",
                        "artist": "Ana", "license": "CC BY-SA 4.0", "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0",
                        "modifications": "Resized and converted to WebP"} for i in range(1, photos + 1)]}


def add_monuments(folder, key="si|Liubliana", slug="ljubljana", names=("Castillo de Liubliana", "Puente Triple"),
                  city=("Liubliana", "Ljubljana", "Lubiana"), country=("Eslovenia", "Slovenia", "Slovenia"), guide=True):
    entry = {"country": key.split("|")[0], "countryNames": list(country), "city": list(city), "center": [46.05, 14.51],
             "guide": {k: [f"Guide {k}", [f"Fact 1 {k}", f"Fact 2 {k}"]] for k in ("es", "en", "it")} if guide else None,
             "monuments": [monument(n, i, slug) for i, n in enumerate(names, 1)]}
    pics = folder / "images" / slug / "monuments"
    pics.mkdir(parents=True, exist_ok=True)
    for i in range(1, len(names) + 1):
        (pics / f"{i}-1.webp").write_bytes(b"RIFF0000WEBP")
    (folder / "monument-entry.json").write_text(json.dumps({"key": key, "slug": slug, "entry": entry}))


LOADER = r"""
const fs=require('fs');const dir=process.argv[1];
global.window=global;const cards=[];
const html=fs.readFileSync(dir+'/index.html','utf8');
const grid={querySelector:s=>html.includes(s.slice(1,-1))||cards.some(c=>s.includes('"'+c.attrs['data-country']+'"'))||null,appendChild(c){cards.push(c);},addEventListener(){}};
function el(tag){return {tag,attrs:{},children:[],setAttribute(k,v){this.attrs[k]=v;},appendChild(c){this.children.push(c);}};}
global.document={createElement:el,querySelector:s=>s==='.countries-grid'?grid:null};
for(const f of ['countries.js','cities.js','photo-pairs.js','editorial.js','restored-monuments.js','city-guides.js','veytaux-guide.js','monument-catalog.js'])
  eval(fs.readFileSync(dir+'/assets/data/'+f,'utf8'));
eval(fs.readFileSync(dir+'/assets/js/monument-catalog.js','utf8'));
const D=window.ArchiSpotterData;
console.log(JSON.stringify({si:D.countryCitySamples.si,siNames:D.countryNames.si,lisboa:D.countryCitySamples.pt.find(c=>c[0]==='Lisboa')[4].map(p=>p[0]),
  cards:cards.map(c=>c.attrs['data-country']),coords:window.ArchiSpotterMonumentCoordinates,meta:window.ArchiSpotterMonumentMeta,
  guide:window.ArchiSpotterCityGuides.Liubliana,lisboaGuide:window.ArchiSpotterCityGuides.Lisboa.es[0].slice(0,20),
  photos:window.ArchiSpotterPhotoPairs['Castillo de Liubliana'],editorial:Object.keys(window.ArchiSpotterEditorial).length,
  belem:window.ArchiSpotterEditorial['Torre de Belém'].sources}));
"""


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

    def test_publishes_monuments_photos_and_guide(self):
        make_package(self.package)
        add_monuments(self.package)
        version = int(re.search(r"monument-catalog\.js\?v=(\d+)", (self.preview / "index.html").read_text())[1])
        publish_city.apply(self.package, self.preview)
        text = (self.preview / "assets" / "data" / "monument-catalog.js").read_text()
        self.assertIn("/*city-bot*/window.ArchiSpotterMonumentCatalog['si|Liubliana']=", text)
        self.assertTrue((self.preview / "assets" / "images" / "monuments" / "ljubljana" / "2-1.webp").exists())
        self.assertFalse((self.preview / "assets" / "images" / "food" / "ljubljana" / "monuments").exists())
        self.assertIn(f"monument-catalog.js?v={version + 1}", (self.preview / "index.html").read_text())
        with self.assertRaises(ValueError):
            publish_city.apply(self.package, self.preview)
        publish_city.apply(self.package, self.preview, replace=True)
        text = (self.preview / "assets" / "data" / "monument-catalog.js").read_text()
        self.assertEqual(text.count("['si|Liubliana']="), 1)

    def test_refuses_incomplete_monuments_and_hand_written_names(self):
        make_package(self.package)
        add_monuments(self.package, names=("Torre de Belém",))
        with self.assertRaises(ValueError):
            publish_city.apply(self.package, self.preview)
        data = json.loads((self.package / "monument-entry.json").read_text())
        data["entry"]["monuments"][0]["names"][0] = "Castillo de Liubliana"
        data["entry"]["monuments"][0]["editorial"]["architecture"]["it"] = ["only one"]
        (self.package / "monument-entry.json").write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            publish_city.apply(self.package, self.preview)
        self.assertNotIn("Liubliana", (self.preview / "assets" / "data" / "monument-catalog.js").read_text())

    def test_publishes_a_country_cover_with_credit(self):
        make_package(self.package)
        add_monuments(self.package)
        data = json.loads((self.package / "monument-entry.json").read_text())
        data["entry"]["countryPhoto"] = {"url": "./assets/images/countries/si.webp", "source": "https://commons.wikimedia.org/wiki/File:L.jpg",
                                         "artist": "Ana", "license": "CC BY-SA 4.0", "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0"}
        (self.package / "monument-entry.json").write_text(json.dumps(data))
        with self.assertRaises(FileNotFoundError):  # the package must carry the file
            publish_city.apply(self.package, self.preview)
        (self.package / "images" / "ljubljana" / "country.webp").write_bytes(b"RIFF0000WEBP")
        publish_city.apply(self.package, self.preview)
        self.assertTrue((self.preview / "assets" / "images" / "countries" / "si.webp").exists())
        self.assertFalse((self.preview / "assets" / "images" / "food" / "ljubljana" / "country.webp").exists())
        data["entry"]["countryPhoto"]["url"] = "./assets/images/countries/pt.webp"
        (self.package / "monument-entry.json").write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            publish_city.apply(self.package, self.preview, replace=True)

    def test_refuses_markdown_and_citations_in_texts(self):
        make_package(self.package)
        add_monuments(self.package)
        data = json.loads((self.package / "monument-entry.json").read_text())
        data["entry"]["guide"]["es"][0] = "Praga. ([whc.unesco.org](https://whc.unesco.org/?utm_source=openai))"
        (self.package / "monument-entry.json").write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            publish_city.apply(self.package, self.preview)
        data["entry"]["guide"]["es"][0] = "Praga creció junto al río."
        data["entry"]["monuments"][0]["editorial"]["architecture"]["en"][1] = "- **Style**: Gothic"
        (self.package / "monument-entry.json").write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            publish_city.apply(self.package, self.preview)
        data["entry"]["monuments"][0]["editorial"]["architecture"]["en"][1] = "Neog\u0000tico"
        (self.package / "monument-entry.json").write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            publish_city.apply(self.package, self.preview)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_loader_adds_new_country_and_extends_existing_city_without_overwriting(self):
        make_package(self.package)
        add_monuments(self.package)
        publish_city.apply(self.package, self.preview)
        lisbon = self.tmp / "lisbon"
        lisbon.mkdir()
        make_package(lisbon, key="pt|Lisboa", slug="lisbon")
        add_monuments(lisbon, key="pt|Lisboa", slug="lisbon", names=("Panteón Nacional", "Castillo de San Jorge"),
                      city=("Lisboa", "Lisbon", "Lisbona"), country=("Portugal", "Portugal", "Portogallo"))
        data = json.loads((lisbon / "monument-entry.json").read_text())
        with self.assertRaises(ValueError):  # Castillo de San Jorge is hand-written
            publish_city.apply(lisbon, self.preview, replace=True)
        data["entry"]["monuments"] = data["entry"]["monuments"][:1]
        (lisbon / "monument-entry.json").write_text(json.dumps(data))
        publish_city.apply(lisbon, self.preview, replace=True)
        out = subprocess.run(["node", "-e", LOADER, str(self.preview)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        r = json.loads(out.stdout)
        self.assertEqual(r["si"][0][:4], ["Liubliana", "Ljubljana", "Lubiana", ""])
        self.assertEqual([p[0] for p in r["si"][0][4]], ["Castillo de Liubliana", "Puente Triple"])
        self.assertEqual(r["siNames"], ["Eslovenia", "Slovenia", "Slovenia"])
        self.assertIn("si", r["cards"])
        self.assertNotIn("pt", r["cards"])  # Portugal already has a card
        self.assertEqual(r["lisboa"][-1], "Panteón Nacional")
        self.assertIn("Torre de Belém", r["lisboa"])
        self.assertEqual(r["coords"]["Puente Triple"], [46.049, 14.508])
        self.assertEqual(r["meta"]["Castillo de Liubliana"][0][1], "Castle · 11th century")
        self.assertEqual(r["guide"]["en"][0], "Guide en")
        self.assertNotEqual(r["lisboaGuide"], "Guide es")  # the hand-written guide stays
        self.assertEqual(r["photos"][0]["url"], "./assets/images/monuments/ljubljana/1-1.webp")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_food_guide_lists_and_renders_the_new_city(self):
        make_package(self.package)
        publish_city.apply(self.package, self.preview)
        script = r"""
        const fs=require('fs');const dir=process.argv[1];
        const els=[];function el(tag){const e={tag,children:[],textContent:'',hidden:false,style:{},dataset:{},
          append(...c){this.children.push(...c);},appendChild(c){this.children.push(c);return c;},
          replaceChildren(...c){this.children=c;},get childNodes(){return this.children;},remove(){},insertBefore(){},setAttribute(){},addEventListener(){},querySelector(){return null;},
          get classList(){return {add(){},remove(){},toggle(){}};}};els.push(e);return e;}
        global.window=global;global.sessionStorage={getItem(){return null;},setItem(){}};
        global.document={createElement:el,getElementById:()=>el('div'),createTextNode:t=>({textContent:t}),
          querySelector:()=>null,addEventListener(){}};
        for(const f of ['cities.js','countries.js','food-catalog.js'])eval(fs.readFileSync(dir+'/assets/data/'+f,'utf8'));
        eval(fs.readFileSync(dir+'/assets/js/food-guide.js','utf8'));
        const host=el('div');
        function click(label){const b=els.find(e=>e.tag==='button'&&(e.dataset.name===label||e.textContent===label));if(!b)throw Error('missing button '+label);els.length=0;b.onclick();}
        window.ArchiSpotterFood.render(host,'en');
        click('Slovenia');click('Ljubljana');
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


class MonumentPhotoTests(unittest.TestCase):
    def test_photos_of_a_bot_monument_are_replaced(self):
        import set_monument_photos as s
        tmp = Path(tempfile.mkdtemp())
        try:
            preview = tmp / "preview"
            shutil.copytree(ROOT / "preview" / "assets" / "data", preview / "assets" / "data")
            shutil.copy(ROOT / "preview" / "index.html", preview / "index.html")
            package = tmp / "package"
            package.mkdir()
            make_package(package)
            add_monuments(package)
            publish_city.apply(package, preview)
            info = {"source": "https://commons.wikimedia.org/wiki/File:Sun.jpg", "artist": "Ana", "license": "CC BY 4.0",
                    "licenseUrl": "https://creativecommons.org/licenses/by/4.0"}
            name = s.apply("si|Liubliana", "puente triple", [info, dict(info, artist="Bea")], preview,
                           [b"RIFFaaaaWEBP", b"RIFFbbbbWEBP"])
            self.assertEqual(name, "Puente Triple")
            catalog = (preview / "assets" / "data" / "monument-catalog.js").read_text()
            entry = s.bot_entry(preview / "assets" / "data" / "monument-catalog.js", "si|Liubliana")
            photos = entry["monuments"][1]["photos"]
            self.assertEqual([p["url"] for p in photos], ["./assets/images/monuments/ljubljana/2-1.webp",
                                                          "./assets/images/monuments/ljubljana/2-2.webp"])
            self.assertEqual(photos[1]["artist"], "Bea")
            self.assertEqual((preview / "assets/images/monuments/ljubljana/2-2.webp").read_bytes(), b"RIFFbbbbWEBP")
            self.assertEqual(catalog.count("si|Liubliana"), 1)
            s.apply("si|Liubliana", "Puente Triple", ["keep", dict(info, artist="Cleo")], preview, [b"", b"RIFFccccWEBP"])
            photos = s.bot_entry(preview / "assets" / "data" / "monument-catalog.js", "si|Liubliana")["monuments"][1]["photos"]
            self.assertEqual([p["artist"] for p in photos], ["Ana", "Cleo"])
            self.assertEqual((preview / "assets/images/monuments/ljubljana/2-1.webp").read_bytes(), b"RIFFaaaaWEBP")
            with self.assertRaises(ValueError):
                s.apply("si|Liubliana", "Coliseo", [info], preview, [b"RIFFxxxxWEBP"])
            with self.assertRaises(ValueError):
                s.apply("it|Roma", "Coliseo", [info], preview, [b"RIFFxxxxWEBP"])  # hand-written city
        finally:
            shutil.rmtree(tmp)


class CityCoverTests(unittest.TestCase):
    def test_cover_is_cropped_credited_and_old_ones_removed(self):
        import io
        import city_covers
        from PIL import Image
        tall = io.BytesIO()
        Image.new("RGB", (2000, 3000), "green").save(tall, "JPEG")
        meta = {"Artist": {"value": "Ana"}, "LicenseShortName": {"value": "CC BY-SA 4.0"},
                "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0/"}}

        def get(url):
            if "api.php" in url:
                return json.dumps({"query": {"pages": {"1": {"imageinfo": [{
                    "url": "https://upload.wikimedia.org/a.jpg", "thumburl": "https://upload.wikimedia.org/a.jpg",
                    "width": 2000, "height": 3000, "extmetadata": meta}]}}}}).encode()
            return tall.getvalue()
        tmp = Path(tempfile.mkdtemp())
        try:
            manifest = tmp / "m.json"
            page = "https://commons.wikimedia.org/wiki/File:A.jpg"
            manifest.write_text(json.dumps([{"city": "Milán", "page": page}]))
            (tmp / "assets" / "images" / "cities").mkdir(parents=True)
            (tmp / "assets" / "images" / "cities" / "old.webp").write_bytes(b"old")
            covers = city_covers.run(tmp, True, get, manifest)
            self.assertEqual(covers["Milán"]["url"], "./assets/images/cities/milan.webp")
            self.assertEqual(covers["Milán"]["artist"], "Ana")
            self.assertEqual(Image.open(tmp / "assets/images/cities/milan.webp").size, (1200, 800))
            self.assertFalse((tmp / "assets/images/cities/old.webp").exists())
            self.assertEqual(city_covers.read_data(tmp), covers)
            manifest.write_text(json.dumps([{"city": "Milán", "page": page}, {"city": "Milán", "page": page}]))
            with self.assertRaises(ValueError):
                city_covers.run(tmp, False, get, manifest)
            # A country card photo is written next to the city covers, with its own credit list.
            manifest.write_text(json.dumps([{"city": "Milán", "page": page}, {"country": "it", "page": page}]))
            covers = city_covers.run(tmp, True, get, manifest)
            self.assertEqual(list(covers), ["Milán"])
            countries = city_covers.read_countries(tmp)
            self.assertEqual(countries["it"]["url"], "./assets/images/countries/it.webp")
            self.assertEqual(countries["it"]["artist"], "Ana")
            self.assertTrue((tmp / "assets/images/countries/it.webp").exists())
            self.assertEqual(city_covers.read_data(tmp), covers)
            manifest.write_text(json.dumps([{"city": "Milán", "page": page}]))
            city_covers.run(tmp, True, get, manifest)
            self.assertEqual(city_covers.read_countries(tmp), {})
            self.assertFalse((tmp / "assets/images/countries/it.webp").exists())
            for bad in ([{"country": "Italia", "page": page}], [{"city": "Milán", "country": "it", "page": page}]):
                manifest.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    city_covers.run(tmp, False, get, manifest)
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()


class FlickrCoverTests(unittest.TestCase):
    def answer(self, license_url):
        return lambda url: json.dumps({"title": "Praha", "author_name": "Miquel", "license": "Attribution-ShareAlike License",
                                       "license_url": license_url, "url": "https://live.staticflickr.com/1/2_b.jpg",
                                       "width": 2048, "height": 1365}).encode()

    def test_only_free_licenses_are_accepted(self):
        import set_country_cover as s
        page = "https://www.flickr.com/photos/someone/26463223382"
        info = s.flickr_info(page, self.answer("https://creativecommons.org/licenses/by-sa/2.0/"))
        self.assertEqual((info["artist"], info["source"]), ("Miquel", page))
        for bad in ("https://creativecommons.org/licenses/by-nc-sa/2.0/", "https://creativecommons.org/licenses/by-nd/2.0/", ""):
            with self.assertRaises(ValueError):
                s.flickr_info(page, self.answer(bad))
        with self.assertRaises(ValueError):
            s.flickr_info("https://evil.example/photos/x/1", self.answer("https://creativecommons.org/licenses/by/2.0/"))

    def test_cover_replaces_the_bot_countrys_photo(self):
        import set_country_cover as s
        tmp = Path(tempfile.mkdtemp())
        try:
            preview = tmp / "preview"
            shutil.copytree(ROOT / "preview" / "assets" / "data", preview / "assets" / "data")
            shutil.copy(ROOT / "preview" / "index.html", preview / "index.html")
            package = tmp / "package"
            package.mkdir()
            make_package(package)
            add_monuments(package)
            publish_city.apply(package, preview)
            info = s.flickr_info("https://www.flickr.com/photos/someone/1", self.answer("https://creativecommons.org/licenses/by/2.0/"))
            s.apply("si|Liubliana", info, preview, b"RIFF0000WEBP")
            line = [l for l in (preview / "assets" / "data" / "monument-catalog.js").read_text().splitlines() if "si|Liubliana" in l]
            self.assertEqual(len(line), 1)
            self.assertIn('"countryPhoto": {"url": "./assets/images/countries/si.webp"', line[0])
            self.assertIn('"artist": "Miquel"', line[0])
            with self.assertRaises(ValueError):  # hand-written countries are never touched
                s.apply("pt|Lisboa", info, preview, b"RIFF0000WEBP")
        finally:
            shutil.rmtree(tmp)


class CommonsCoverTests(unittest.TestCase):
    def answer(self, license_url, restrictions=""):
        meta = {"Artist": {"value": "<a href='x'>Ana Foto</a>"}, "LicenseShortName": {"value": "CC BY 2.0"},
                "LicenseUrl": {"value": license_url}, "Restrictions": {"value": restrictions}}
        return lambda url: json.dumps({"query": {"pages": {"1": {"imageinfo": [{
            "url": "https://upload.wikimedia.org/o.jpg", "thumburl": "https://upload.wikimedia.org/t.jpg",
            "width": 4000, "height": 2600, "extmetadata": meta}]}}}}).encode()

    def test_commons_license_comes_from_the_file(self):
        import set_country_cover as s
        page = "https://commons.wikimedia.org/wiki/File:Prague_%286365119737%29.jpg"
        info = s.photo_info(page, self.answer("http://creativecommons.org/licenses/by/2.0"))
        self.assertEqual((info["artist"], info["title"], info["licenseUrl"]),
                         ("Ana Foto", "File:Prague (6365119737).jpg", "https://creativecommons.org/licenses/by/2.0"))
        with self.assertRaises(ValueError):
            s.photo_info(page, self.answer("https://creativecommons.org/licenses/by-nc/2.0"))
        with self.assertRaises(ValueError):
            s.photo_info(page, self.answer("https://creativecommons.org/licenses/by/2.0", restrictions="trademarked"))


class OwnPhotoTests(unittest.TestCase):
    def test_own_photo_is_stored_apart_without_exif(self):
        import io
        import own_photos
        from PIL import Image
        tmp = Path(tempfile.mkdtemp())
        try:
            preview = tmp / "preview"
            (preview / "assets" / "data").mkdir(parents=True)
            (preview / "index.html").write_text('<script src="./assets/data/own-photos.js?v=3"></script>')
            exif = Image.Exif()
            exif[0x010F] = "PhoneMaker"
            source = io.BytesIO()
            Image.new("RGB", (2400, 1800), "red").save(source, "JPEG", exif=exif)
            image = own_photos.to_webp(source.getvalue(), blur=[(0, 0, 100, 100)])
            self.assertNotIn(b"EXIF", image)
            self.assertNotIn(b"PhoneMaker", image)
            self.assertEqual(Image.open(io.BytesIO(image)).size, (1600, 1200))
            first = own_photos.add(preview, "Coliseo", image, 1)
            second = own_photos.add(preview, "Coliseo", image, 3)
            self.assertEqual((first, second), ("./assets/images/monuments/own/coliseo-1.webp",
                                               "./assets/images/monuments/own/coliseo-2.webp"))
            self.assertEqual([e["at"] for e in own_photos.read(preview)["Coliseo"]], [1, 3])
            self.assertIn("own-photos.js?v=5", (preview / "index.html").read_text())
            with self.assertRaises(ValueError):
                own_photos.to_webp(source.getvalue(), blur=[(0, 0, 9999, 10)])
            with self.assertRaises(ValueError):
                own_photos.add(preview, "Coliseo", b"JPEG", 0)
        finally:
            shutil.rmtree(tmp)

    def test_gallery_merge_puts_own_photos_in_place(self):
        script = (ROOT / "preview" / "assets" / "js" / "own-photos.js").read_text()
        code = ("global.window={ArchiSpotterPhotoPairs:{A:[{url:'a1'},{url:'a2'}]},ArchiSpotterOwnPhotos:{"
                "A:[{url:'o2',at:9},{url:'o1',at:0},{url:'a1',at:1}],B:[{url:'b',at:2}]}};" + script +
                "console.log(JSON.stringify([window.ArchiSpotterPhotoPairs.A.map(p=>p.url),"
                "window.ArchiSpotterPhotoPairs.B.map(p=>p.url),window.ArchiSpotterPhotoPairs.A[0].artist]))")
        out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), [["o1", "a1", "a2", "o2"], ["b"], "Dimmi"])


class ManualMonumentPhotoTests(unittest.TestCase):
    def test_photos_for_a_hand_added_monument(self):
        import set_monument_photos as s
        tmp = Path(tempfile.mkdtemp())
        try:
            preview = tmp / "preview"
            shutil.copytree(ROOT / "preview" / "assets" / "data", preview / "assets" / "data")
            shutil.copy(ROOT / "preview" / "index.html", preview / "index.html")
            before = int(re.search(r"manual-monuments\.js\?v=(\d+)", (preview / "index.html").read_text())[1])
            info = {"source": "https://commons.wikimedia.org/wiki/File:Arco.jpg", "artist": "Ana", "license": "CC BY 4.0",
                    "licenseUrl": "https://creativecommons.org/licenses/by/4.0"}
            name = s.apply("it|Roma|manual", "arch of constantine", [info], preview, [b"RIFFaaaaWEBP"])
            self.assertEqual(name, "Arco de Constantino")
            catalog, mark = s.target(preview, "it|Roma|manual")
            photos = s.read_entry(catalog, "it|Roma|manual", mark)["monuments"][0]["photos"]
            self.assertEqual(photos[0]["url"], "./assets/images/monuments/manual/roma/1-1.webp")
            self.assertEqual((preview / "assets/images/monuments/manual/roma/1-1.webp").read_bytes(), b"RIFFaaaaWEBP")
            self.assertEqual(catalog.read_text().count("it|Roma|manual"), 1)
            self.assertIn(f"manual-monuments.js?v={before + 1}", (preview / "index.html").read_text())
            with self.assertRaises(ValueError):  # the bot catalog has no such key
                s.apply("it|Roma", "Arco de Constantino", [info], preview, [b"RIFFaaaaWEBP"])
        finally:
            shutil.rmtree(tmp)


class SplashPhotoTests(unittest.TestCase):
    def test_wide_photo_is_cropped_and_listed(self):
        import io
        import splash_photos
        from PIL import Image
        wide = io.BytesIO()
        Image.new("RGB", (4000, 2000), "blue").save(wide, "JPEG")
        meta = {"Artist": {"value": "Ana"}, "LicenseShortName": {"value": "CC BY 4.0"},
                "LicenseUrl": {"value": "https://creativecommons.org/licenses/by/4.0/"}}

        def get(url):
            if "api.php" in url:
                return json.dumps({"query": {"pages": {"1": {"imageinfo": [{
                    "url": "https://upload.wikimedia.org/a.jpg", "thumburl": "https://upload.wikimedia.org/a.jpg",
                    "width": 4000, "height": 2000, "extmetadata": meta}]}}}}).encode()
            return wide.getvalue()
        tmp = Path(tempfile.mkdtemp())
        try:
            manifest = tmp / "m.json"
            manifest.write_text(json.dumps([
                {"label": ["Uno", "One", "Uno"], "page": "https://commons.wikimedia.org/wiki/File:A.jpg", "focus": 0.2},
                {"label": ["Dos", "Two", "Due"], "image": "https://images.unsplash.com/x", "source": "https://unsplash.com/photos/x",
                 "artist": "Bea", "license": "Unsplash License", "licenseUrl": "https://unsplash.com/license"}]))
            (tmp / "assets" / "images" / "splash").mkdir(parents=True)
            (tmp / "assets" / "data").mkdir(parents=True)
            (tmp / "assets" / "images" / "splash" / "07.webp").write_bytes(b"old")
            photos = splash_photos.run(tmp, True, get, manifest)
            self.assertEqual([p["url"] for p in photos], ["./assets/images/splash/01.webp", "./assets/images/splash/02.webp"])
            self.assertEqual(Image.open(tmp / "assets/images/splash/01.webp").size, (960, 1600))
            self.assertFalse((tmp / "assets/images/splash/07.webp").exists())
            self.assertIn('"artist": "Bea"', (tmp / "assets/data/splash.js").read_text())
            manifest.write_text(json.dumps([{"label": ["Uno", "One"], "page": "https://commons.wikimedia.org/wiki/File:A.jpg"}]))
            with self.assertRaises(ValueError):
                splash_photos.run(tmp, False, get, manifest)
        finally:
            shutil.rmtree(tmp)
