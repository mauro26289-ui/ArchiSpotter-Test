import unittest,tempfile
from pathlib import Path
from gastronomy_bot import run,validate_dish,correct_and_audit

class GastronomyTests(unittest.TestCase):
    def test_dry_run(self):
        with tempfile.TemporaryDirectory() as folder:
            def forbidden(prompt): self.fail("Unexpected API call")
            r=run("Madrid","España",1,research=forbidden,out=Path(folder))
            self.assertEqual(r["status"],"planned")
    def test_mock_research(self):
        urls=["https://example.org/a","https://example.net/b"]
        responses=iter([({"dishes":[{"name":"Test dish","category":"restaurant"}]},urls),({"origin_kind":"uncertain","languages":{"es":{"description":"Plato","history":"Origen incierto"},"en":{"description":"Dish","history":"Unknown origin"},"it":{"description":"Piatto","history":"Origine incerta"}},"sources":urls},urls)])
        with tempfile.TemporaryDirectory() as folder:
            r=run("Test","Test",1,True,lambda p:next(responses),Path(folder),audit_enabled=False)
            self.assertEqual(r["status"],"pending_independent_review")
            self.assertFalse(r["publication_allowed"])
            self.assertNotIn("venues",r)
    def test_missing_evidence(self):
        errors,_=validate_dish({"category":"restaurant","origin_kind":"legend","sources":[]},[])
        self.assertIn("independent_source_hosts",errors)
        self.assertIn("text_es",errors)

    def test_correction_and_reaudit(self):
        urls=["https://example.org/a","https://example.net/b"]
        row={"name":"Dish","category":"restaurant","origin_kind":"uncertain","languages":{"es":{"description":"Plato","history":"Origen incierto"},"en":{"description":"Dish","history":"Unknown origin"},"it":{"description":"Piatto","history":"Origine incerta"}},"sources":urls,"cited_urls":urls}
        keys=("local_identity","category","description","origin","translations")
        good={"checks":{k:{"verdict":"pass","explanation":"Supported","source_urls":urls} for k in keys}}
        bad={"checks":{**good["checks"],"origin":{"verdict":"fail","explanation":"Unsupported","source_urls":urls}}}
        replies=iter([(bad,urls),(row,urls),(good,urls)])
        result=correct_and_audit("Test","Test",row,lambda p:next(replies))
        self.assertEqual(result["status"],"audited_candidate")
        self.assertEqual(len(result["audit_history"]),2)
    def test_failed_correction_blocks(self):
        row={"name":"Dish","cited_urls":[]}
        result=correct_and_audit("Test","Test",row,lambda p:({},[]))
        self.assertEqual(result["status"],"needs_review")
        self.assertEqual(len(result["audit_history"]),2)
