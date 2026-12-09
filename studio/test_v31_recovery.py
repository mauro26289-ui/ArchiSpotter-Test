import unittest
import json
from gastronomy_v3 import validate_response

def response(dishes):
    return {"output":[{"type":"message","content":[{"type":"output_text","text":json.dumps({"dishes":dishes})}]}]}
def dish(name,valid=True):
    desc=" ".join(["A detailed culinary description with ingredients and preparation"]*4) if valid else name
    return dict(name=name,es=desc,en=desc,it=desc,category="restaurant",sources=["https://example.org/food"])
class RecoveryTests(unittest.TestCase):
    def test_placeholder(self):
        self.assertEqual(validate_response(response([dish("Bacalhau",False)]),["Bacalhau"])[0],[None])
    def test_variants(self):
        self.assertEqual(validate_response(response([dish("Bacalhau à brás")]),["Bacalhau"])[0],[None])
    def test_partial(self):
        result,_=validate_response(response([dish("B"),dish("A",False),dish("C")]),["A","B"])
        self.assertIsNone(result[0])
        self.assertIsNotNone(result[1])
    def test_duplicate(self):
        self.assertEqual(validate_response(response([dish("A"),dish("A")]),["A"])[0],[None])
    def test_single(self):
        self.assertIsNotNone(validate_response(response([dish("Bacalhau")]),["Bacalhau"])[0][0])
