import json,tempfile,unittest
from pathlib import Path
from gastronomy_v4_photo_selection import propose,recover_photos

class PhotoSelectionTests(unittest.TestCase):
    def test_selective_recovery(self):
        def candidate(url,w=800):
            return dict(image_url=url,width=w,height=w,visual_review={"verdict":"match"},license_check=dict(status="license_candidate",author="A",evidence="https://example.org",license_url="https://creativecommons.org/licenses/by/4.0",scope="test"))
        low=candidate("https://example.org/low.jpg",300)
        high=candidate("https://example.org/high.jpg")
        rejected=dict(candidate("https://example.org/rejected.jpg"),visual_review={"verdict":"mismatch"})
        pending=dict(candidate("https://example.org/pending.jpg"),visual_review={"verdict":"uncertain"})
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            p.write_text(json.dumps({"dishes":[{"name":"approved","image":{"approved":True}},{"name":"ranked","image_candidates":[low,high]},{"name":"failed","image_candidates":[rejected],"languages":{"es":"saved"}},{"name":"pending","image_candidates":[pending]},{"name":"empty"}]}))
            calls=[]
            def provider(name):
                calls.append(name)
                return [dict(page="https://example.org/file",image_url="https://example.org/rejected.jpg?size=large",license="CC BY",license_url="https://creativecommons.org/licenses/by/4.0"),dict(page="https://example.org/new",image_url="https://example.org/new.jpg",license="CC BY",license_url="https://creativecommons.org/licenses/by/4.0")]
            r=recover_photos(p,(provider,))
            self.assertEqual(calls,["failed","empty"])
            self.assertEqual(r["dishes"][1]["automatic_photo_proposal"],high)
            self.assertEqual(r["dishes"][2]["languages"],{"es":"saved"})
            self.assertEqual(len(r["dishes"][2]["image_candidates"]),1)
            self.assertEqual(r["dishes"][0]["image"],{"approved":True})
            self.assertFalse(r["publication_allowed"])
