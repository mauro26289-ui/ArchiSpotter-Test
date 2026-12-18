import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import gastronomy_v4 as v4
from test_v4 import FakeApi, response, selection_payload, PAGE

class NewCitySimulation(unittest.TestCase):
    def test_vienna_research_reserves_and_resume(self):
        payload=selection_payload(count=5,city="Vienna",country="Austria")
        def localize(d):
            d["origin"]="Vienna"
            d["sources"]=["https://one.example/"+d["name"].replace(" ","-"),"https://two.example/"+d["name"].replace(" ","-")]
            return d
        for d in payload["dishes"]:
            localize(d)
        initial=response(payload,sources=[u for d in payload["dishes"] for u in d["sources"]])
        api=FakeApi(selection=initial)
        extra=selection_payload(count=7,city="Vienna",country="Austria")
        extra["dishes"]=[localize(d) for d in extra["dishes"][5:]]
        reserve_calls=[]
        def transport(p):
            if p["text"]["format"]["name"]=="gastronomy_reserves":
                reserve_calls.append(p)
                return response(extra,sources=[u for d in extra["dishes"] for u in d["sources"]])
            return api(p)
        def fetch(url):
            if "one.example" in url or "two.example" in url:
                return url.rsplit("/",1)[-1].replace("-"," ")+" is a traditional dish of Vienna."
            return PAGE
        with tempfile.TemporaryDirectory() as folder, patch("gastronomy_v4_select.model",return_value="fake"), patch("gastronomy_v4.model",return_value="fake"):
            path=Path(folder)/"report.json"
            report=v4.run("Vienna","Austria",path,transport=transport,fetch=fetch,reserve_budget=1)
            self.assertEqual(len(report["dishes"]),5)
            self.assertEqual(len(report["reserves"]),2)
            self.assertTrue(report["selection_complete"])
            self.assertEqual(len(reserve_calls),1)
            self.assertEqual(len(api.calls),6)
            for d in report["dishes"]:
                self.assertEqual(set(d["languages"]),{"es","en","it"})
            resumed=v4.run("Vienna","Austria",path,transport=lambda p:self.fail("repeated paid research"),fetch=fetch,reserve_budget=1)
            self.assertEqual(resumed["dishes"],report["dishes"])
            self.assertEqual(resumed["reserves"],report["reserves"])


    def test_vienna_photo_license_html(self):
        from PIL import Image
        from gastronomy_v4_images import discover
        from gastronomy_v4_visual import review
        from gastronomy_v4_licenses import audit
        from gastronomy_v4_photo_selection import propose
        from gastronomy_v4_html import render
        names=["Wiener Schnitzel","Tafelspitz","Sachertorte","Apfelstrudel","Kaiserschmarrn"]
        with tempfile.TemporaryDirectory() as folder, patch("gastronomy_v4_visual.model",return_value="fake"):
            root=Path(folder)
            path=root/"report.json"
            path.write_text(json.dumps({"city":"Vienna","country":"Austria","publication_allowed":False,"dishes":[{"name":n,"languages":{l:{"description":l+" simulated "+n} for l in ("es","en","it")}} for n in names]}))
            def provider(name):
                slug=name.replace(" ","-")
                return [{"id":slug,"page":"https://commons.wikimedia.org/wiki/File:"+slug+".jpg","image_url":"https://images.example/"+slug+".jpg","license":"CC BY 4.0","license_url":"https://creativecommons.org/licenses/by/4.0/","author":"Fixture author","width":800,"height":600}]
            discover(path,providers=(provider,))
            calls=[]
            def visual(p):
                calls.append(p)
                return response({"verdict":"match","reason":"Simulated match","quality":80})
            review(path,transport=visual,budget=5)
            self.assertEqual(len(calls),5)
            def license_check(c):
                return {"status":"license_candidate","author":"Fixture author","evidence":c["page"],"license_url":c["license_url"]}
            audit(path,inspect=license_check)
            report=propose(path)
            self.assertFalse(report["publication_allowed"])
            for i,d in enumerate(report["dishes"]):
                c=d["automatic_photo_proposal"]
                self.assertIsNotNone(c)
                asset=f"fixture-{i}.webp"
                Image.new("RGB",(800,600),(i*40,100,150)).save(root/asset,"WEBP")
                # Simulate explicit editorial acceptance; fixtures are not real food photos.
                d["image"]={"asset":asset,"author":c["license_check"]["author"],"page":c["page"],"license_url":c["license_check"]["license_url"]}
            path.write_text(json.dumps(report))
            output=root/"vienna.html"
            render(path,output)
            html=output.read_text()
            self.assertEqual(html.count("data:image/webp;base64,"),15)
            self.assertEqual(html.count("Fixture author"),15)
            self.assertEqual(html.count("https://creativecommons.org/licenses/by/4.0/"),15)
            for n in names:
                for l in ("es","en","it"):
                    self.assertIn(l+" simulated "+n,html)
            self.assertIn("No publication approval",html)


class HistoryPublicationTests(unittest.TestCase):
    def test_unverified_history_is_archived_without_losing_dish(self):
        from gastronomy_v4 import quarantine_unverified_history
        for status in ("keywords_missing","fetch_failed","manual_review_required"):
            d={"name":"Example","story_check":status,"image":{"asset":"approved.webp"},"languages":{l:{"description":"Food","history":"Unverified story"} for l in ("es","en","it")}}
            r={"dishes":[d]}
            quarantine_unverified_history(r)
            quarantine_unverified_history(r)
            self.assertEqual(d["editorial_archived_history"]["es"],"Unverified story")
            self.assertTrue(all(v["history"]=="" and v["description"]=="Food" for v in d["languages"].values()))
            self.assertEqual(d["image"],{"asset":"approved.webp"})
    def test_keyword_screened_history_unchanged(self):
        from gastronomy_v4 import quarantine_unverified_history
        d={"story_check":"keywords_found","languages":{"es":{"history":"Story"}}}
        quarantine_unverified_history({"dishes":[d]})
        self.assertEqual(d["languages"]["es"]["history"],"Story")


class HistoricalContextTests(unittest.TestCase):
    def test_missing_year(self):
        from gastronomy_v4 import historical_context_flags
        r={"story_type":"history","languages":{"en":{"history":"Created in 1832."}}}
        self.assertIn("historical_year_missing",historical_context_flags(r,"Created in 1833."))
        self.assertEqual(historical_context_flags(r,"Created in 1832."),[])
    def test_uncertain_history(self):
        from gastronomy_v4 import historical_context_flags
        r={"story_type":"history","languages":{"en":{"history":"Created in 1832."}}}
        self.assertIn("historical_uncertainty_in_source",historical_context_flags(r,"Legend says it was created in 1832."))
        r["story_type"]="legend"
        self.assertEqual(historical_context_flags(r,"Legend says it was created in 1832."),[])


class HardBudgetTests(unittest.TestCase):
    def test_zero_budget_never_calls_provider_for_new_city(self):
        from gastronomy_v4 import run
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        provider=Mock(side_effect=AssertionError("Paid call forbidden"))
        with TemporaryDirectory() as folder, patch("gastronomy_v4_select.model",return_value="fake"):
            with self.assertRaisesRegex(ValueError,"budget"):
                run("Vienna","Austria",Path(folder)/"report.json",transport=provider,max_calls=0)
        provider.assert_not_called()
    def test_invalid_reserve_budget_fails_before_provider(self):
        from gastronomy_v4 import run
        from unittest.mock import Mock
        provider=Mock()
        with self.assertRaisesRegex(ValueError,"Reserve budget"):
            run("Vienna","Austria","unused.json",transport=provider,reserve_budget=2)
        provider.assert_not_called()


class SharedBudgetTests(unittest.TestCase):
    def test_shared_budget_across_stages(self):
        import os
        from unittest.mock import patch
        import gastronomy_v4 as v4
        calls=[]
        report={"city":"Vienna","country":"Austria","dishes":[]}
        def research(city,country,path,transport,max_calls,reserve_budget,allow_partial=False):
            self.assertTrue(allow_partial)
            self.assertEqual(max_calls,3)
            transport({"stage":"research"})
            return report
        def visual(path,transport,budget):
            self.assertLessEqual(budget,2)
            if budget == 0:
                return dict(report,visual_calls_last_run=0)
            transport({"stage":"visual"})
            return dict(report,visual_calls_last_run=1)
        def generate(path,transport,budget):
            self.assertEqual(budget,1)
            transport("image")
            with self.assertRaisesRegex(ValueError,"budget"):
                transport("extra")
            return report
        with patch.dict(os.environ,{"OPENAI_API_KEY":"fake"}), patch.object(v4,"run",side_effect=research), patch.object(v4,"paid_request",side_effect=lambda p:calls.append(p)), patch("gastronomy_v4_images.discover",return_value=report), patch("gastronomy_v4_visual.review",side_effect=visual), patch("gastronomy_v4_licenses.audit",return_value=dict(report,visual_calls_last_run=1)), patch("gastronomy_v4_photo_selection.recover_photos",return_value=report), patch("gastronomy_v4_photo_selection.propose",return_value=report), patch("gastronomy_v4_generate.generate",side_effect=generate), patch("gastronomy_v4_generate.request",side_effect=lambda p:calls.append(p)):
            self.assertEqual(v4.main(["--city","Vienna","--country","Austria","--live","--photos","--visual-budget","1","--ai-image-budget","5","--total-budget","3"]),0)
        self.assertEqual(calls,[{"stage":"research"},{"stage":"visual"},"image"])


class ProductionRetryBudgetTests(unittest.TestCase):
    def test_production_never_retries_http_or_network_failure(self):
        import urllib.error
        from unittest.mock import patch, Mock
        import gastronomy_v4_api as api
        for error in (urllib.error.HTTPError("https://example.org",429,"rate limit",{},None),
                      urllib.error.HTTPError("https://example.org",503,"server error",{},None),
                      urllib.error.URLError("connection interrupted")):
            with self.subTest(error=error), patch.object(api,"request_once",side_effect=error) as send:
                sleep=Mock()
                with self.assertRaises(RuntimeError):
                    api.paid_request({},sleep=sleep)
                send.assert_called_once()
                sleep.assert_not_called()


class ExplicitRetryPolicyTests(unittest.TestCase):
    def test_injected_transport_has_one_attempt_by_default(self):
        import urllib.error
        from unittest.mock import Mock
        from gastronomy_v4_api import paid_request
        send = Mock(side_effect=urllib.error.HTTPError("https://example.org", 503, "unavailable", {}, None))
        sleep = Mock()
        with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
            paid_request({}, send=send, sleep=sleep)
        send.assert_called_once()
        sleep.assert_not_called()

    def test_explicit_retry_budget_allows_only_requested_attempts(self):
        import urllib.error
        from unittest.mock import Mock
        from gastronomy_v4_api import paid_request
        send = Mock(side_effect=[urllib.error.HTTPError("https://example.org", 503, "unavailable", {}, None), {"ok": True}])
        sleep = Mock()
        self.assertEqual(paid_request({}, send=send, sleep=sleep, max_attempts=2), {"ok": True})
        self.assertEqual(send.call_count, 2)
        sleep.assert_called_once_with(5)

    def test_invalid_explicit_retry_budget_fails_before_request(self):
        from unittest.mock import Mock
        from gastronomy_v4_api import paid_request
        send = Mock()
        with self.assertRaisesRegex(ValueError, "positive"):
            paid_request({}, send=send, max_attempts=0)
        send.assert_not_called()


    def test_wrapped_timeout_never_retries_even_with_explicit_budget(self):
        import urllib.error
        from unittest.mock import Mock
        from gastronomy_v4_api import paid_request
        send = Mock(side_effect=urllib.error.URLError(TimeoutError("timeout")))
        sleep = Mock()
        with self.assertRaisesRegex(RuntimeError, "TimeoutError"):
            paid_request({}, send=send, sleep=sleep, max_attempts=3)
        send.assert_called_once()
        sleep.assert_not_called()

    def test_noninteger_retry_budgets_fail_before_request(self):
        from unittest.mock import Mock
        from gastronomy_v4_api import paid_request
        for budget in (True, False, 1.5, "3", -1):
            with self.subTest(budget=budget):
                send = Mock()
                with self.assertRaisesRegex(ValueError, "positive integer"):
                    paid_request({}, send=send, max_attempts=budget)
                send.assert_not_called()


class StrictResearchBudgetTests(unittest.TestCase):
    def test_malformed_research_budget_never_calls_provider(self):
        from gastronomy_v4 import run
        from unittest.mock import Mock
        for budget in (True, False, 1.5, "3", float("nan"), None):
            with self.subTest(budget=budget):
                provider = Mock()
                with self.assertRaisesRegex(ValueError, "Request budget"):
                    run("Vienna", "Austria", "unused.json", transport=provider, max_calls=budget)
                provider.assert_not_called()

    def test_malformed_reserve_budget_never_calls_provider(self):
        from gastronomy_v4 import run
        from unittest.mock import Mock
        for budget in (True, False, 1.0, "1", None):
            with self.subTest(budget=budget):
                provider = Mock()
                with self.assertRaisesRegex(ValueError, "Reserve budget"):
                    run("Vienna", "Austria", "unused.json", transport=provider, reserve_budget=budget)
                provider.assert_not_called()


class StrictImageBudgetTests(unittest.TestCase):
    def test_visual_review_rejects_malformed_budgets(self):
        from gastronomy_v4_visual import review
        from unittest.mock import Mock
        for budget in (True, False, -1, 1.5, float("nan"), "2", None):
            with self.subTest(budget=budget):
                provider = Mock()
                with self.assertRaisesRegex(ValueError, "Image budget"):
                    review("unused.json", transport=provider, budget=budget)
                provider.assert_not_called()

    def test_image_generation_rejects_malformed_budgets(self):
        from gastronomy_v4_generate import generate
        from unittest.mock import Mock
        for budget in (True, False, -1, 1.5, float("nan"), "2", None):
            with self.subTest(budget=budget):
                provider = Mock()
                with self.assertRaisesRegex(ValueError, "Image budget"):
                    generate("unused.json", transport=provider, budget=budget)
                provider.assert_not_called()


class FreeVisualRecoveryTests(unittest.TestCase):
    def test_zero_budget_recovers_cached_candidate_after_uncached_candidate(self):
        import hashlib
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock
        from gastronomy_v4_visual import review
        url = "https://example.org/cached.jpg"
        key = hashlib.sha256(json.dumps(["Dish", {}, url], sort_keys=True).encode()).hexdigest()
        cached = {"verdict": "match", "reason": "Verified", "quality": 90}
        report = {"dishes": [{"name": "Dish", "image_candidates": [
            {"image_url": "https://example.org/new.jpg"}, {"image_url": url}]}],
            "visual_review_cache": {key: cached}}
        provider = Mock()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            path.write_text(json.dumps(report), encoding="utf-8")
            result = review(path, transport=provider, budget=0)
            candidates = result["dishes"][0]["image_candidates"]
            self.assertNotIn("visual_review", candidates[0])
            self.assertEqual(candidates[1]["visual_review"], cached)
            self.assertEqual(result["visual_calls_last_run"], 0)
            self.assertEqual(json.loads(path.read_text()), result)
        provider.assert_not_called()


class FreePhotoPipelineTests(unittest.TestCase):
    def test_photo_pipeline_recovers_visual_cache_without_paid_budget(self):
        import os
        from unittest.mock import patch, Mock
        import gastronomy_v4 as v4
        report = {"city": "Vienna", "country": "Austria", "dishes": []}
        provider = Mock(side_effect=AssertionError("Paid call forbidden"))
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fake"}), patch.object(v4, "run", return_value=report), patch.object(v4, "paid_request", provider), patch("gastronomy_v4_images.discover", return_value=report), patch("gastronomy_v4_visual.review", return_value=report) as review, patch("gastronomy_v4_licenses.audit", return_value=report), patch("gastronomy_v4_photo_selection.recover_photos", return_value=report), patch("gastronomy_v4_photo_selection.propose", return_value=report):
            self.assertEqual(v4.main(["--city", "Vienna", "--country", "Austria", "--live", "--photos", "--total-budget", "0"]), 0)
            self.assertEqual([c.kwargs["budget"] for c in review.call_args_list], [0, 0])
        provider.assert_not_called()


class ResearchIsolationTests(unittest.TestCase):
    def test_destination_paths_and_legacy_selection(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        import gastronomy_v4 as v4
        with TemporaryDirectory() as folder:
            root = Path(folder)
            legacy = {"input": {"city": "London", "country": "UK"}, "response": {"example": True}}
            original = json.dumps(legacy)
            (root / "raw-select.json").write_text(original)
            provider = Mock()
            for city, country in (("London", "UK"), ("Vienna", "Austria")):
                report = root / (city + ".json")
                expected = root / (report.name + ".research") / "raw-select.json"
                with patch.object(v4, "select_dishes", side_effect=ValueError("stop after path check")) as select:
                    with self.assertRaisesRegex(ValueError, "stop after path check"):
                        v4.run(city, country, report, transport=provider, max_calls=0)
                    self.assertEqual(select.call_args.args[3], expected)
                if city == "London":
                    self.assertEqual(json.loads(expected.read_text()), legacy)
                else:
                    self.assertFalse(expected.exists())
            self.assertEqual((root / "raw-select.json").read_text(), original)
            provider.assert_not_called()

    def test_existing_scoped_selection_is_not_overwritten(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        import gastronomy_v4 as v4
        with TemporaryDirectory() as folder:
            root = Path(folder)
            report = root / "london.json"
            scoped = root / "london.json.research" / "raw-select.json"
            scoped.parent.mkdir()
            scoped.write_text('{"preserved": true}')
            (root / "raw-select.json").write_text(json.dumps({"input": {"city": "London", "country": "UK"}, "response": {}}))
            provider = Mock()
            with patch.object(v4, "select_dishes", side_effect=ValueError("stop")):
                with self.assertRaisesRegex(ValueError, "stop"):
                    v4.run("London", "UK", report, transport=provider, max_calls=0)
            self.assertEqual(json.loads(scoped.read_text()), {"preserved": True})
            provider.assert_not_called()


class SavedDescriptionRecoveryTests(unittest.TestCase):
    def test_recover_current_and_verified_legacy_formats(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        import gastronomy_v4 as v4
        entries = [{"name": "Example", "english_name": "Example", "category": "restaurant", "origin": "London"}]
        identity = {"city": "London", "country": "UK", "entries": entries}
        response = {"input": v4.prompt("London", "UK", entries), "output": []}
        for saved in (response, {"research_identity": identity, "response": response}):
            with self.subTest(saved=saved), TemporaryDirectory() as folder:
                path = Path(folder) / "raw.json"
                path.write_text(json.dumps(saved))
                provider = Mock()
                with patch.object(v4, "parse", return_value=[]), patch.object(v4, "verify_stories", return_value=([], 0)):
                    outcomes, usage = v4.describe("London", "UK", entries, transport=provider, raw_path=path)
                self.assertEqual(outcomes, [])
                self.assertTrue(usage["reused_raw_response"])
                self.assertEqual(json.loads(path.read_text()), {"research_identity": identity, "response": response})
                provider.assert_not_called()

    def test_unverified_legacy_and_mismatched_identity_preserved(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock
        import gastronomy_v4 as v4
        entries = [{"name": "Example", "english_name": "Example", "category": "restaurant", "origin": "London"}]
        for saved in ({"output": []}, {"research_identity": {"city": "Vienna"}, "response": {}}):
            with self.subTest(saved=saved), TemporaryDirectory() as folder:
                path = Path(folder) / "raw.json"
                original = json.dumps(saved)
                path.write_text(original)
                provider = Mock()
                with self.assertRaises(ValueError):
                    v4.describe("London", "UK", entries, transport=provider, raw_path=path)
                self.assertEqual(path.read_text(), original)
                provider.assert_not_called()


class ImportedResearchIntegrationTests(unittest.TestCase):
    def test_imported_response_recovered_without_provider(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        import gastronomy_v4 as v4
        entries = [{"name": "Example"}]
        identity = {"city": "London", "country": "UK", "entries": entries}
        with TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / "raw-describe-1.json"
            v4.save(root / "legacy-raw-describe-1.json", {"research_identity": identity, "response": {"output": []}})
            self.assertTrue(v4.recover_imported_description(root, target, "London", "UK", entries))
            provider = Mock()
            with patch.object(v4, "parse", return_value=[]), patch.object(v4, "verify_stories", return_value=([], 0)):
                _, usage = v4.describe("London", "UK", entries, transport=provider, raw_path=target)
            self.assertTrue(usage["reused_raw_response"])
            provider.assert_not_called()
            self.assertFalse(v4.recover_imported_description(root, root / "raw-describe-2.json", "London", "UK", entries))

    def test_imported_response_cannot_cross_destinations_or_replace_target(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import gastronomy_v4 as v4
        entries = [{"name": "Example"}]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / "raw-describe-1.json"
            v4.save(root / "legacy-raw-describe-1.json", {"research_identity": {"city": "London", "country": "UK", "entries": entries}, "response": {"output": []}})
            self.assertFalse(v4.recover_imported_description(root, target, "Vienna", "Austria", entries))
            self.assertFalse(target.exists())
            target.write_text("original")
            self.assertFalse(v4.recover_imported_description(root, target, "London", "UK", entries))
            self.assertEqual(target.read_text(), "original")


class MultilingualGeographyTests(unittest.TestCase):
    def audit(self, sentences):
        from gastronomy_v4_geography import auto_approve_selection
        urls = ["https://one.example/a", "https://two.example/b"]
        entry = {"name": "Example", "origin": "UK", "selection_sources": urls}
        report = {"city": "London", "country": "UK", "active": ["Example"], "reserves": [], "entries": {"Example": entry}}
        auto_approve_selection(report, dict(zip(urls, sentences)).__getitem__)
        return entry.get("geographic_approval")

    def test_multilingual_tradition(self):
        self.assertEqual(self.audit(["Example es un plato tradicional de London.", "Example è un piatto tradizionale di London."]), "approved")

    def test_negation_and_origin_not_approved(self):
        for sentence in ["Example is not a classic dish in London.", "Example originated in London.", "Example is a classic dish in London but not traditionally eaten there."]:
            with self.subTest(sentence=sentence):
                self.assertIsNone(self.audit([sentence, sentence]))

    def test_single_source_not_enough(self):
        self.assertIsNone(self.audit(["Example is a classic dish in London.", "Unrelated text."]))


class HistoricalFalsePositiveTests(unittest.TestCase):
    def test_scattered_names_do_not_match(self):
        from gastronomy_v4_verify import check_keywords
        passed, found, missing = check_keywords(["Joseph Malin", "1860"], "Joseph Smith met John Malin in 1860.")
        self.assertFalse(passed)
        self.assertEqual(found, ["1860"])
        self.assertEqual(missing, ["Joseph Malin"])

    def test_reversed_names_do_not_match(self):
        from gastronomy_v4_verify import check_keywords
        self.assertFalse(check_keywords(["Joseph Malin", "1860"], "Malin Joseph was mentioned in 1860.")[0])

    def test_exact_name_and_year_match(self):
        from gastronomy_v4_verify import check_keywords
        self.assertTrue(check_keywords(["Joseph Malin", "1860"], "Joseph Malin was mentioned in 1860.")[0])

    def test_year_substring_does_not_match(self):
        from gastronomy_v4_verify import check_keywords
        self.assertFalse(check_keywords(["Joseph Malin", "1860"], "Joseph Malin appears in reference 18601.")[0])


class HistoricalContradictionTests(unittest.TestCase):
    def flags(self, page):
        return v4.historical_context_flags({"story_type": "history", "story_keywords": ["Joseph Malin"], "languages": {"en": {"history": "Joseph Malin invented the dish."}}}, page)

    def test_english_denial(self):
        self.assertIn("historical_possible_contradiction", self.flags("Joseph Malin did not invent the dish."))

    def test_spanish_denial(self):
        self.assertIn("historical_possible_contradiction", self.flags("No fue Joseph Malin quien inventó el plato."))

    def test_italian_denial(self):
        self.assertIn("historical_possible_contradiction", self.flags("Non fu Joseph Malin a inventare il piatto."))

    def test_affirmative_and_unrelated_denial(self):
        self.assertNotIn("historical_possible_contradiction", self.flags("Joseph Malin invented the dish. John never visited Paris."))


class HistoricalUncertaintyIsolationTests(unittest.TestCase):
    def flags(self, page, kind="history"):
        return v4.historical_context_flags({"story_type": kind, "story_keywords": ["Joseph Malin"], "languages": {"en": {"history": "Joseph Malin invented the dish in 1860."}}}, page)

    def test_unrelated_legend(self):
        self.assertNotIn("historical_uncertainty_in_source", self.flags("Joseph Malin invented the dish in 1860. A legend concerns another town."))

    def test_related_uncertainty_multilingual(self):
        for sentence in ["Legend links Joseph Malin to the dish in 1860.", "La leyenda menciona a Joseph Malin en 1860.", "La leggenda cita Joseph Malin nel 1860."]:
            with self.subTest(sentence=sentence):
                self.assertIn("historical_uncertainty_in_source", self.flags(sentence))

    def test_documented_legend_not_treated_as_history(self):
        self.assertNotIn("historical_uncertainty_in_source", self.flags("Legend links Joseph Malin to the dish in 1860.", "legend"))

    def test_year_anchor_without_keywords(self):
        result = {"story_type": "history", "languages": {"en": {"history": "Created in 1860."}}}
        self.assertIn("historical_uncertainty_in_source", v4.historical_context_flags(result, "Legend dates its creation to 1860."))


class HistoricalAttestationTests(unittest.TestCase):
    def test_first_mention_is_not_creation(self):
        result = {"story_type": "history", "languages": {"en": {"history": "Eton Mess was invented in 1893."}}}
        self.assertIn("historical_attestation_not_creation", v4.historical_context_flags(result, "Eton Mess was first mentioned in 1893."))

    def test_first_mention_correctly_described(self):
        result = {"story_type": "history", "languages": {"en": {"history": "Eton Mess was first mentioned in 1893."}}}
        self.assertNotIn("historical_attestation_not_creation", v4.historical_context_flags(result, "Eton Mess was first mentioned in 1893."))

    def test_translation_year_mismatch(self):
        result = {"languages": {"en": {"history": "Recorded in 1893."}, "es": {"history": "Documentado en 1894."}, "it": {"history": "Documentato nel 1893."}}}
        self.assertIn("historical_translation_year_mismatch", v4.historical_context_flags(result, "Recorded in 1893."))

    def test_translation_year_agreement(self):
        result = {"languages": {"en": {"history": "Recorded in 1893."}, "es": {"history": "Documentado en 1893."}, "it": {"history": "Documentato nel 1893."}}}
        self.assertNotIn("historical_translation_year_mismatch", v4.historical_context_flags(result, "Recorded in 1893."))


class HistoricalAttributionTests(unittest.TestCase):
    def test_unqualified_claim(self):
        result = {"story_type": "history", "languages": {"en": {"history": "The shop invented it in 1738."}}}
        self.assertIn("historical_attribution_requires_qualification", v4.historical_context_flags(result, "The shop claims to have invented it in 1738."))

    def test_qualified_claim(self):
        result = {"story_type": "history", "languages": {"en": {"history": "The shop claims to have invented it in 1738."}}}
        self.assertNotIn("historical_attribution_requires_qualification", v4.historical_context_flags(result, "The shop claims to have invented it in 1738."))

    def test_unrelated_claim(self):
        result = {"story_type": "history", "languages": {"en": {"history": "The shop invented it in 1738."}}}
        self.assertNotIn("historical_attribution_requires_qualification", v4.historical_context_flags(result, "The shop invented it in 1738. Another shop claims to have invented a cake."))

    def test_multilingual_source_claim(self):
        result = {"story_type": "history", "languages": {"en": {"history": "The shop invented it in 1738."}}}
        for page in ("La tienda reivindica su creación en 1738.", "Il negozio rivendica la creazione nel 1738."):
            self.assertIn("historical_attribution_requires_qualification", v4.historical_context_flags(result, page))


class HistoricalTranslationQualificationTests(unittest.TestCase):
    def flags(self, es, en, it):
        result = {"story_type": "history", "languages": {
            "es": {"history": es}, "en": {"history": en}, "it": {"history": it}}}
        return v4.historical_context_flags(result, "Recorded in 1738.")

    def test_missing_english_qualification(self):
        self.assertIn("historical_translation_qualification_mismatch", self.flags(
            "Según la leyenda, en 1738.", "Created in 1738.", "Secondo la leggenda, nel 1738."))

    def test_missing_spanish_qualification(self):
        self.assertIn("historical_translation_qualification_mismatch", self.flags(
            "Creado en 1738.", "According to legend, in 1738.", "Secondo la leggenda, nel 1738."))

    def test_missing_italian_qualification(self):
        self.assertIn("historical_translation_qualification_mismatch", self.flags(
            "Según la leyenda, en 1738.", "According to legend, in 1738.", "Creato nel 1738."))

    def test_consistent_qualification(self):
        self.assertNotIn("historical_translation_qualification_mismatch", self.flags(
            "Según la leyenda, en 1738.", "According to legend, in 1738.", "Secondo la leggenda, nel 1738."))

    def test_consistent_documented_fact(self):
        self.assertNotIn("historical_translation_qualification_mismatch", self.flags(
            "Documentado en 1738.", "Recorded in 1738.", "Documentato nel 1738."))


class HistoricalDecadeTests(unittest.TestCase):
    def test_equivalent_decades(self):
        for value in ("década de 1860", "1860s", "anni 1860"):
            self.assertEqual(v4.historical_date_tokens(value), {("decade", "1860")})

    def test_equivalent_exact_years(self):
        for value in ("año 1860", "in 1860", "nel 1860"):
            self.assertEqual(v4.historical_date_tokens(value), {("year", "1860")})

    def test_decade_is_not_exact_year(self):
        self.assertNotEqual(v4.historical_date_tokens("1860s"), v4.historical_date_tokens("in 1860"))

    def test_different_decades(self):
        self.assertNotEqual(v4.historical_date_tokens("década de 1860"), v4.historical_date_tokens("1870s"))


class HistoricalPrecisionTests(unittest.TestCase):
    def test_equivalent_centuries(self):
        for value in ("siglo XIX", "19th century", "XIX secolo"):
            self.assertEqual(v4.historical_date_tokens(value), {("century", "19")})

    def test_different_centuries(self):
        self.assertNotEqual(v4.historical_date_tokens("siglo XIX"), v4.historical_date_tokens("18th century"))

    def test_equivalent_approximate_years(self):
        for value in ("hacia 1860", "around 1860", "circa 1860"):
            self.assertEqual(v4.historical_date_tokens(value), {("approximate_year", "1860")})

    def test_approximate_is_not_exact(self):
        self.assertNotEqual(v4.historical_date_tokens("around 1860"), v4.historical_date_tokens("in 1860"))

    def test_century_is_not_exact_year(self):
        self.assertNotEqual(v4.historical_date_tokens("19th century"), v4.historical_date_tokens("in 1860"))

    def test_translation_precision_mismatch(self):
        result = {"languages": {"es": {"history": "Hacia 1860."}, "en": {"history": "In 1860."}, "it": {"history": "Circa 1860."}}}
        self.assertIn("historical_translation_year_mismatch", v4.historical_translation_flags(result))


class HistoricalDateRelationTests(unittest.TestCase):
    def relation(self, a, b):
        return v4.historical_date_relation(v4.historical_date_tokens(a), v4.historical_date_tokens(b))

    def test_equivalent(self):
        self.assertEqual(self.relation("siglo XIX", "19th century"), "equivalent")

    def test_decade_overlap(self):
        self.assertEqual(self.relation("1864", "1860s"), "precision_difference")

    def test_century_overlap(self):
        self.assertEqual(self.relation("1860", "19th century"), "precision_difference")

    def test_approximate_overlap(self):
        self.assertEqual(self.relation("1860", "around 1860"), "precision_difference")

    def test_disjoint_years(self):
        self.assertEqual(self.relation("1860", "1870"), "possible_contradiction")

    def test_disjoint_century(self):
        self.assertEqual(self.relation("1860", "18th century"), "possible_contradiction")

    def test_century_boundary(self):
        self.assertEqual(self.relation("1900", "19th century"), "precision_difference")
        self.assertEqual(self.relation("1901", "19th century"), "possible_contradiction")

    def test_missing_date(self):
        self.assertEqual(self.relation("1860", ""), "precision_difference")


class HistoricalCenturyHyphenTests(unittest.TestCase):
    def test_ascii_hyphen(self):
        self.assertEqual(v4.historical_date_tokens("19th-century"), {("century", "19")})

    def test_unicode_hyphens(self):
        for separator in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2015", "\u2212"):
            with self.subTest(separator=separator):
                self.assertEqual(v4.historical_date_tokens("19th" + separator + "century"), {("century", "19")})

    def test_translation_equivalence(self):
        result = {"languages": {"es": {"history": "Siglo XIX."}, "en": {"history": "19th-century dish."}, "it": {"history": "XIX secolo."}}}
        self.assertNotIn("historical_translation_year_mismatch", v4.historical_translation_flags(result))

    def test_hyphen_does_not_hide_contradiction(self):
        self.assertEqual(v4.historical_date_relation(v4.historical_date_tokens("18th-century"), v4.historical_date_tokens("siglo XIX")), "possible_contradiction")

    def test_exact_year_range_preserved(self):
        self.assertEqual(v4.historical_date_tokens("1860–1870"), {("year", "1860"), ("year", "1870")})


class HistoricalIdentityTests(unittest.TestCase):
    def flags(self, es, en, it):
        return v4.historical_identity_flags({"languages": {lang: {"history": story}
            for lang, story in zip(("es", "en", "it"), (es, en, it))}})

    def test_place_aliases(self):
        self.assertEqual(self.flags("En Londres.", "In London.", "A Londra."), [])

    def test_place_difference(self):
        self.assertIn("historical_translation_place_review", self.flags("En Londres.", "In Paris.", "A Londra."))

    def test_same_person(self):
        self.assertEqual(self.flags("Creado por John Smith.", "Created by John Smith.", "Creato da John Smith."), [])

    def test_different_person(self):
        self.assertIn("historical_translation_person_review", self.flags("Creado por John Smith.", "Created by William Smith.", "Creato da John Smith."))

    def test_attribution_not_creation(self):
        self.assertIn("historical_translation_author_role_review", self.flags("Atribuido a John Smith.", "Created by John Smith.", "Attribuito a John Smith."))

    def test_documentation_not_creation(self):
        self.assertIn("historical_translation_author_role_review", self.flags("Documentado por John Smith.", "Created by John Smith.", "Documentato da John Smith."))

    def test_no_identity_claim(self):
        self.assertEqual(self.flags("Plato tradicional.", "Traditional dish.", "Piatto tradizionale."), [])


class HistoricalGeographicAliasTests(unittest.TestCase):
    def flags(self, es, en, it):
        return v4.historical_identity_flags({"languages": {lang: {"history": story}
            for lang, story in zip(("es", "en", "it"), (es, en, it))}})

    def test_southern_europe_aliases(self):
        self.assertEqual(self.flags("Nápoles, Venecia y Atenas.", "Naples, Venice and Athens.", "Napoli, Venezia e Atene."), [])

    def test_country_aliases(self):
        self.assertEqual(self.flags("España, Alemania y Francia.", "Spain, Germany and France.", "Spagna, Germania e Francia."), [])

    def test_british_isles_aliases(self):
        self.assertEqual(self.flags("Gales, Irlanda y Reino Unido.", "Wales, Ireland and United Kingdom.", "Galles, Irlanda e Regno Unito."), [])

    def test_capital_aliases(self):
        self.assertEqual(self.flags("Lisboa, Viena y Bruselas.", "Lisbon, Vienna and Brussels.", "Lisbona, Vienna e Bruxelles."), [])

    def test_different_geography(self):
        self.assertIn("historical_translation_place_review", self.flags("En Nápoles.", "In Venice.", "A Napoli."))

    def test_word_boundaries(self):
        self.assertEqual(self.flags("Una milanesa.", "A traditional dish.", "Un piatto tradizionale."), [])


class HistoricalTitledPersonTests(unittest.TestCase):
    def flags(self, es, en, it):
        return v4.historical_identity_flags({"languages": {lang: {"history": story}
            for lang, story in zip(("es", "en", "it"), (es, en, it))}})

    def test_henry_alias(self):
        self.assertEqual(self.flags("Creado por el rey Enrique VIII.", "Created by King Henry VIII.", "Creato da re Enrico VIII."), [])

    def test_victoria_alias(self):
        self.assertEqual(self.flags("Creado por reina Victoria.", "Created by Queen Victoria.", "Creato da regina Vittoria."), [])

    def test_louis_alias(self):
        self.assertEqual(self.flags("Creado por rey Luis XIV.", "Created by King Louis XIV.", "Creato da re Luigi XIV."), [])

    def test_different_regnal_number(self):
        self.assertIn("historical_translation_person_review", self.flags("Creado por rey Enrique VIII.", "Created by King Henry VII.", "Creato da re Enrico VIII."))

    def test_different_titled_person(self):
        self.assertIn("historical_translation_person_review", self.flags("Creado por reina Victoria.", "Created by Queen Elizabeth.", "Creato da regina Vittoria."))

    def test_ordinary_names_still_distinct(self):
        self.assertIn("historical_translation_person_review", self.flags("Creado por John Smith.", "Created by William Smith.", "Creato da John Smith."))


class HistoricalAuthorRoleTests(unittest.TestCase):
    def flags(self, es, en, it):
        return v4.historical_identity_flags({"languages": {lang: {"history": story}
            for lang, story in zip(("es", "en", "it"), (es, en, it))}})

    def test_articles_and_contractions(self):
        self.assertEqual(self.flags("Creado por el rey Enrique VIII.", "Created by the King Henry VIII.", "Creato dal re Enrico VIII."), [])

    def test_articles_do_not_hide_person_difference(self):
        self.assertIn("historical_translation_person_review", self.flags("Creado por el rey Enrique VIII.", "Created by the King Henry VII.", "Creato dal re Enrico VIII."))

    def test_popularization_equivalence(self):
        self.assertEqual(self.flags("Popularizado por John Smith.", "Popularised by John Smith.", "Reso popolare da John Smith."), [])

    def test_popularization_not_creation(self):
        self.assertIn("historical_translation_author_role_review", self.flags("Popularizado por John Smith.", "Created by John Smith.", "Reso popolare da John Smith."))

    def test_first_documentation_equivalence(self):
        self.assertEqual(self.flags("Documentado por primera vez por John Smith.", "First recorded by John Smith.", "Documentato per la prima volta da John Smith."), [])

    def test_first_documentation_not_creation(self):
        self.assertIn("historical_translation_author_role_review", self.flags("Documentado por primera vez por John Smith.", "Created by John Smith.", "Documentato per la prima volta da John Smith."))

    def test_first_documentation_not_generic_documentation(self):
        self.assertIn("historical_translation_author_role_review", self.flags("Documentado por primera vez por John Smith.", "Recorded by John Smith.", "Documentato per la prima volta da John Smith."))


class HistoricalClaimPolarityTests(unittest.TestCase):
    def flags(self, es, en, it):
        return v4.historical_identity_flags({"languages": {lang: {"history": story}
            for lang, story in zip(("es", "en", "it"), (es, en, it))}})

    def test_consistent_denial(self):
        self.assertEqual(self.flags("No fue creado por John Smith.", "Was not created by John Smith.", "Non fu creato da John Smith."), [])

    def test_denial_versus_assertion(self):
        self.assertIn("historical_translation_polarity_review", self.flags("No fue creado por John Smith.", "Created by John Smith.", "Non fu creato da John Smith."))

    def test_role_swap(self):
        self.assertIn("historical_translation_claim_review", self.flags("Creado por John Smith. Popularizado por William Smith.", "Created by William Smith. Popularized by John Smith.", "Creato da John Smith. Reso popolare da William Smith."))

    def test_multiple_claims_consistent(self):
        self.assertEqual(self.flags("Creado por John Smith. Popularizado por William Smith.", "Popularized by William Smith. Created by John Smith.", "Creato da John Smith. Reso popolare da William Smith."), [])

    def test_negation_does_not_cross_sentence(self):
        self.assertEqual(self.flags("No. Creado por John Smith.", "No. Created by John Smith.", "No. Creato da John Smith."), [])

    def test_internal_contradiction(self):
        self.assertIn("historical_translation_polarity_review", self.flags("Creado por John Smith. No fue creado por John Smith.", "Created by John Smith.", "Creato da John Smith."))


class UniversalReplacementPolicyTests(unittest.TestCase):
    def test_fresh_slot_has_zero_depth(self):
        self.assertEqual(v4.replacement_depth({}, "A"), 0)

    def test_saved_chain_has_two_replacements(self):
        report = {"replacements": [{"replaced": "A", "by": "B"}, {"replaced": "B", "by": "C"}], "reserves": ["D"]}
        self.assertEqual(v4.replacement_depth(report, "C"), 2)
        self.assertFalse(v4.replacement_available(report, "C"))
        self.assertTrue(v4.replacement_available(report, "X"))

    def test_no_reserves(self):
        self.assertFalse(v4.replacement_available({"reserves": []}, "A"))

    def test_cyclic_history_rejected(self):
        with self.assertRaisesRegex(ValueError, "cyclic"):
            v4.replacement_depth({"replacements": [{"replaced": "A", "by": "B"}, {"replaced": "B", "by": "A"}]}, "A")

    def test_replacement_limit_does_not_mutate_report(self):
        report = {"entries": {"C": {}}, "reserves": ["D"], "replacements": [{"replaced": "A", "by": "B"}, {"replaced": "B", "by": "C"}]}
        before = json.dumps(report)
        with self.assertRaisesRegex(ValueError, "limit"):
            v4.replace_dish(report, "C", "insufficient evidence")
        self.assertEqual(json.dumps(report), before)


class PersistentResearchBudgetTests(unittest.TestCase):
    def test_resume_cannot_reset_ceiling(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "budget.json"
            calls = []
            for _ in range(2):
                v4.persistent_research_transport(calls.append, path, "City", "Country", 2)({})
            with self.assertRaisesRegex(ValueError, "Cumulative"):
                v4.persistent_research_transport(calls.append, path, "City", "Country", 2)({})
            self.assertEqual(len(calls), 2)

    def test_failed_dispatch_counts(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "budget.json"
            def fail(payload):
                raise RuntimeError("network")
            with self.assertRaises(RuntimeError):
                v4.persistent_research_transport(fail, path, "City", "Country", 1)({})
            with self.assertRaisesRegex(ValueError, "Cumulative"):
                v4.persistent_research_transport(lambda p: self.fail("paid"), path, "City", "Country", 1)({})

    def test_destination_mismatch(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "budget.json"
            v4.persistent_research_transport(lambda p: None, path, "City", "Country", 2)({})
            with self.assertRaisesRegex(ValueError, "destination"):
                v4.persistent_research_transport(lambda p: self.fail("paid"), path, "Other", "Country", 2)({})

    def test_zero_ceiling(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "budget.json"
            with self.assertRaisesRegex(ValueError, "Cumulative"):
                v4.persistent_research_transport(lambda p: self.fail("paid"), path, "City", "Country", 0)({})

    def test_invalid_ceiling(self):
        for value in (-1, True, 1.5):
            with self.assertRaisesRegex(ValueError, "Cumulative"):
                v4.persistent_research_transport(lambda p: self.fail("paid"), Path("unused"), "City", "Country", value)


class UniversalImageSearchBudgetTests(unittest.TestCase):
    def test_failed_searches_are_bounded_across_resumes(self):
        from gastronomy_v4_images import discover
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            path.write_text(json.dumps({"dishes": [{"name": str(i)} for i in range(5)]}))
            calls = []
            def provider(name):
                calls.append(name)
                raise RuntimeError("offline fixture")
            for _ in range(4):
                report = discover(path, providers=(provider, provider), retry=True)
            self.assertEqual(len(calls), 15)
            self.assertTrue(all(d["image_search_attempts"] == 3 and d["image_status"] == "search_exhausted" for d in report["dishes"]))

    def test_approved_images_are_not_researched(self):
        from gastronomy_v4_images import discover
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            dishes = [{"name": str(i), "image": {"asset": str(i)+".webp"}} for i in range(5)]
            path.write_text(json.dumps({"dishes": dishes}))
            report = discover(path, providers=(lambda n: self.fail("approved image searched"),), retry=True)
            self.assertEqual(report["dishes"], dishes)


class UniversalExhaustionTests(unittest.TestCase):
    def test_history_checks_persist_per_candidate(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "history.json"
            calls = []
            def fetch(url):
                calls.append(url)
                return "evidence"
            for _ in range(2):
                self.assertEqual(v4.bounded_history_fetch(fetch, path, "A")("url"), "evidence")
            self.assertIsNone(v4.bounded_history_fetch(fetch, path, "A")("other"))
            self.assertEqual(v4.bounded_history_fetch(fetch, path, "B")("url"), "evidence")
            self.assertEqual(len(calls), 3)

    def test_photo_exhaustion_archives_and_queues_reserve(self):
        dish = {"name": "A", "image_status": "search_exhausted", "languages": {"es": {"description": "saved"}}}
        report = {"active": ["A", "B"], "reserves": ["C"], "entries": {"A": {}, "B": {}, "C": {}}, "archived_dishes": {}, "replacements": [], "dishes": [dish, {"name": "B", "image": {"asset": "approved.webp"}}]}
        self.assertEqual(v4.replace_exhausted_photos(report), ["A"])
        self.assertEqual(report["active"], ["C", "B"])
        self.assertEqual(report["archived_dishes"]["A"]["saved_dish"], dish)
        self.assertEqual(report["dishes"], [{"name": "B", "image": {"asset": "approved.webp"}}])
        self.assertFalse(report["publication_allowed"])
        self.assertEqual(v4.replace_exhausted_photos(report), [])

    def test_photo_exhaustion_preserves_approved_and_pending_leads(self):
        dishes = [{"name": "A", "image_status": "search_exhausted", "editorial_status": "approved"},
                  {"name": "B", "image_status": "search_exhausted", "image_candidates": [{"id": "lead"}]}]
        report = {"active": ["A", "B"], "reserves": ["C"], "dishes": dishes}
        before = json.dumps(report)
        self.assertEqual(v4.replace_exhausted_photos(report), [])
        self.assertEqual(json.dumps(report), before)


class RejectedPhotoReplacementTests(unittest.TestCase):
    def report(self, candidates, attempts=3):
        return {"active": ["A"], "reserves": ["B"], "entries": {"A": {}, "B": {}},
                "archived_dishes": {}, "replacements": [], "dishes": [
                    {"name": "A", "image_search_attempts": attempts, "image_candidates": candidates}]}

    def test_identity_rejection_at_ceiling(self):
        report = self.report([{"visual_review": {"verdict": "mismatch"}}])
        self.assertEqual(v4.replace_exhausted_photos(report), ["A"])
        self.assertEqual(report["active"], ["B"])

    def test_license_rejection_at_ceiling(self):
        report = self.report([{"license_check": {"status": "restricted_or_unknown"}}])
        self.assertEqual(v4.replace_exhausted_photos(report), ["A"])

    def test_pending_candidate_prevents_replacement(self):
        report = self.report([{"visual_review": {"verdict": "mismatch"}}, {}])
        self.assertEqual(v4.replace_exhausted_photos(report), [])

    def test_rejection_before_ceiling_preserves_candidate(self):
        report = self.report([{"visual_review": {"verdict": "mismatch"}}], 2)
        self.assertEqual(v4.replace_exhausted_photos(report), [])


class FullReplacementPipelineSimulation(unittest.TestCase):
    def test_cli_replaces_and_resumes_with_shared_budget(self):
        import os
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            report = {"city": "Vienna", "country": "Austria", "active": ["A"], "reserves": ["B"],
                      "entries": {"A": {}, "B": {}}, "archived_dishes": {}, "replacements": [],
                      "dishes": [{"name": "A", "image_status": "search_exhausted"}]}
            budgets = []
            calls = []
            def research(city, country, path, transport, max_calls, reserve_budget, allow_partial=False):
                budgets.append(max_calls)
                transport({"fixture": "research"})
                if len(budgets) == 2:
                    saved = json.loads(path.read_text())
                    self.assertEqual(saved["active"], ["B"])
                    self.assertEqual(saved["dishes"], [])
                    report.update(saved)
                    report["dishes"] = [{"name": "B", "image": {"asset": "fixture.webp"}}]
                v4.save(path, report)
                return report
            def stage(path, **kwargs):
                return report
            with patch.dict(os.environ, {"OPENAI_API_KEY": "fake"}), patch.object(v4, "run", side_effect=research), patch.object(v4, "paid_request", side_effect=lambda p: calls.append(p)), patch("gastronomy_v4_images.discover", side_effect=stage), patch("gastronomy_v4_visual.review", side_effect=stage), patch("gastronomy_v4_licenses.audit", side_effect=stage), patch("gastronomy_v4_photo_selection.recover_photos", side_effect=stage), patch("gastronomy_v4_photo_selection.propose", side_effect=stage):
                self.assertEqual(v4.main(["--city", "Vienna", "--country", "Austria", "--live", "--photos", "--output", str(path), "--total-budget", "2"]), 0)
            self.assertEqual(budgets, [2, 1])
            self.assertEqual(len(calls), 2)
            self.assertEqual(report["active"], ["B"])
            self.assertEqual(report["dishes"][0]["name"], "B")
            self.assertEqual(json.loads((path.parent / (path.name + ".research") / "global-paid-budget.json").read_text())["attempts"], 2)


class PartialAndReserveSimulation(unittest.TestCase):
    def test_exhausted_reserves_return_partial_and_resume_without_calls(self):
        from test_v4 import selection_response
        with tempfile.TemporaryDirectory() as folder, patch("gastronomy_v4_select.model", return_value="fake"), patch("gastronomy_v4.model", return_value="fake"):
            path = Path(folder) / "report.json"
            api = FakeApi(bad={"Plat 3"}, selection=selection_response(count=5))
            report = v4.run("Paris", "France", path, api, fetch=lambda url: PAGE, allow_partial=True)
            self.assertEqual(len(report["dishes"]), 4)
            self.assertIn("Plat 3", report["exhausted_candidates"])
            self.assertFalse(report["publication_allowed"])
            self.assertEqual(report["status"], "pending_editorial_review")
            resumed = v4.run("Paris", "France", path, lambda p: self.fail("repeated research"), fetch=lambda url: PAGE, allow_partial=True)
            self.assertEqual(resumed["dishes"], report["dishes"])

    def test_photo_exhaustion_without_reserves_keeps_saved_dish(self):
        dish = {"name": "A", "image_status": "search_exhausted"}
        report = {"active": ["A"], "reserves": [], "entries": {"A": {}}, "archived_dishes": {}, "replacements": [], "dishes": [dish]}
        self.assertEqual(v4.replace_exhausted_photos(report), [])
        self.assertEqual(report["dishes"], [dish])
        self.assertEqual(report["active"], ["A"])

    def test_recover_approved_reserve_before_photo_replacement(self):
        source = "https://example.org/b"
        entry = {"name": "B", "english_name": "B", "origin": "Vienna", "presence": "local",
                 "selection_sources": [source], "geographic_approval": "approved", "geographic_evidence": source}
        report = {"city": "Vienna", "country": "Austria", "active": ["A"], "reserves": [],
                  "entries": {"A": {}}, "archived_dishes": {}, "replacements": [],
                  "approved_reserve_candidates": [entry], "dishes": [{"name": "A", "image_status": "search_exhausted"}]}
        self.assertEqual(v4.replace_exhausted_photos(report), ["A"])
        self.assertEqual(report["active"], ["B"])
        self.assertEqual(report["entries"]["B"], entry)


class ConcurrentBudgetTests(unittest.TestCase):
    def test_parallel_reservations_never_exceed_ceiling(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "budget.json"
            barrier = Barrier(12)
            def worker(i):
                guarded = v4.persistent_research_transport(lambda payload: payload, path, "Vienna", "Austria", 3)
                barrier.wait()
                try:
                    guarded(i)
                    return True
                except ValueError as exc:
                    self.assertIn("budget reached", str(exc))
                    return False
            with ThreadPoolExecutor(max_workers=12) as pool:
                results = list(pool.map(worker, range(12)))
            self.assertEqual(sum(results), 3)
            self.assertEqual(json.loads(path.read_text())["attempts"], 3)
