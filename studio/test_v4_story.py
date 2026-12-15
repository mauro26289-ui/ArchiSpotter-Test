import io
import json
import tempfile
import unittest
import urllib.error
from email.message import Message
from pathlib import Path
from unittest.mock import patch

import gastronomy_v4 as v4
import gastronomy_v4_verify as verify
from gastronomy_v4_sources import weak_source
from test_v4 import FakeApi, PAGE, ok_fetch


class WeakSourceTests(unittest.TestCase):
    def test_restaurants_menus_recipes_bookings_and_social_are_weak(self):
        for url in ("https://www.opentable.co.uk/restaurant/profile/272694", "https://restaurantguru.com/amp/Cafe/menu",
                    "https://theaudleypublichouse.com/menus/", "https://bangersandmash.uk/recipes?cat=pub",
                    "https://www.cookeryonline.com/recipes/desserts/pudding.html", "https://www.tripadvisor.com/x",
                    "https://www.facebook.com/page", "https://www.google.com/maps/place/x",
                    "https://example.org/book-a-table", "https://example.org/Reservations"):
            self.assertTrue(weak_source(url), url)

    def test_guides_press_and_tourism_pages_are_not_weak(self):
        for url in ("https://www.visitlondon.com/blog/british-food-to-try-in-london", "https://www.englandtourism.org/english-food-guide-for-tourists/",
                    "https://provenance.kitchen/canon/british/the-canonical-dishes/sticky-toffee-pudding",
                    "https://www.google.com/search?q=x", "https://example.org/history-of-the-dish"):
            self.assertFalse(weak_source(url), url)


class SafeHostTests(unittest.TestCase):
    def test_private_and_local_hosts_are_refused(self):
        for name in (None, "", "localhost", "127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1", "[::1]",
                     "intranet", "printer.local", "db.internal", "0.0.0.0"):
            self.assertFalse(verify.safe_host(name), name)

    def test_public_hosts_are_allowed(self):
        for name in ("example.org", "www.visitlondon.com", "93.184.216.34"):
            self.assertTrue(verify.safe_host(name), name)


class FakeHttp:
    def __init__(self, body=b"<html>ok</html>", kind="text/html; charset=utf-8", final="https://example.org/page"):
        self.body, self.final = body, final
        self.headers = Message()
        self.headers["Content-Type"] = kind
        self.read_sizes = []

    def geturl(self):
        return self.final

    def read(self, n=-1):
        self.read_sizes.append(n)
        return self.body if n < 0 else self.body[:n]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FetchPageTests(unittest.TestCase):
    def test_unsafe_urls_never_reach_the_network(self):
        with patch("gastronomy_v4_verify.urllib.request.urlopen", side_effect=AssertionError("network used")):
            for url in ("http://127.0.0.1/", "file:///etc/passwd", "ftp://example.org/x", "http://localhost:8000/",
                        "https://169.254.169.254/latest/meta-data/"):
                with self.assertRaises(ValueError, msg=url):
                    verify.fetch_page(url)

    def test_html_is_reduced_to_visible_text(self):
        body = "<html><script>var secret=1;</script><style>p{}</style><p>Fortnum &amp; Mason, 1738</p></html>".encode()
        with patch("gastronomy_v4_verify.urllib.request.urlopen", return_value=FakeHttp(body)):
            text = verify.fetch_page("https://example.org/page")
        self.assertIn("Fortnum & Mason, 1738", text)
        self.assertNotIn("secret", text)
        self.assertNotIn("<p>", text)

    def test_redirect_to_a_private_host_is_refused(self):
        with patch("gastronomy_v4_verify.urllib.request.urlopen", return_value=FakeHttp(final="http://10.0.0.1/admin")):
            with self.assertRaises(ValueError):
                verify.fetch_page("https://example.org/page")

    def test_non_text_content_is_refused(self):
        with patch("gastronomy_v4_verify.urllib.request.urlopen", return_value=FakeHttp(b"%PDF", kind="application/pdf")):
            with self.assertRaises(ValueError):
                verify.fetch_page("https://example.org/page")

    def test_download_size_is_capped(self):
        big = FakeHttp(b"x" * (verify.MAX_BYTES + 500))
        with patch("gastronomy_v4_verify.urllib.request.urlopen", return_value=big):
            text = verify.fetch_page("https://example.org/page")
        self.assertEqual(len(text), verify.MAX_BYTES)
        self.assertEqual(big.read_sizes, [verify.MAX_BYTES + 1])

    def test_network_errors_surface_as_oserror(self):
        with patch("gastronomy_v4_verify.urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            with self.assertRaises(OSError):
                verify.fetch_page("https://example.org/page")


class KeywordTests(unittest.TestCase):
    STORY = "The Duchess of Bedford began afternoon tea in the 1840s at Woburn Abbey."

    def test_keywords_must_come_from_the_story(self):
        self.assertEqual(verify.clean_keywords(["Duchess of Bedford", "Woburn Abbey", "1840s"], self.STORY),
                         ["Duchess of Bedford", "Woburn Abbey", "1840s"])
        self.assertEqual(verify.clean_keywords(["Woburn Abbey", "Buckingham Palace"], self.STORY), [])

    def test_count_limits_and_junk_are_rejected(self):
        self.assertEqual(verify.clean_keywords(["Woburn Abbey"], self.STORY), [])
        self.assertEqual(verify.clean_keywords("Woburn Abbey", self.STORY), [])
        self.assertEqual(verify.clean_keywords(None, self.STORY), [])
        six = ["Duchess", "Bedford", "afternoon", "1840s", "Woburn", "Abbey"]
        self.assertEqual(verify.clean_keywords(six, self.STORY), [])
        self.assertEqual(verify.clean_keywords(["Woburn Abbey", "woburn  abbey"], self.STORY), [])
        self.assertEqual(verify.clean_keywords(["Woburn Abbey", "x" * 50], self.STORY), [])

    def test_matching_ignores_case_accents_punctuation_and_filler_words(self):
        page = "Fortnum and Mason sold the first one in 1738; the café 'Tè' was nearby."
        passed, found, missing = verify.check_keywords(["Fortnum & Mason", "1738"], page)
        self.assertTrue(passed)
        self.assertEqual(missing, [])
        self.assertTrue(verify.check_keywords(["Cafe", "TE"], page)[0])

    def test_pass_rule_needs_two_found_and_enough_coverage(self):
        page = "alpha beta gamma"
        self.assertTrue(verify.check_keywords(["alpha", "beta", "delta"], page)[0])          # 2 of 3
        self.assertFalse(verify.check_keywords(["alpha", "delta", "epsilon"], page)[0])      # 1 of 3
        self.assertFalse(verify.check_keywords(["alpha", "beta", "delta", "eps", "zeta"], "alpha beta")[0])  # 2 of 5
        self.assertFalse(verify.check_keywords(["alpha", "delta"], page)[0])                 # 1 of 2

    def test_all_words_of_a_multiword_keyword_are_required(self):
        self.assertFalse(verify.check_keywords(["Woburn Abbey", "Bedford"], "Woburn is in Bedfordshire; Bedford too")[0])


def result(story_source="https://history.example/x", keywords=("Alpha Duke", "1738")):
    return {"story_source": story_source, "story_keywords": list(keywords), "warnings": []}


class VerifyStoriesTests(unittest.TestCase):
    def test_story_found_on_its_page_is_kept(self):
        (out,), fetched = v4.verify_stories([(result(), None)], ok_fetch)
        self.assertEqual(out[1], None)
        self.assertEqual(out[0]["story_check"], "keywords_found")
        self.assertEqual(fetched, 1)

    def test_page_without_the_facts_removes_the_story_with_a_content_reason(self):
        (out,), _ = v4.verify_stories([(result(), None)], lambda url: "A page about something else entirely.")
        self.assertIsNone(out[1])
        self.assertEqual(out[0]["story_check"], "keywords_missing")
        self.assertIn("story_evidence_manual_review", out[0]["warnings"])

    def test_unreachable_page_is_technical_so_the_dish_is_kept_and_flagged(self):
        def broken(url):
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, io.BytesIO(b""))
        (out,), _ = v4.verify_stories([(result(), None)], broken)
        self.assertIsNone(out[1])
        self.assertEqual(out[0]["story_check"], "fetch_failed")
        self.assertIn("story_source_not_checked", out[0]["warnings"])

    def test_unsafe_url_counts_as_unchecked_not_as_a_wrong_story(self):
        (out,), _ = v4.verify_stories([(result("http://127.0.0.1/x"), None)], verify.fetch_page)
        self.assertEqual(out[0]["story_check"], "fetch_failed")

    def test_each_page_is_downloaded_once_and_failed_items_pass_through(self):
        seen = []
        outcomes = [(result(), None), (None, "no_story"), (result(), None), (result("https://history.example/y"), None)]
        out, fetched = v4.verify_stories(outcomes, lambda url: seen.append(url) or PAGE)
        self.assertEqual(seen, ["https://history.example/x", "https://history.example/y"])
        self.assertEqual(fetched, 2)
        self.assertEqual(out[1], (None, "no_story"))


class StoryRunTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(v4, "fetch_page", ok_fetch)
        patcher.start()
        self.addCleanup(patcher.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "out" / "report.json"

    def test_a_dish_without_a_story_is_replaced_at_once_without_a_retry(self):
        api = FakeApi(nostory={"Plat 3"})
        report = v4.run("Paris", "France", self.path, api)
        names = [d["name"] for d in report["dishes"]]
        self.assertNotIn("Plat 3", names)
        self.assertEqual(names[3], "Plat 10")
        self.assertEqual(report["failures"]["Plat 3"], 1)
        self.assertEqual(report["failure_reasons"]["Plat 3"], ["no_story"])
        self.assertEqual(report["replacements"], [{"replaced": "Plat 3", "by": "Plat 10", "reason": "no_story"}])
        self.assertEqual(report["archived_dishes"]["Plat 3"]["replaced_reason"], "no_story")
        self.assertEqual(sum(["Plat 3" in group for group in api.described]), 1)
        self.assertTrue(all(d["story_type"] in v4.STORY_KINDS and d["story_source"] for d in report["dishes"]))

    def test_weak_story_source_replaces_the_dish(self):
        report = v4.run("Paris", "France", self.path, FakeApi(weakstory={"Plat 1"}))
        self.assertEqual(report["replacements"][0]["reason"], "story_source_weak")
        self.assertEqual(report["failures"]["Plat 1"], v4.MAX_FAILURES)  # an invalid source gets one retry first
        self.assertEqual(report["failure_reasons"]["Plat 1"], ["story_source_weak", "story_source_weak"])
        self.assertNotIn("Plat 1", [d["name"] for d in report["dishes"]])

    def test_story_not_found_on_the_cited_page_replaces_the_dish(self):
        with patch.object(v4, "fetch_page", lambda url: "Nothing relevant." if url.endswith("Plat-2") else PAGE):
            report = v4.run("Paris", "France", self.path, FakeApi())
        self.assertEqual(report["replacements"], [])
        self.assertFalse(report["publication_allowed"])
        dish = next(d for d in report["dishes"] if d["name"] == "Plat 2")
        self.assertEqual(dish["story_check"], "keywords_missing")

    def test_a_technical_fetch_failure_never_replaces_a_dish(self):
        def blocked(url):
            raise OSError("blocked")
        with patch.object(v4, "fetch_page", blocked):
            report = v4.run("Paris", "France", self.path, FakeApi())
        self.assertEqual(report["replacements"], [])
        self.assertEqual(len(report["dishes"]), 10)
        self.assertTrue(all(d["story_check"] == "fetch_failed" for d in report["dishes"]))

    def test_replacements_chain_through_reserves_and_then_stop_with_progress_saved(self):
        api = FakeApi(nostory={"Plat 5"} | {f"Plat {i}" for i in range(10, 16)})
        with self.assertRaises(ValueError) as ctx:
            v4.run("Paris", "France", self.path, api, max_calls=20)
        self.assertIn("no reserve", str(ctx.exception))
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(len(saved["replacements"]), 6)  # the fifth failure has no reserve left to take its place
        self.assertEqual(len(saved["dishes"]), 5)  # dishes described before the reserves ran out are kept

    def test_a_chain_of_replacements_succeeds_when_a_later_reserve_has_a_story(self):
        report = v4.run("Paris", "France", self.path, FakeApi(nostory={"Plat 0", "Plat 10"}))
        self.assertEqual([r["by"] for r in report["replacements"]], ["Plat 10", "Plat 11"])
        self.assertEqual(len(report["dishes"]), 10)
        self.assertEqual(report["dishes"][0]["name"], "Plat 11")

    def test_replacement_rounds_stay_within_the_budget(self):
        api = FakeApi(nostory={"Plat 0", "Plat 5", "Plat 10"})
        report = v4.run("Paris", "France", self.path, api)
        self.assertLessEqual(len(api.calls), v4.MAX_PAID_CALLS)
        self.assertEqual(len(report["dishes"]), 10)

    def test_approved_dishes_are_never_researched_again_after_a_replacement(self):
        api = FakeApi(nostory={"Plat 3"})
        v4.run("Paris", "France", self.path, api)
        flat = [n for group in api.described for n in group]
        self.assertEqual(flat.count("Plat 0"), 1)
        again = v4.run("Paris", "France", self.path, lambda p: self.fail("paid call"))
        self.assertEqual(len(again["dishes"]), 10)

    def test_report_carries_version_and_evidence_fields(self):
        report = v4.run("Paris", "France", self.path, FakeApi())
        self.assertEqual(report["version"], v4.VERSION)
        dish = report["dishes"][0]
        self.assertEqual(dish["story_check"], "keywords_found")
        self.assertEqual(dish["story_keywords_found"], ["1738", "Alpha Duke"])
        self.assertEqual(report["economy_usage"][1]["story_pages_fetched"], 1)


class ReportWarningTests(unittest.TestCase):
    def dish(self, sources, story_source, selection=("https://one.example/a",)):
        return {"sources": list(sources), "story_source": story_source, "selection_sources": list(selection)}

    def test_selection_resting_on_one_publisher_is_flagged(self):
        self.assertIn("selection_single_publisher", v4.report_warnings({"dishes": [self.dish([], "")]}))
        two = {"dishes": [self.dish([], "", ["https://one.example/a"]), self.dish([], "", ["https://two.example/b"])]}
        self.assertNotIn("selection_single_publisher", v4.report_warnings(two))

    def test_a_page_reused_by_many_dishes_is_flagged_once_per_url(self):
        shared = "https://guide.example/food"
        dishes = [self.dish([shared, f"https://x{i}.example/p"], f"https://history.example/{i}") for i in range(5)]
        warnings = v4.report_warnings({"dishes": dishes})
        self.assertIn(f"source_reused_by_5_dishes:{shared}", warnings)
        self.assertEqual(sum(w.startswith("source_reused") for w in warnings), 1)

    def test_story_and_description_source_of_one_dish_count_once(self):
        shared = "https://guide.example/food"
        dishes = [self.dish([shared], shared) for _ in range(3)]
        self.assertFalse(any(w.startswith("source_reused") for w in v4.report_warnings({"dishes": dishes})))

    def test_run_reports_the_warnings(self):
        with patch.object(v4, "fetch_page", ok_fetch), tempfile.TemporaryDirectory() as folder:
            report = v4.run("Paris", "France", Path(folder) / "r.json", FakeApi())
        self.assertIn("selection_single_publisher", report["warnings"])


class SelectionPromptTests(unittest.TestCase):
    def test_prompt_asks_for_regional_origin_and_dishes_with_a_story(self):
        from gastronomy_v4_select import RESERVES, prompt
        text = prompt("London", "UK")
        for needle in ("specific region or country", "Wales", "documented history, a traditional legend or a folk custom"):
            self.assertIn(needle, text)
        self.assertEqual(RESERVES, 6)


class SearchStrategyTests(unittest.TestCase):
    def test_each_dish_is_researched_in_its_own_call(self):
        self.assertEqual(v4.BATCH, 1)
        api = FakeApi()
        with patch.object(v4, "fetch_page", ok_fetch), tempfile.TemporaryDirectory() as folder:
            v4.run("Paris", "France", Path(folder) / "r.json", api)
        described = [c for c in api.calls if c["text"]["format"]["name"] == "gastronomy_descriptions"]
        self.assertTrue(all(c["max_tool_calls"] == 3 for c in described))
        self.assertIn("separate web search for each dish", described[0]["input"])

    def test_selection_asks_for_several_searches_and_publishers(self):
        from gastronomy_v4_select import prompt
        text = prompt("London", "UK")
        self.assertIn("at least four different web searches", text)
        self.assertIn("three different publishers", text)

    def test_invalid_story_source_reasons_tell_unconsulted_from_weak(self):
        api = FakeApi(weakstory={"Plat 1"})
        with patch.object(v4, "fetch_page", ok_fetch), tempfile.TemporaryDirectory() as folder:
            report = v4.run("Paris", "France", Path(folder) / "r.json", api)
        self.assertEqual(report["failure_reasons"]["Plat 1"], ["story_source_weak", "story_source_weak"])


class DerivedKeywordTests(unittest.TestCase):
    def test_facts_come_from_the_story_not_from_the_model(self):
        story = "The legend states that Fish and Chips began in London in the 1860s when immigrant Joseph Malin fried fish."
        self.assertEqual(verify.derive_keywords(story, "Fish and Chips"), ["1860s", "Joseph Malin"])

    def test_generic_words_and_the_dish_name_are_not_evidence(self):
        self.assertEqual(verify.derive_keywords("It was eaten in London by British workers every day today.", "Pie"), [])

    def test_a_story_with_fewer_than_two_checkable_facts_is_unusable(self):
        self.assertEqual(verify.derive_keywords("Miners ate it in Cornwall every day long ago."), [])

    def test_wikipedia_mirrors_are_not_valid_sources(self):
        from gastronomy_v4_sources import excluded
        for url in ("https://centipedia.org/articles/fish-and-chips", "https://www.dbpedia.org/x", "https://en.wikipedia.org/x"):
            self.assertTrue(excluded(url), url)


if __name__ == "__main__":
    unittest.main()
