import unittest
from gastronomy_v31_editorial import review,fingerprint
class Editorial(unittest.TestCase):
    def test_approval_invalidated_only_when_text_changes(self):
        a={"name":"A","languages":{"es":{"description":"Original"}},"sources":["https://example.org"]}
        b={"name":"B","languages":{"es":{"description":"Other"}},"sources":["https://example.org"]}
        decisions={d["name"]:{"fingerprint":fingerprint(d),"decision":"approved","evidence":[{"url":d["sources"][0],"claim":"origin","excerpt":"Evidence"}]} for d in (a,b)}
        self.assertTrue(all(x["status"]=="editorially_approved" for x in review({"dishes":[a,b]},decisions)))
        a["languages"]["es"]["description"]="Changed"
        self.assertEqual([x["status"] for x in review({"dishes":[a,b]},decisions)],["pending_editorial_review","editorially_approved"])
        self.assertEqual(review({"dishes":[b]}, {})[0]["status"],"pending_editorial_review")
