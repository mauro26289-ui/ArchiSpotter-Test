import json
import tempfile
import unittest
from pathlib import Path
from gastronomy_package import build

class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.scope={"city":"Test City","country":"Test Country"}
        self.dish={"name":"Test dish","category":"restaurant","languages":{lang:{"description":"Test","history":""} for lang in ("es","en","it")}}
        self.write("studio-gastronomy/gastronomy.json",dishes=[self.dish])
    def write(self,path,**data):
        p=self.root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps({**self.scope,**data}))
    def test_missing_artifacts(self):
        result=build(self.root)
        self.assertEqual(set(result["missing_artifacts"]),{"registry","licenses","restaurants"})
        self.assertFalse(result["publication_allowed"])
        self.assertFalse(result["dishes"][0]["documentary_complete"])
    def test_wrong_city(self):
        self.write("studio-output/licenses.json",city="Other City",dishes=[])
        with self.assertRaises(ValueError):
            build(self.root)
    def test_candidate_gates(self):
        self.write("studio-gastronomy/verified-registry.json",dishes=[dict(self.dish,pending_checks=[],verified_checks={k:{"verdict":"pass"} for k in ("local_identity","category","description","origin")})])
        photo={"id":"1","review_status":"visual_candidate","license_check":{"status":"license_candidate"}}
        self.write("studio-output/licenses.json",dishes=[{"name":self.dish["name"],"candidates":[photo,dict(photo,id="2",license_check={"status":"error"}),dict(photo,id="3",review_status="visual_rejected")]}])
        venue={"name":"Test venue","dishes":[self.dish["name"]]}
        self.write("studio-restaurant-review/consolidated-evidence.json",candidates=[{"draft":venue,"status":"ready_for_final_review"},{"draft":venue,"status":"pending_review"}])
        result=build(self.root)
        row=result["dishes"][0]
        self.assertTrue(row["documentary_complete"])
        self.assertEqual(row["photo_candidates"],[photo])
        self.assertEqual(row["restaurant_candidates"],[venue])
        self.assertFalse(row["publication_allowed"])
