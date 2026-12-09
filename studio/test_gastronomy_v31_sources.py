import unittest
from gastronomy_v31_sources import audit
class Sources(unittest.TestCase):
    def test_cache_and_retry(self):
        r={"city":"X","country":"Y","dishes":[{"name":"A","sources":["https://example.org/a","https://example.org/b"]},{"name":"B","sources":["https://example.org/a"]}]}
        calls=[]
        def probe(u):
            calls.append(u)
            return {"status":"retryable" if u.endswith("/b") else "reachable_unverified"}
        first=audit(r,probe)
        self.assertEqual(len(calls),2)
        self.assertFalse(first["dishes"][0]["content_verified"])
        calls.clear()
        audit(r,probe,first["cache"])
        self.assertEqual(calls,["https://example.org/b"])
