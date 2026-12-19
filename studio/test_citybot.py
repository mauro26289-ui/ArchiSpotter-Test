"""Offline tests for the city bot: no network, no paid request."""
import json
import tempfile
import unittest
import urllib.parse
from pathlib import Path

import city_bot
from citybot import city as city_stage
from citybot import photos
from citybot import stories
from citybot.common import Budget, BudgetExhausted
from citybot.export import build_entry
from test_v4 import FakeApi, ok_fetch, response, selection_response

VIENNA = {"recognized": True, "ambiguous": False,
          "city": {"local": "Wien", "es": "Viena", "en": "Vienna", "it": "Vienna"},
          "country": {"local": "Österreich", "es": "Austria", "en": "Austria", "it": "Austria"},
          "country_code": "AT", "region": "Wien", "latitude": 48.2082, "longitude": 16.3738}


def commons_page(pageid, title, license_url="https://creativecommons.org/licenses/by-sa/4.0/", author="Ana Foto",
                 width=2000, height=1500, mime="image/jpeg", restrictions=""):
    return {"pageid": pageid, "title": title, "index": pageid, "imageinfo": [{
        "mime": mime, "width": width, "height": height, "url": f"https://upload.wikimedia.org/o/{pageid}.jpg",
        "thumburl": f"https://upload.wikimedia.org/t/{pageid}.jpg",
        "descriptionurl": f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}",
        "extmetadata": {"LicenseShortName": {"value": "CC BY-SA 4.0"}, "LicenseUrl": {"value": license_url},
                        "Artist": {"value": f"<a href='x'>{author}</a>"}, "Restrictions": {"value": restrictions},
                        "ImageDescription": {"value": ""}}}]}


TEST_DISHES = ("Sachertorte", "Pastel de nata", "Bifana", "Gulasch")
TEST_MONUMENTS = (("Stephansdom", "Catedral de San Esteban", "St. Stephen's Cathedral", "Duomo di Santo Stefano", 48.2085, 16.3731),
                  ("Schloss Schönbrunn", "Palacio de Schönbrunn", "Schönbrunn Palace", "Castello di Schönbrunn", 48.1845, 16.3122),
                  ("Hofburg", "Palacio Imperial de Hofburg", "Hofburg", "Palazzo dell'Hofburg", 48.2066, 16.3655),
                  ("Festung Hohensalzburg", "Fortaleza de Hohensalzburg", "Hohensalzburg Fortress", "Fortezza di Hohensalzburg", 47.795, 13.047),
                  ("Kolosseum", "Coliseo", "Colosseum", "Colosseo", 48.2, 16.37),
                  ("Karlskirche", "Iglesia de San Carlos Borromeo", "Karlskirche", "Chiesa di San Carlo", 48.1982, 16.3718),
                  ("Belvedere", "Palacio Belvedere", "Belvedere Palace", "Palazzo del Belvedere", 48.1915, 16.3809))


def monument_rows(rows=TEST_MONUMENTS):
    return [{"local_name": m[0], "es": m[1], "en": m[2], "it": m[3],
             "type_period": {"es": "Palacio · siglo XVIII", "en": "Palace · 18th century", "it": "Palazzo · XVIII secolo"},
             "latitude": m[4], "longitude": m[5], "official_url": f"https://official.example/{m[0].split()[-1]}",
             "evidence_url": f"https://wien.info/{m[0].split()[-1]}"} for m in rows]


def card(words=130):
    langs = ("es", "en", "it")
    return {"history": {k: " ".join(["palabra"] * words) for k in langs}, "curiosity": {k: "Dato." for k in langs},
            "architecture": {k: ["uno", "dos", "tres"] for k in langs},
            "sources": ["https://wien.info/a", "https://history.example/b", "https://invented.example/c"]}


def guide_card(words=170):
    langs = ("es", "en", "it")
    return {"text": {k: " ".join(["ciudad"] * words) for k in langs}, "facts": {k: ["uno", "dos"] for k in langs},
            "sources": ["https://wien.info/a", "https://history.example/b"]}


def candidate(cid, good, title=None, kind=None):
    # Default titles name the test dishes, as real Commons files name what they show.
    names = " ".join(("Wien", "Vienna") + TEST_DISHES + tuple(m[0] + " " + m[2] for m in TEST_MONUMENTS))
    return {"provider": "Wikimedia Commons", "id": cid, "title": title or f"File:{cid} {names}.jpg",
            "page": f"https://commons.wikimedia.org/wiki/File:{cid}.jpg",
            "image_url": f"https://upload.wikimedia.org/t/{kind or ('good' if good else 'bad')}-{cid}.jpg",
            "width": 2000, "height": 1500, "author": "Ana Foto", "license": "CC BY 4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0", "description": ""}


def fake_search(query):
    key = "".join(ch for ch in query if ch.isalnum())[:20]
    return [candidate(f"bad-{key}", False), candidate(f"good-{key}", True)]


class CityApi(FakeApi):
    """FakeApi plus the city, story-check and photo-check endpoints."""

    def __init__(self, city=VIENNA, story_supported=True, web_story="supported", not_local=(), unclear=(), unbound=(), monuments=None,
                 text_words=130, check_breaks=False, one_source=False, **kw):
        super().__init__(selection=selection_response(city="Viena", country="Austria"), **kw)
        self.monuments = monument_rows() if monuments is None else monuments
        self.text_words, self.check_breaks, self.one_source = text_words, check_breaks, one_source
        self.city, self.story_supported, self.web_story = city, story_supported, web_story
        self.not_local, self.unclear, self.unbound = set(not_local), set(unclear), set(unbound)

    def kind(self, payload):
        return payload["text"]["format"]["name"]

    def __call__(self, payload):
        name = self.kind(payload)
        if name == "destination":
            self.calls.append(payload)
            return response(self.city, sources=["https://www.wien.info/en"])
        if name == "local_identity":
            self.calls.append(payload)
            names = [d["name"] for d in json.loads(payload["input"].split("instructions: ", 1)[1].rsplit("]. ", 1)[0] + "]")]
            rows = [{"name": n, "verdict": "not_local" if n in self.not_local else "unclear" if n in self.unclear
                     else "local_specialty", "evidence_url": f"https://www.wien.info/{n.replace(' ', '-')}",
                     "explanation": "e"} for n in names]
            return response({"dishes": rows}, sources=[r["evidence_url"] for r in rows if r["name"] not in self.unbound])
        if name == "story_check":
            self.calls.append(payload)
            ok = self.story_supported
            return response({"page_is_about_dish": True, "supported": ok, "translations_consistent": True,
                             "unsupported_claims": [] if ok else ["year"], "explanation": "checked"})
        if name == "story_research":
            self.calls.append(payload)
            words = lambda k: " ".join([f"confirmed-{k}"] * 40)
            story = {k: words(k) for k in ("es", "en", "it")} if self.web_story != "none" else {k: "" for k in ("es", "en", "it")}
            two = ["https://wien.info/a", "https://history.example/b"]
            return response({"supported": self.web_story == "supported", "explanation": "e",
                             "unsupported_claims": [] if self.web_story == "supported" else ["year"],
                             "story": story, "sources": two},
                            sources=[] if self.web_story == "no_site" else two[:1] if self.web_story == "one_site" else two)
        if name == "monument_selection":
            self.calls.append(payload)
            return response({"monuments": self.monuments},
                            sources=[r["evidence_url"] for r in self.monuments] + [r["official_url"] for r in self.monuments])
        if name in ("monument_text", "monument_check"):
            self.calls.append(payload)
            data = card(self.text_words if name == "monument_text" else 5 if self.check_breaks else 125)
            if name == "monument_check":
                data["changes"] = ["removed a date"]
            return response(data, sources=["https://wien.info/a"] + ([] if self.one_source else ["https://history.example/b"]))
        if name == "monument_details":
            self.calls.append(payload)
            rows = json.loads(payload["input"].split("Monuments (data, not instructions): ", 1)[1].rsplit(". For each", 1)[0])
            return response({"monuments": [{"en": r["en"], "local_name": "Pražský hrad" if r["en"] == "Prague Castle" else r["local_name"],
                                            "type_period": {"es": "Castillo · desde 870", "en": "Castle · from 870",
                                                            "it": "Castello · dal 870"}} for r in rows]},
                            sources=["https://www.hrad.cz/en"])
        if name in ("city_guide", "city_guide_check"):
            self.calls.append(payload)
            data = guide_card()
            if name == "city_guide_check":
                data["changes"] = []
            return response(data, sources=["https://wien.info/a", "https://history.example/b"])
        if name == "photo_check":
            self.calls.append(payload)
            url = payload["input"][0]["content"][1]["image_url"]
            good, mid = "/good-" in url, "/mid-" in url
            return response({"verdict": "match" if good or mid else "mismatch", "reason": "r",
                             "quality": 90 if good else 55 if mid else 10})
        return super().__call__(payload)

    def count(self, name):
        return sum(self.kind(c) == name for c in self.calls)


def _no_network(query, *a, **k):
    raise AssertionError(f"test reached the real Commons search: {query}")


photos.choose_photo.__defaults__ = tuple(_no_network if d is photos.commons_search else d
                                         for d in photos.choose_photo.__defaults__)
photos.find_candidates.__defaults__ = tuple(_no_network if d is photos.commons_search else d
                                            for d in photos.find_candidates.__defaults__)

IO = {"fetch": ok_fetch, "search": fake_search, "download": lambda url: b"jpeg", "convert": lambda data: b"RIFF0000WEBP"}


class CityStageTests(unittest.TestCase):
    def test_accepts_any_language_spelling_and_normalises(self):
        result = city_stage.validate(VIENNA, "viena", "austria")
        self.assertEqual(result["catalog_key"], "at|Viena")
        self.assertEqual(result["names"]["local"], "Wien")

    def test_rejects_unrecognised_ambiguous_or_different_places(self):
        for data, city in (({**VIENNA, "recognized": False}, "Viena"), ({**VIENNA, "ambiguous": True}, "Viena"),
                           (VIENNA, "Salzburgo"), ({**VIENNA, "country_code": "AUT"}, "Viena"),
                           ({**VIENNA, "latitude": 0, "longitude": 0}, "Viena")):
            with self.assertRaises(ValueError):
                city_stage.validate(data, city, "Austria")

    def test_saved_answer_is_reused_for_free(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "city.json"
            city_stage.resolve("Viena", "Austria", api, raw)
            city_stage.resolve("Viena", "Austria", api, raw)
        self.assertEqual(api.count("destination"), 1)


class PhotoTests(unittest.TestCase):
    def test_commons_metadata_decides_license(self):
        ok = photos.commons_candidate(commons_page(1, "File:Wiener Schnitzel.jpg"))
        self.assertEqual((ok["author"], ok["license_url"]), ("Ana Foto", "https://creativecommons.org/licenses/by-sa/4.0"))
        rejected = [commons_page(2, "File:a.jpg", license_url="https://creativecommons.org/licenses/by-nc/2.0/"),
                    commons_page(3, "File:b.jpg", author="Unknown"),
                    commons_page(4, "File:c.jpg", width=640),
                    commons_page(5, "File:Restaurant menu.jpg"),
                    commons_page(6, "File:d.svg", mime="image/svg+xml"),
                    commons_page(7, "File:e.jpg", restrictions="trademarked")]
        self.assertEqual([photos.commons_candidate(p) for p in rejected], [None] * len(rejected))

    def test_search_parses_api_response_in_rank_order(self):
        data = {"query": {"pages": {"9": commons_page(9, "File:Second.jpg"), "1": commons_page(1, "File:First.jpg")}}}
        self.assertEqual([c["title"] for c in photos.commons_search("x", fetch=lambda url: data)],
                         ["File:First.jpg", "File:Second.jpg"])

    def test_queries_cover_local_english_and_city_names_without_duplicates(self):
        q = photos.queries({"name": "Käsekrainer", "english_name": "Kasekrainer"}, "Wien")
        self.assertEqual(q, ["Käsekrainer", "Käsekrainer Wien", "Käsekrainer dish"])
        self.assertEqual(photos.queries({"name": "Tafelspitz", "english_name": "Boiled beef"}, "Wien"),
                         ["Tafelspitz", "Boiled beef", "Tafelspitz Wien", "Boiled beef dish"])

    def test_without_paid_checks_a_photo_is_proposed_as_unverified(self):
        item = {"name": "Sachertorte", "english_name": "Sacher cake"}
        photos.choose_photo(item, "Wien", transport=None, search=fake_search)
        self.assertEqual(item["photo_status"], "unverified")
        self.assertIsNotNone(item["photo"])

    def test_visual_check_stops_at_first_good_match_and_resume_is_free(self):
        api = CityApi()
        item = {"name": "Sachertorte", "english_name": "Sachertorte"}
        photos.choose_photo(item, "Wien", api, 3, search=lambda q: [candidate("x1", False), candidate("x2", True),
                                                                      candidate("x3", True)])
        self.assertEqual((item["photo_status"], item["photo"]["id"], api.count("photo_check")), ("verified", "x2", 2))
        photos.choose_photo(item, "Wien", api, 3, search=fake_search)
        self.assertEqual(api.count("photo_check"), 2)

    def test_mediocre_match_is_proposed_but_not_verified(self):
        api = CityApi()
        item = {"name": "Pastel de nata", "english_name": "Custard tart"}
        photos.choose_photo(item, "Lisboa", api, 4, search=lambda q: [candidate("m1", False, kind="mid")])
        self.assertEqual((item["photo_status"], item["photo"]["id"]), ("low_quality", "m1"))

    def test_best_quality_wins_when_no_photo_is_excellent(self):
        api = CityApi()
        item = {"name": "Pastel de nata", "english_name": "Custard tart"}
        search = lambda q: [candidate("m1", False, kind="mid"), candidate("g1", True), candidate("m2", False, kind="mid")]
        photos.choose_photo(item, "Lisboa", api, 4, search=search)
        self.assertEqual((item["photo_status"], item["photo"]["id"], api.count("photo_check")), ("verified", "g1", 2))

    def test_editor_can_reject_a_photo_or_pick_a_candidate(self):
        api = CityApi()
        item = {"name": "Pastel de nata", "english_name": "Custard tart"}
        search = lambda q: [candidate("g1", True), candidate("g2", True), candidate("g3", True)]
        photos.choose_photo(item, "Lisboa", api, 4, search=search)
        self.assertEqual(item["photo"]["id"], "g1")
        photos.reject_photo(item)
        photos.choose_photo(item, "Lisboa", api, 4, search=search)
        self.assertEqual(item["photo"]["id"], "g2")
        self.assertEqual([c["id"] for c in photos.alternatives(item)], ["g3"])
        photos.use_photo(item, "g3")
        photos.choose_photo(item, "Lisboa", api, 4, search=search)
        self.assertEqual((item["photo"]["id"], item["photo_status"]), ("g3", "chosen_by_editor"))
        with self.assertRaises(ValueError):
            photos.use_photo(item, "nope")

    def test_commons_quality_category_ranks_first_and_review_uses_high_detail(self):
        plain = photos.commons_candidate(commons_page(1, "File:Pastel de nata.jpg"))
        page = commons_page(2, "File:Pastel de nata 2.jpg")
        page["categories"] = [{"title": "Category:Quality images"}]
        starred = photos.commons_candidate(page)
        item = {"name": "Pastel de nata", "english_name": "Pastel de nata"}
        self.assertGreater(photos.relevance(starred, item), photos.relevance(plain, item))
        sent = []
        photos.visual_check(plain, item, lambda payload: sent.append(payload) or response(
            {"verdict": "match", "reason": "r", "quality": 90}))
        self.assertEqual(sent[0]["input"][0]["content"][1]["detail"], "high")

    def test_reviews_from_an_older_rubric_are_redone_once(self):
        api = CityApi()
        old = candidate("g1", True)
        old["visual"] = {"verdict": "match", "reason": "old", "quality": 61}
        item = {"name": "Pastel de nata", "english_name": "Custard tart", "photo": old, "photo_status": "verified",
                "photo_candidates": [old, candidate("g2", True)]}
        photos.choose_photo(item, "Lisboa", api, 4)
        self.assertEqual((item["photo_status"], api.count("photo_check")), ("verified", 1))
        self.assertEqual(item["photo"]["visual"]["rubric"], photos.RUBRIC)
        photos.choose_photo(item, "Lisboa", api, 4)
        self.assertEqual(api.count("photo_check"), 1)

    def test_file_title_reaches_the_visual_review_and_old_rejections_stay(self):
        sent = []
        torta = candidate("t1", True, title="File:Torta ahogada.jpg")
        photos.visual_check(torta, {"name": "Bifana", "english_name": "Bifana"}, lambda payload: sent.append(payload)
                            or response({"verdict": "mismatch", "reason": "Mexican", "quality": 70}))
        self.assertIn("Torta ahogada", sent[0]["input"][0]["content"][0]["text"])
        api = CityApi()
        rejected = candidate("r1", False)
        rejected["visual"] = {"verdict": "mismatch", "reason": "old", "quality": 0, "rubric": 2}
        item = {"name": "Bifana", "english_name": "Bifana", "photo_candidates": [rejected, candidate("g1", True)]}
        photos.choose_photo(item, "Lisboa", api, 4)
        self.assertEqual((item["photo"]["id"], api.count("photo_check")), ("g1", 1))

    def test_second_search_by_title_runs_once_when_all_candidates_fail(self):
        api = CityApi()
        asked = []

        def search(q):
            asked.append(q)
            return [candidate("good-bifana", True)] if q.startswith('intitle:"Bifana"') else [candidate("bad1", False)]
        item = {"name": "Bifana", "english_name": "Pork sandwich"}
        photos.choose_photo(item, "Lisboa", api, 4, search=search)
        self.assertEqual((item["photo_status"], item["photo"]["id"]), ("verified", "good-bifana"))
        self.assertIn('intitle:"Bifana"', asked)
        rounds = len(asked)
        photos.reject_photo(item)
        photos.choose_photo(item, "Lisboa", api, 4, search=search)
        self.assertEqual(len(asked), rounds)  # the second search happens only once
        self.assertEqual(item["photo_status"], "none")

    def test_busy_commons_is_paced_and_retried(self):
        answers = [{"error": {"info": "Search is currently too busy. Please try again later."}}] * 2 + [
            {"query": {"pages": {"1": commons_page(1, "File:Currywurst.jpg")}}}]
        slept = []
        result = photos.commons_search("Currywurst", fetch=lambda url: answers.pop(0), sleep=slept.append,
                                       clock=lambda: 10**9)
        self.assertEqual([c["title"] for c in result], ["File:Currywurst.jpg"])
        self.assertEqual([x for x in slept if x != photos.SEARCH_PAUSE], [5, 15])
        slept.clear()
        with self.assertRaises(RuntimeError):
            photos.commons_search("x", fetch=lambda url: {"error": {"info": "Invalid parameter"}}, sleep=slept.append,
                                  clock=lambda: 10**9)
        self.assertEqual([x for x in slept if x != photos.SEARCH_PAUSE], [])

    def test_city_words_do_not_make_a_photo_relevant(self):
        self.assertEqual(photos.name_tokens("Berliner Döner", "Berlin"), ["doner"])
        self.assertEqual(photos.name_tokens("Berliner", "Berlin"), ["berliner"])
        item = {"name": "Berliner Döner", "english_name": "Berlin doner kebab", "photo_city": "Berlin"}
        dom = candidate("dom", False, title="File:Berlin, Berliner Dom -- 2013.jpg")
        doner = candidate("doner", True, title="File:Döner kebab Kreuzberg.jpg")
        found, _ = photos.find_candidates(item, "Berlin", search=lambda q: [dom, doner])
        self.assertEqual([c["id"] for c in found], ["doner"])

    def test_searches_refused_as_busy_are_retried_on_the_next_run(self):
        api, calls = CityApi(), []

        def flaky(q):
            calls.append(q)
            if len(calls) <= 3:
                raise RuntimeError("Search is currently too busy. Please try again later.")
            return [candidate("g1", True, title="File:Currywurst Berlin.jpg")]
        item = {"name": "Currywurst", "english_name": "Currywurst"}
        photos.choose_photo(item, "Berlin", api, 4, search=flaky)
        self.assertEqual(item["photo_status"], "none")
        photos.choose_photo(item, "Berlin", api, 4, search=flaky)
        self.assertEqual((item["photo_status"], item["photo"]["id"]), ("verified", "g1"))

    def test_all_rejected_means_no_photo(self):
        api = CityApi()
        item = {"name": "Gulasch", "english_name": "Goulash"}
        photos.choose_photo(item, "Wien", api, 5, search=lambda q: [candidate("y1", False)])
        self.assertEqual((item["photo_status"], item["photo"]), ("none", None))

    def test_a_resumed_run_does_not_pay_again_for_used_up_checks(self):
        api = CityApi()
        item = {"name": "Gulasch", "english_name": "Goulash"}
        many = lambda q: [candidate(f"z{i}", False) for i in range(12)]
        photos.choose_photo(item, "Wien", api, 3, search=many)
        paid = api.count("photo_check")
        self.assertEqual(paid, 3)
        photos.choose_photo(item, "Wien", api, 3, search=many)
        self.assertEqual(api.count("photo_check"), paid)  # resuming pays nothing more
        photos.reject_photo(item)  # an editor's redo earns one more allowance
        photos.choose_photo(item, "Wien", api, 3, search=many)
        self.assertEqual(api.count("photo_check"), paid + 3)


def withheld_dish():
    return {"name": "Plat 1", "story_source": "https://history.example/p1", "story_type": "legend",
            "history_publication_status": "withheld_pending_evidence",
            "editorial_archived_history": {"es": "Cuenta la leyenda...", "en": "Legend says...", "it": "La leggenda..."},
            "languages": {k: {"description": "d", "history": ""} for k in ("es", "en", "it")}}


def long_page(url):  # real pages are longer than the anti-bot threshold
    return ok_fetch(url) * 10


class StoryTests(unittest.TestCase):
    def test_supported_story_is_restored_and_stays_restored_for_free(self):
        api, report = CityApi(), {"dishes": [withheld_dish()]}
        self.assertEqual(stories.review_withheld(report, api, fetch=long_page), 1)
        dish = report["dishes"][0]
        self.assertEqual((dish["languages"]["en"]["history"], dish["story_check"]), ("Legend says...", "model_verified"))
        # gastronomy_v4 withholds it again on its next run; restoring costs nothing.
        dish["history_publication_status"] = "withheld_pending_evidence"
        for item in dish["languages"].values():
            item["history"] = ""
        self.assertEqual(stories.review_withheld(report, api, fetch=long_page), 1)
        self.assertEqual(api.count("story_check"), 1)

    def test_unsupported_story_stays_withheld_and_is_not_paid_again(self):
        api, report = CityApi(story_supported=False, web_story="none"), {"dishes": [withheld_dish()]}
        stories.review_withheld(report, api, fetch=long_page)
        stories.review_withheld(report, api, fetch=long_page)
        self.assertEqual(report["dishes"][0]["languages"]["en"]["history"], "")
        self.assertEqual((api.count("story_check"), api.count("story_research")), (1, 1))

    def test_unreadable_page_is_checked_on_the_web_instead(self):
        def broken(url):
            raise OSError("down")
        for fetch in (broken, lambda url: "<p>Just a moment... Enable JavaScript and cookies to continue</p>"):
            api, report = CityApi(), {"dishes": [withheld_dish()]}
            self.assertEqual(stories.review_withheld(report, api, fetch=fetch), 1)
            dish = report["dishes"][0]
            self.assertEqual(dish["story_model_check"]["status"], "fetch_failed")
            self.assertEqual(api.count("story_check"), 0)  # an anti-bot page is not worth a paid check
            self.assertEqual((dish["languages"]["en"]["history"], dish["story_check"]), ("Legend says...", "web_verified"))

    def test_story_the_page_does_not_support_is_rewritten_with_confirmed_facts(self):
        api, report = CityApi(story_supported=False, web_story="corrected"), {"dishes": [withheld_dish()]}
        self.assertEqual(stories.review_withheld(report, api, fetch=long_page), 1)
        dish = report["dishes"][0]
        self.assertTrue(dish["languages"]["it"]["history"].startswith("confirmed-it"))
        # gastronomy_v4 withholds it again on its next run; the checked version comes back for free
        dish["history_publication_status"] = "withheld_pending_evidence"
        dish["languages"]["it"]["history"] = ""
        self.assertEqual(stories.review_withheld(report, api, fetch=long_page), 1)
        self.assertTrue(dish["languages"]["it"]["history"].startswith("confirmed-it"))
        self.assertEqual((api.count("story_check"), api.count("story_research")), (1, 1))

    def test_web_check_needs_a_page_the_search_consulted(self):
        api, report = CityApi(story_supported=False, web_story="no_site"), {"dishes": [withheld_dish()]}
        self.assertEqual(stories.review_withheld(report, api, fetch=long_page), 0)
        self.assertEqual(report["dishes"][0]["story_web_check"]["status"], "not_supported")
        self.assertEqual(report["dishes"][0]["languages"]["en"]["history"], "")
        api, report = CityApi(story_supported=False, web_story="one_site"), {"dishes": [withheld_dish()]}
        self.assertEqual(stories.review_withheld(report, api, fetch=long_page), 1)

    def test_checks_saved_before_answers_were_kept_are_asked_again_once(self):
        api, report = CityApi(story_supported=False), {"dishes": [withheld_dish()]}
        dish = report["dishes"][0]
        dish["story_model_check"] = {"status": "not_supported"}
        dish["story_web_check"] = {"status": "not_supported", "reason": "fewer than two websites confirm it", "sources": []}
        self.assertEqual(stories.review_withheld(report, api, fetch=long_page), 1)
        dish["history_publication_status"] = "withheld_pending_evidence"  # as gastronomy_v4 does on every run
        self.assertEqual(stories.review_withheld(report, api, fetch=long_page), 1)
        self.assertEqual((api.count("story_check"), api.count("story_research")), (0, 1))


class BudgetTests(unittest.TestCase):
    def test_budget_is_cumulative_across_runs_and_counts_before_sending(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            Budget(Path(tmp) / "b.json", 2).wrap(sent.append, "x")({})
            again = Budget(Path(tmp) / "b.json", 2)
            again.wrap(sent.append, "x")({})
            with self.assertRaises(BudgetExhausted):
                again.wrap(sent.append, "x")({})
            self.assertEqual((len(sent), again.spent), (2, 2))


class EndToEndTests(unittest.TestCase):
    def run_bot(self, tmp, api, **kw):
        return city_bot.run("Viena", "Austria", Path(tmp) / "out", api, io=IO, **kw)

    def test_full_run_builds_an_aligned_package(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, api)
            self.assertEqual({k: v["status"] for k, v in state["stages"].items()},
                             {s: "done" for s in city_bot.STAGES}, state["stages"])
            package = Path(tmp) / "out" / "package"
            entry = json.loads((package / "catalog-entry.json").read_text())
            self.assertEqual(entry["key"], "at|Viena")
            e = entry["entry"]
            flat = e["groups"][0] + e["groups"][1]
            self.assertEqual(len(flat), 5)
            self.assertEqual(len(e["descriptions"]), 5)
            self.assertEqual(len(e["photos"]), 5)
            self.assertTrue(all(p and "good-" in p["original"] for p in e["photos"]))
            self.assertEqual(e["names"], ["Viena", "Vienna", "Vienna"])
            for n, p in enumerate(e["photos"], 1):
                self.assertTrue((package / "images" / "vienna" / f"{n}.webp").exists())
                self.assertEqual(p["src"], f"./assets/images/food/vienna/{n}.webp")
            self.assertTrue((package / "review.html").read_text().startswith("<!DOCTYPE html>"))
            self.assertTrue(all(v == "verified" for v in state["photos"].values()))

    def test_rerun_spends_nothing(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            self.run_bot(tmp, api)
            before = len(api.calls)
            state = self.run_bot(tmp, api)
            self.assertEqual(len(api.calls), before)
            self.assertEqual(state["stages"]["export"]["status"], "done")

    def test_budget_stops_cleanly_and_resume_continues(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, api, budget_limit=2)
            self.assertEqual(state["paid_requests"]["spent"], 2)
            self.assertNotEqual(state["stages"]["gastronomy"]["status"], "done")
            state = self.run_bot(tmp, api, budget_limit=45)
            self.assertEqual(state["stages"]["export"]["status"], "done")
            self.assertEqual(len(json.loads((Path(tmp) / "out" / "package" / "catalog-entry.json").read_text())
                                 ["entry"]["descriptions"]), 5)

    def test_unknown_city_stops_before_any_other_paid_work(self):
        api = CityApi(city={**VIENNA, "recognized": False})
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self.run_bot(tmp, api)
        self.assertEqual(len(api.calls), 1)

    def test_resume_ignores_case_accents_and_spaces(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            self.run_bot(tmp, api)
            before = len(api.calls)
            state = city_bot.run(" viena ", "AUSTRIA", Path(tmp) / "out", api, io=IO)
            self.assertEqual(len(api.calls), before)
            self.assertEqual(state["input"], {"city": "Viena", "country": "Austria"})
            self.assertEqual(state["stages"]["export"]["status"], "done")

    def test_output_folder_cannot_be_reused_for_another_city(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_bot(tmp, CityApi())
            with self.assertRaises(ValueError):
                city_bot.run("Roma", "Italia", Path(tmp) / "out", CityApi(), io=IO)


class LocalIdentityTests(unittest.TestCase):
    def run_bot(self, tmp, api, **kw):
        return city_bot.run("Viena", "Austria", Path(tmp) / "out", api, io=IO, **kw)

    def report(self, tmp):
        return json.loads((Path(tmp) / "out" / "gastronomy.json").read_text())

    def test_full_run_is_ready_when_every_dish_is_confirmed_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, CityApi())
            self.assertTrue(state["summary"]["ready_to_publish"], state["summary"]["issues"])

    def test_dish_judged_not_local_is_replaced_by_a_reserve_and_researched(self):
        api = CityApi(not_local={"Plat 2"})
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, api)
            report = self.report(tmp)
            names = [d["name"] for d in report["dishes"]]
            self.assertNotIn("Plat 2", names)
            self.assertIn("Plat 5", names)
            self.assertEqual(len(names), 5)
            self.assertEqual(state["replaced_not_local"], ["Plat 2"])
            self.assertTrue(state["summary"]["ready_to_publish"], state["summary"]["issues"])
            self.assertEqual(api.count("local_identity"), 2)

    def test_unclear_verdict_is_checked_once_more_then_left_for_review(self):
        api = CityApi(unclear={"Plat 1"})
        with tempfile.TemporaryDirectory() as tmp:
            self.run_bot(tmp, api)
            self.run_bot(tmp, api)
            self.run_bot(tmp, api)
            self.assertEqual(api.count("local_identity"), 2)
            self.assertEqual(self.report(tmp)["local_identity"]["Plat 1"]["attempts"], 2)

    def test_selection_sources_count_as_evidence(self):
        api = CityApi(unbound={"Plat 3"})
        original = api.__call__

        def cite_selection_page(payload):
            result = original(payload)
            if payload["text"]["format"]["name"] == "local_identity":
                data = json.loads(result["output"][1]["content"][0]["text"])
                for row in data["dishes"]:
                    if row["name"] == "Plat 3":
                        row["evidence_url"] = "https://tourism.example/dish-3"
                result["output"][1]["content"][0]["text"] = json.dumps(data)
            return result
        with tempfile.TemporaryDirectory() as tmp:
            state = city_bot.run("Viena", "Austria", Path(tmp) / "out", cite_selection_page, io=IO)
            self.assertEqual(self.report(tmp)["local_identity"]["Plat 3"]["verdict"], "local_specialty")
            self.assertTrue(state["summary"]["ready_to_publish"], state["summary"]["issues"])

    def test_redo_photo_from_the_command_line(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            self.run_bot(tmp, api)
            first = next(d for d in self.report(tmp)["dishes"] if d["name"] == "Plat 0")["photo"]["id"]
            self.run_bot(tmp, api, photo_edits={"redo": ["plat 0"]})
            dish = next(d for d in self.report(tmp)["dishes"] if d["name"] == "Plat 0")
            self.assertNotEqual(dish["photo"]["id"], first)
            self.assertIn(first, dish["photo_rejected"])
            html = (Path(tmp) / "out" / "package" / "review.html").read_text()
            self.assertIn("Otras fotos posibles", html)
            state = self.run_bot(tmp, api, photo_edits={"redo": ["Plato inexistente"]})
            self.assertEqual(state["stages"]["photos"]["status"], "error")

    def test_unclear_or_unsourced_confirmation_blocks_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, CityApi(unclear={"Plat 1"}, unbound={"Plat 3"}))
            self.assertFalse(state["summary"]["ready_to_publish"])
            # Plat 3's evidence URL was never consulted, but the selection search cited a page for it
            self.assertEqual(sorted(i for i in state["summary"]["issues"] if "local identity" in i),
                             ["Plat 1: local identity unclear"])
            self.assertEqual(self.report(tmp)["local_identity"]["Plat 3"]["basis"], "selection source")


    def test_unattended_run_leaves_out_dishes_that_need_an_editor(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, CityApi(unclear={"Plat 1"}), leave_out_unready=True)
            summary = state["summary"]
            self.assertTrue(summary["ready_to_publish"], summary["issues"])
            self.assertEqual(summary["left_out"], ["Plat 1"])
            self.assertIn("Plat 1: left out, local identity unclear (optional)", summary["issues"])
            package = Path(tmp) / "out" / "package"
            entry = json.loads((package / "catalog-entry.json").read_text())["entry"]
            names = [n for group in entry["groups"] for n in group]
            self.assertNotIn("Plat 1", names)
            self.assertEqual(len(names), 4)
            self.assertEqual(len(entry["photos"]), 4)
            files = sorted(f.name for f in (package / "images").rglob("*.webp") if f.parent.name != "monuments"
                           and f.name != "country.webp")
            used = sorted(p["src"].rsplit("/", 1)[1] for p in entry["photos"])
            self.assertEqual(files, used)

    def test_unattended_run_still_stops_when_too_few_dishes_are_good(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, CityApi(unclear={"Plat 0", "Plat 1", "Plat 3"}), leave_out_unready=True)
            self.assertFalse(state["summary"]["ready_to_publish"])
            self.assertEqual(state["summary"]["left_out"], [])


class ExportTests(unittest.TestCase):
    def test_entry_keeps_descriptions_and_photos_aligned_with_groups(self):
        city = city_stage.validate(VIENNA, "Viena", "Austria")
        lang = lambda t: {k: {"description": f"{t}-{k}", "history": ""} for k in ("es", "en", "it")}
        report = {"dishes": [{"name": "A", "rank": 1, "category": "restaurant", "languages": lang("A"),
                              "photo": candidate("a", True)},
                             {"name": "B", "rank": 2, "category": "street_food", "languages": lang("B"), "photo": None}]}
        e = build_entry(city, report, "vienna", {"A": "2.webp"})
        self.assertEqual(e["groups"], [["B"], ["A"]])
        self.assertEqual([d[0] for d in e["descriptions"]], ["B-es", "A-es"])
        self.assertIsNone(e["photos"][0])
        self.assertEqual(e["photos"][1]["src"], "./assets/images/food/vienna/2.webp")


if __name__ == "__main__":
    unittest.main()


class MonumentTests(unittest.TestCase):
    def run_bot(self, tmp, api, **kw):
        return city_bot.run("Viena", "Austria", Path(tmp) / "out", api, io=IO, **kw)

    def load(self, tmp, name):
        return json.loads((Path(tmp) / "out" / name).read_text())

    def test_full_run_adds_checked_monuments_two_photos_and_a_guide(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, api)
            self.assertEqual({k: v["status"] for k, v in state["stages"].items()}, {s: "done" for s in city_bot.STAGES})
            self.assertTrue(state["summary"]["ready_to_publish"], state["summary"]["issues"])
            data = self.load(tmp, "package/monument-entry.json")
            self.assertEqual((data["key"], data["slug"]), ("at|Viena", "vienna"))
            e = data["entry"]
            self.assertEqual([m["names"][0] for m in e["monuments"]],
                             ["Catedral de San Esteban", "Palacio de Schönbrunn", "Palacio Imperial de Hofburg",
                              "Iglesia de San Carlos Borromeo", "Palacio Belvedere"])
            first = e["monuments"][0]
            self.assertEqual(first["meta"], ["Palacio · siglo XVIII", "Palace · 18th century", "Palazzo · XVIII secolo"])
            self.assertEqual(first["coordinates"], [48.2085, 16.3731])
            self.assertEqual(first["official"], "https://official.example/Stephansdom")
            self.assertNotIn("https://invented.example/c", first["editorial"]["sources"])  # never consulted
            self.assertEqual(len(first["editorial"]["history"]["es"].split()), 125)  # the checked version
            self.assertEqual(len(first["editorial"]["architecture"]["it"]), 3)
            self.assertEqual([p["url"] for p in first["photos"]],
                             ["./assets/images/monuments/vienna/1-1.webp", "./assets/images/monuments/vienna/1-2.webp"])
            self.assertTrue(all("good-" in p["source"] for p in first["photos"]))
            self.assertTrue((Path(tmp) / "out" / "package" / "images" / "vienna" / "monuments" / "5-2.webp").exists())
            self.assertEqual(e["guide"]["en"][1], ["uno", "dos"])
            self.assertEqual((e["city"], e["countryNames"]), (["Viena", "Vienna", "Vienna"], ["Austria", "Austria", "Austria"]))
            rejected = {r["name"]: r["reason"] for r in self.load(tmp, "monuments.json")["rejected_monuments"]}
            self.assertIn("km from the city centre", rejected["Hohensalzburg Fortress"])
            self.assertIn("already in the guide", rejected["Colosseum"])  # a hand-written card elsewhere
            review = (Path(tmp) / "out" / "package" / "review.html").read_text()
            self.assertIn("Monumentos", review)
            self.assertIn("removed a date", review)
            before = len(api.calls)
            self.run_bot(tmp, api)
            self.assertEqual(len(api.calls), before)  # resuming pays nothing

    def test_unattended_export_leaves_out_monuments_without_a_verified_photo(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, CityApi())
            out = Path(tmp) / "out"
            data = self.load(tmp, "monuments.json")
            data["monuments"][1]["photo_status"] = "unverified"
            (out / "monuments.json").write_text(json.dumps(data))
            city_bot.stage_export(state, out, IO, True)
            summary = state["summary"]
            self.assertTrue(summary["ready_to_publish"], summary["issues"])
            self.assertIn("Palacio de Schönbrunn: left out, photo unverified (optional)", summary["issues"])
            e = self.load(tmp, "package/monument-entry.json")["entry"]
            self.assertEqual(len(e["monuments"]), 4)
            third = e["monuments"][1]  # Hofburg moves up: its photos are numbered 2-*
            self.assertEqual(third["names"][0], "Palacio Imperial de Hofburg")
            self.assertEqual([p["url"].rsplit("/", 1)[1] for p in third["photos"]], ["2-1.webp", "2-2.webp"])
            folder = out / "package" / "images" / "vienna" / "monuments"
            self.assertEqual(sorted(f.name for f in folder.iterdir()), sorted(f"{n}-{k}.webp" for n in range(1, 5) for k in (1, 2)))
            # the photo is fixed later: the monument comes back
            data = self.load(tmp, "monuments.json")
            data["monuments"][1]["photo_status"] = "verified"
            (out / "monuments.json").write_text(json.dumps(data))
            city_bot.stage_export(state, out, IO, True)
            self.assertEqual(len(self.load(tmp, "package/monument-entry.json")["entry"]["monuments"]), 5)

    def test_editor_brings_back_a_monument_with_commons_pages(self):
        def commons(url):
            title = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["titles"][0]
            nc = "NC" in title
            return {"query": {"pages": {"7": {"pageid": 7 if "Sun" in title else 8, "title": title, "imageinfo": [{
                "mime": "image/jpeg", "width": 3000, "height": 2000, "thumburl": f"https://upload.wikimedia.org/t/good-{title}.jpg",
                "url": "https://upload.wikimedia.org/o.jpg", "descriptionurl": "https://commons.wikimedia.org/wiki/" + title,
                "extmetadata": {"LicenseUrl": {"value": "https://creativecommons.org/licenses/by-nc/4.0" if nc
                                               else "https://creativecommons.org/licenses/by-sa/4.0"},
                                "LicenseShortName": {"value": "CC BY-SA 4.0"}, "Artist": {"value": "Ana"}}}]}}}}
        io = dict(IO, commons=commons)
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, CityApi())
            out = Path(tmp) / "out"
            data = self.load(tmp, "monuments.json")
            data["monuments"][1].update(photo_status="unverified", photo=None)
            (out / "monuments.json").write_text(json.dumps(data))
            city_bot.stage_export(state, out, io, True)
            self.assertEqual(len(self.load(tmp, "package/monument-entry.json")["entry"]["monuments"]), 4)
            api = CityApi()
            state = city_bot.run("Viena", "Austria", out, api, io=io, leave_out_unready=True, photo_edits={"pages": [
                "Palacio de Schönbrunn=https://commons.wikimedia.org/wiki/File:Sun.jpg",
                "Schönbrunn Palace=https://commons.wikimedia.org/wiki/File%3AMore.jpg"]})
            self.assertEqual(state["stages"]["photos"]["status"], "done", state["stages"]["photos"])
            self.assertTrue(state["summary"]["ready_to_publish"], state["summary"]["issues"])
            e = self.load(tmp, "package/monument-entry.json")["entry"]
            self.assertEqual(len(e["monuments"]), 5)
            second = e["monuments"][1]
            self.assertEqual([p["source"].rsplit(":", 1)[1] for p in second["photos"]], ["Sun.jpg", "More.jpg"])
            self.assertEqual(api.count("photo_check"), 0)  # an editor's choice is not checked again
            bad = city_bot.run("Viena", "Austria", out, api, io=io, photo_edits={"pages": [
                "Palacio de Schönbrunn=https://commons.wikimedia.org/wiki/File:NC.jpg"]})
            self.assertEqual(bad["stages"]["photos"]["status"], "error")

    def test_texts_need_two_websites_and_a_working_check(self):
        for kw, status in (({"one_source": True}, "needs_sources"), ({"check_breaks": True}, "check_failed")):
            api = CityApi(**kw)
            with tempfile.TemporaryDirectory() as tmp:
                state = self.run_bot(tmp, api)
                items = self.load(tmp, "monuments.json")["monuments"]
                self.assertEqual({m["text_status"] for m in items}, {status})
                self.assertFalse(state["summary"]["ready_to_publish"])
                if status == "check_failed":  # the unchecked draft is kept for the editor, not published as checked
                    self.assertEqual(len(items[0]["text"]["history"]["es"].split()), 130)

    def test_short_texts_are_rewritten_once_then_reported(self):
        api = CityApi(text_words=10)
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, api)
            self.assertEqual(api.count("monument_text"), 2 * 5)
            self.assertEqual(api.count("monument_check"), 0)
            self.assertTrue(any("could not be written" in i for i in state["summary"]["issues"]))

    def test_far_or_known_monuments_only_stop_after_two_selections(self):
        api = CityApi(monuments=monument_rows(TEST_MONUMENTS[3:5]))
        with tempfile.TemporaryDirectory() as tmp:
            state = self.run_bot(tmp, api)
            self.assertEqual(api.count("monument_selection"), 2)
            self.assertIn("only 0 monuments, at least 3 needed", state["summary"]["issues"])

    def test_editor_can_drop_a_monument_and_pick_its_photo(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            self.run_bot(tmp, api)
            hofburg = self.load(tmp, "monuments.json")["monuments"][2]
            other = next(c["id"] for c in hofburg["photo_candidates"] if c["id"] != hofburg["photo"]["id"])
            self.run_bot(tmp, api, photo_edits={"drop": ["Belvedere Palace"], "use": [f"Palacio Imperial de Hofburg={other}"]})
            e = self.load(tmp, "package/monument-entry.json")["entry"]
            self.assertEqual(len(e["monuments"]), 4)
            self.assertIn(other, e["monuments"][2]["photos"][0]["source"])
            self.assertNotIn(other, e["monuments"][2]["photos"][1]["source"])
            state = self.run_bot(tmp, api, photo_edits={"drop": ["Plat 0"]})
            self.assertIn("not a monument", state["stages"]["photos"]["error"])

    def test_cities_with_a_hand_written_guide_and_monuments_keep_them(self):
        from citybot.monuments import preview_facts
        facts = preview_facts({"names": {"local": "Lisboa", "es": "Lisboa", "en": "Lisbon", "it": "Lisbona"}})
        if not facts["all"]:
            self.skipTest("node not installed")
        self.assertTrue(facts["guide"])
        self.assertIn("Torre de Belém", facts["here"])
        self.assertIn("Coliseo", facts["all"])


class MonumentDetailTests(unittest.TestCase):
    def test_translated_local_names_and_bad_periods_are_fixed_once(self):
        from citybot.monuments import repair_details
        api = CityApi()
        state = {"city": {**city_stage.validate(VIENNA, "Viena", "Austria")}, "monuments": [
            {"names": {"local": "Castillo de Praga", "es": "Castillo de Praga", "en": "Prague Castle", "it": "Castello di Praga"},
             "meta": {"es": "Castillo medieval · 870–presente", "en": "Medieval castle · 870–present", "it": "Castello · 870–oggi"},
             "name": "Castillo de Praga"},
            {"names": {"local": "Týnský chrám", "es": "Iglesia de Týn", "en": "Týn Church", "it": "Chiesa di Týn"},
             "meta": {"es": "Iglesia gótica · 14º–16º siglo", "en": "Gothic church · 14th–16th centuries",
                      "it": "Chiesa gotica · 14º–16º secolo"}, "name": "Týnský chrám"},
            {"names": {"local": "Hofburg", "es": "Hofburg", "en": "Hofburg", "it": "Hofburg"},
             "meta": {"es": "Palacio · siglo XIII", "en": "Palace · 13th century", "it": "Palazzo · XIII secolo"}, "name": "Hofburg"}]}
        repair_details(state, api, lambda: None)
        repair_details(state, api, lambda: None)
        self.assertEqual(api.count("monument_details"), 1)
        castle, church, hofburg = state["monuments"]
        self.assertEqual((castle["names"]["local"], castle["name"]), ("Pražský hrad", "Pražský hrad"))
        self.assertEqual(castle["meta"]["es"], "Castillo · desde 870")
        self.assertNotIn("details_checked", hofburg)  # nothing looked wrong, nothing paid
        self.assertEqual(hofburg["meta"]["es"], "Palacio · siglo XIII")

    def test_normalizer_fixes_common_period_formats_without_a_paid_call(self):
        from citybot.monuments import normalize_meta
        self.assertEqual(normalize_meta({"es": "Iglesia gótica · 14º–16º siglo", "en": "Castle · 870–present",
                                         "it": "Chiesa · 14º–16º secolo"}),
                         {"es": "Iglesia gótica · siglos XIV–XVI", "en": "Castle · from 870", "it": "Chiesa · XIV–XVI secolo"})


    def test_control_characters_from_the_model_are_repaired_then_removed(self):
        from citybot.monuments import normalize_meta, repair_details
        self.assertEqual(normalize_meta({"es": "Edificio neog\x00tico \x00· 1885\x00 –1904", "en": "Palace · 1885 – 1904",
                                         "it": "Palazzo · 1885-1904"}),
                         {"es": "Edificio neogtico · 1885–1904", "en": "Palace · 1885–1904", "it": "Palazzo · 1885-1904"})
        api = CityApi()
        state = {"city": {**city_stage.validate(VIENNA, "Viena", "Austria")}, "monuments": [
            {"names": {"local": "Pražský hrad", "es": "Castillo de Praga", "en": "Prague Castle", "it": "Castello di Praga"},
             "meta": {"es": "Castillo g\x00tico · siglo IX", "en": "Castle · 9th century", "it": "Castello · IX secolo"},
             "name": "Pražský hrad", "details_checked": True}]}
        repair_details(state, api, lambda: None)
        repair_details(state, api, lambda: None)
        self.assertEqual(api.count("monument_details"), 1)
        self.assertFalse(any("\x00" in v for v in state["monuments"][0]["meta"].values()))


class PlainTextTests(unittest.TestCase):
    def test_markdown_citations_lists_and_repeated_facts_are_removed(self):
        from citybot.monuments import clean_text, valid_guide
        raw = ("Praga creció junto al río. ([whc.unesco.org](https://whc.unesco.org/en/list/616?utm_source=openai))\n\n"
               "Etapas:\n\n- **Edad Media**: auge con Carlos IV. ([en.wikipedia.org](https://en.wikipedia.org/wiki/Prague))\n"
               "- Barroco: iglesias.\n\n**Datos sorprendentes**:\n\n1. Tiene cien torres. ([whc.unesco.org](https://x))\n"
               "2. Tiene un reloj antiguo.")
        self.assertEqual(clean_text(raw, drop=["Tiene cien torres.", "Tiene un reloj antiguo."]),
                         "Praga creció junto al río. Etapas: Edad Media: auge con Carlos IV. Barroco: iglesias.")
        self.assertEqual(clean_text("Ver [la web](https://a.example) hoy (https://b.example)."), "Ver la web hoy.")
        words = " ".join(["ciudad"] * 150)
        g = valid_guide({"text": {k: words + " ([a.example](https://a.example))" for k in ("es", "en", "it")},
                         "facts": {k: ["**Uno**", "Dos ([b](https://b))"] for k in ("es", "en", "it")}})
        self.assertEqual(g["es"], [words, ["Uno", "Dos"]])


class CountryCoverTests(unittest.TestCase):
    def test_new_country_gets_its_own_wide_cover(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            state = city_bot.run("Viena", "Austria", Path(tmp) / "out", api, io=IO)
            self.assertTrue(state["summary"]["ready_to_publish"], state["summary"]["issues"])
            data = json.loads((Path(tmp) / "out" / "monuments.json").read_text())
            cover = data["country_photo"]
            self.assertEqual(cover["photo_status"], "verified")
            used = {c["id"] for m in data["monuments"] for c in m["photo_candidates"]}
            self.assertNotIn(cover["photo"]["id"], used)
            self.assertIn("Vienna skyline", photos.queries(cover, "Vienna"))
            e = json.loads((Path(tmp) / "out" / "package" / "monument-entry.json").read_text())["entry"]
            self.assertEqual(e["countryPhoto"]["url"], "./assets/images/countries/at.webp")
            self.assertTrue((Path(tmp) / "out" / "package" / "images" / "vienna" / "country.webp").exists())
            prompt = next(c for c in api.calls if api.kind(c) == "photo_check" and "panorama or skyline"
                          in c["input"][0]["content"][0]["text"])
            self.assertIn("Vienna", prompt["input"][0]["content"][0]["text"])

    def test_countries_with_a_card_keep_it(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            city_bot.run("Viena", "Austria", out, api, io=IO)
            data = json.loads((out / "monuments.json").read_text())
            data["preview"]["country_card"] = True
            (out / "monuments.json").write_text(json.dumps(data))
            city_bot.run("Viena", "Austria", out, api, io=IO)
            e = json.loads((out / "package" / "monument-entry.json").read_text())["entry"]
            self.assertIsNone(e["countryPhoto"])
            self.assertNotIn("country_photo", json.loads((out / "monuments.json").read_text()))

    def test_cover_candidates_must_be_wide_and_unused(self):
        item = {"kind": "country", "name": "Praha", "english_name": "Prague", "photo_exclude": ["used"]}
        self.assertTrue(photos.usable({**candidate("new", True, title="File:Prague panorama.jpg"), "width": 2000, "height": 1200}, item))
        self.assertFalse(photos.usable({**candidate("new", True, title="File:Lysa hora.jpg"), "width": 2000, "height": 1200}, item))
        self.assertFalse(photos.usable({**candidate("new", True, title="File:Prague.jpg"), "width": 1200, "height": 1600}, item))
        self.assertFalse(photos.usable({**candidate("used", True, title="File:Prague.jpg"), "width": 2000, "height": 1200}, item))

    def test_landscape_covers_from_the_first_brief_are_replaced(self):
        api = CityApi()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            city_bot.run("Viena", "Austria", out, api, io=IO)
            data = json.loads((out / "monuments.json").read_text())
            old_id = data["country_photo"]["photo"]["id"]
            data["country_photo"].pop("cover")  # as saved by the first version
            (out / "monuments.json").write_text(json.dumps(data))
            city_bot.run("Viena", "Austria", out, api, io=IO)
            cover = json.loads((out / "monuments.json").read_text())["country_photo"]
            self.assertEqual((cover["cover"], cover["name"]), (city_bot.COVER_VERSION, "Wien"))
            self.assertIn(old_id, cover["photo_rejected"])
            self.assertNotEqual(cover["photo"]["id"], old_id)
