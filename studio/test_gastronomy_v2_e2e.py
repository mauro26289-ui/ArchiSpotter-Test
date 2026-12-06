import unittest,json,tempfile
from pathlib import Path
from unittest.mock import patch
from gastronomy_v2 import research,run_modules,save_report,REVIEW_CHECKS

class EndToEndTests(unittest.TestCase):
    def test_full_pipeline_resume(self):
        url="https://example.org/local"
        dishes=[{"name":"Dish "+str(i),"category":"restaurant","local_identity":"Local tradition",
                 "sources":[url],"local_identity_sources":[url],
                 "languages":{l:{"description":"Ingredients "+str(i),"history":""} for l in ("es","en","it")}}
                for i in range(5)]
        def response(data):
            return {"status":"completed","output":[{"type":"message","content":[{"type":"output_text",
                "text":json.dumps(data),"annotations":[{"type":"url_citation","url":url}]}]}]}
        report=research("City","Country",lambda payload:response({"dishes":dishes}))
        checks={k:{"verdict":"pass","explanation":"Supported","sources":[url]} for k in REVIEW_CHECKS}
        from gastronomy_v2_restaurants import RESTAURANT_CHECKS
        restaurant={"name":"Place","address":"Street 1","category":"restaurant",
                    "dishes":["Dish 0"],"menu_sources":[url],"location_sources":[url],
                    "latitude":40,"longitude":-3,
                    "ratings":[{"platform":"A","score":4.6,"review_count":10,"source":url}]}
        restaurant_checks={k:{"verdict":"pass","explanation":"Supported","sources":[url]}
                           for k in RESTAURANT_CHECKS}
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"research.json"
            save_report(path,report)
            with patch("gastronomy_v2.request",return_value=response({"checks":checks})) as audit, \
                 patch("gastronomy_v2_restaurants.request",side_effect=[response({"candidates":[restaurant]}),response({"checks":restaurant_checks})]) as restaurants, \
                 patch("gastronomy_v2_photos.os.environ",{}):
                # Inject the fallback at its actual import site; no external network.
                from unittest.mock import Mock
                candidate={"id":"test-photo","original_provider":"flickr",
                           "source":"https://www.flickr.com/photos/author/123/",
                           "claimed_license":"by","license_verified":False,
                           "publication_allowed":False}
                discover=Mock(return_value=[candidate])
                verify=Mock(return_value=dict(candidate,original_license_confirmed=True,
                            automated_visual_review_authorized=False))
                visual=Mock(side_effect=AssertionError("Unauthorized visual review"))
                # The real fallback is supplied with an offline discovery transport.
                import gastronomy_v2_photo_pipeline as pipeline
                # Recover real implementation from the saved module reference below.
                with patch.object(pipeline,"process_openverse",side_effect=lambda m,p,**kw: real_openverse(m,p,discover_fn=discover,verify_fn=verify,**kw)), \
                     patch("gastronomy_v2_photos.visual_review",visual):
                    run_modules(report,path)
                    counts=(audit.call_count,restaurants.call_count,discover.call_count,verify.call_count)
                    self.assertEqual(counts,(10,2,5,1))
                    run_modules(json.loads(path.read_text()),path)
                    self.assertEqual((audit.call_count,restaurants.call_count,discover.call_count,verify.call_count),counts)
                package=json.loads((path.parent/"package.json").read_text())
                self.assertEqual(package["text_approved_count"],5)
                self.assertFalse(package["publication_allowed"])
                self.assertTrue(package["restaurant_registry"]["candidates"][0]["approved"])
                self.assertFalse(package["restaurant_registry"]["candidates"][0]["publication_allowed"])
                self.assertEqual(len(package["openverse_registry"]["records"]),5)
                evidence=list(package["openverse_registry"]["verifications"].values())
                self.assertEqual(len(evidence),1)
                self.assertTrue(evidence[0]["original_license_confirmed"])
                self.assertFalse(evidence[0]["publication_allowed"])
                self.assertFalse(evidence[0]["license_verified"])
                visual.assert_not_called()

from gastronomy_v2_openverse import process_openverse as real_openverse
