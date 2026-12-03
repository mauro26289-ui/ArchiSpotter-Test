import unittest
from gastronomy_v2 import parse_json_text,source_inventory
class ResponseTests(unittest.TestCase):
    def test_fenced_json(self):
        self.assertEqual(parse_json_text([{"text":"```json\n{\"dishes\":[]}\n```"}]),{"dishes":[]})
        with self.assertRaises(ValueError):
            parse_json_text([{"text":"prose {\"dishes\":[]}"}])
    def test_consulted_not_cited(self):
        response={"output":[{"type":"web_search_call","action":{"sources":[{"url":"https://example.org/consulted"}]}},{"type":"message","content":[{"annotations":[{"type":"url_citation","url":"https://example.org/cited"}]}]}]}
        self.assertEqual(source_inventory(response),{"cited":["https://example.org/cited"],"consulted":["https://example.org/consulted"]})
