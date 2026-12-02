import unittest
import io, json
from unittest.mock import patch
from photo_license import inspect
from photo_review import apply_review
from photo_search import assess
from photo_review import rank_candidate
class PhotoTests(unittest.TestCase):
    def test_exact_name_priority(self):
        dish={"name":"Pa amb tomàquet","queries":["bread with tomato"],"visual_criteria":"bread"}
        a={"description":"Pa amb tomaquet","source":"https://example.com/a","width":1000,"height":1000}
        b={"description":"pizza","source":"https://example.com/b","width":4000,"height":4000}
        self.assertLess(rank_candidate(a,dish),rank_candidate(b,dish))
    def test_illustration(self):
        row={"provider":"Pexels","description":"heart illustration","source":"https://www.pexels.com/photo/example-123/","width":1000,"height":1000,"author":"A","preview":"https://images.pexels.com/photos/123/example.jpg","license_url":"https://www.pexels.com/license/"}
        self.assertEqual(assess(row,{"visual_criteria":"bread"}),"unrelated_metadata")
    def test_license_gate(self):
        row={"provider":"Pexels","description":"traditional food","source":"https://www.pexels.com/photo/example-123/","width":1000,"height":1000,"author":"A","preview":"https://images.pexels.com/photos/123/example.jpg","license_url":"https://www.pexels.com/license/"}
        self.assertIsNone(assess(row,{}))
        for changes in ({"license_url":"https://example.com/license"},{"provider":"unknown"},{"source":"https://example.com/photo"},{"license_url":"http://www.pexels.com/license/"}):
            with self.subTest(changes=changes):
                self.assertEqual(assess(dict(row,**changes),{}),"unverified_license")

    def test_provider_license_identity(self):
        fixtures=[
            ("Pexels","123","PEXELS_API_KEY",{"id":123,"url":"https://www.pexels.com/photo/example-123/","photographer":"A","src":{"medium":"https://images.pexels.com/photos/123/example.jpg"}}),
            ("Unsplash","abc","UNSPLASH_ACCESS_KEY",{"id":"abc","links":{"html":"https://unsplash.com/photos/abc"},"user":{"name":"A"},"urls":{"small":"https://images.unsplash.com/photo-example"}})
        ]
        for provider,pid,key,data in fixtures:
            source=data["url"] if provider=="Pexels" else data["links"]["html"]
            preview=next(iter((data.get("src") or data["urls"]).values()))
            row={"provider":provider,"id":pid,"source":source,"preview":preview,"author":"A"}
            with self.subTest(provider=provider), patch.dict("os.environ",{key:"test-key"}), patch("photo_license.urllib.request.urlopen",side_effect=lambda *a,**k:io.BytesIO(json.dumps(data).encode())):
                self.assertEqual(inspect(row)["status"],"license_candidate")
                for change in ({"author":"B"},{"preview":"https://example.com/wrong.jpg"},{"source":"https://example.com/wrong"},{"id":"999"}):
                    self.assertEqual(inspect(dict(row,**change))["status"],"exact_photo_mismatch")

    def test_missing_license_credentials(self):
        with patch.dict("os.environ",{"PEXELS_API_KEY":""}), patch("photo_license.urllib.request.urlopen") as request:
            self.assertEqual(inspect({"provider":"Pexels","id":"123"})["status"],"missing_key")
            request.assert_not_called()

    def test_cached_visual_review_validation(self):
        row={}
        apply_review(row,{"match":"yes","quality":85,"reason":"correct dish"})
        self.assertEqual(row["review_status"],"visual_candidate")
        for result in ({"match":"yes","quality":101,"reason":"bad"},{"match":"yes","quality":True,"reason":"bad"},{"match":"unknown","quality":90,"reason":"bad"}):
            with self.assertRaises(ValueError):
                apply_review({},result)

    def test_license_resume_exact_scope(self):
        import tempfile,sys
        from pathlib import Path
        import photo_license
        row={"provider":"Pexels","id":"123","source":"https://www.pexels.com/photo/example-123/","preview":"https://images.pexels.com/photos/123/example.jpg","author":"A","license_url":"https://www.pexels.com/license/","review_status":"visual_candidate"}
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"review.json"
            output=Path(tmp)/"licenses.json"
            def save(candidate,city="Example"):
                source.write_text(json.dumps({"city":city,"country":"Example","dishes":[{"name":"Dish","candidates":[candidate]}]}))
            save(row)
            with patch.object(sys,"argv",["license","--input",str(source),"--output",str(output)]), patch.object(photo_license,"inspect",return_value={"status":"license_candidate","evidence":row["source"]}) as request:
                photo_license.main()
                photo_license.main()
                self.assertEqual(request.call_count,1)
                save(dict(row,author="B"))
                photo_license.main()
                self.assertEqual(request.call_count,2)
                save(dict(row,author="B"),city="Other")
                photo_license.main()
                self.assertEqual(request.call_count,3)
                self.assertFalse(json.loads(output.read_text())["publication_allowed"])
