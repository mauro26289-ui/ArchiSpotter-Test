import unittest
from city_evidence import canonical, platform
class EvidenceTests(unittest.TestCase):
    def test_tracking(self):
        self.assertEqual(canonical("https://example.com/a/?utm_source=openai"),canonical("https://example.com/a"))
    def test_meaningful_query(self):
        self.assertNotEqual(canonical("https://example.com/?id=1"),canonical("https://example.com/?id=2"))
    def test_third_party(self):
        self.assertFalse(platform("https://barcelona.place/b/la-traga-street-food/","google"))
        self.assertFalse(platform("https://tamararestaurant.es/restaurante/la-traga-street-food/","tripadvisor"))
