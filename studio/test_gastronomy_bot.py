import unittest,tempfile
from pathlib import Path
from gastronomy_bot import run,validate_dish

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
            r=run("Test","Test",1,True,lambda p:next(responses),Path(folder))
            self.assertEqual(r["status"],"pending_independent_review")
            self.assertFalse(r["publication_allowed"])
            self.assertNotIn("venues",r)
    def test_missing_evidence(self):
        errors,_=validate_dish({"category":"restaurant","origin_kind":"legend","sources":[]},[])
        self.assertIn("independent_source_hosts",errors)
        self.assertIn("text_es",errors)
