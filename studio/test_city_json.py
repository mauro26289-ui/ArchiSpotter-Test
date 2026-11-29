import unittest
from city_discovery import parse_object
class JsonTests(unittest.TestCase):
    def test_object(self):
        self.assertEqual(parse_object('{"dishes":[]}'),{"dishes":[]})
    def test_fenced(self):
        self.assertEqual(parse_object('```json\n{"dishes":[]}\n```'),{"dishes":[]})
    def test_invalid(self):
        for value in ("","Here are the dishes","[]","null"):
            with self.assertRaises(ValueError): parse_object(value)
