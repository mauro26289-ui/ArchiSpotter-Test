import unittest
import json
from unittest.mock import Mock
from gastronomy_v2 import approval_key
from gastronomy_v2_corrections import propose_translation_correction, propose_history_removal, propose_description_correction

class CorrectionTests(unittest.TestCase):
    def test_only_translations_can_change(self):
        dish={"name":"Dish","languages":{l:{"description":"Text","history":""} for l in ("es","en","it")}}
        key=approval_key("City","Country",dish)
        checks={k:{"verdict":"pass"} for k in ("local_identity","category","description","history","translations")}
        report={"city":"City","country":"Country","reviews":{key:{"checks":checks}}}
        transport=Mock()
        self.assertIsNone(propose_translation_correction(report,dish,transport))
        transport.assert_not_called()
        checks["translations"]["verdict"]="fail"
        raw={l:{"description":"Corrected","history":""} for l in ("en","it")}
        transport.return_value={"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":json.dumps(raw)}]}]}
        result=propose_translation_correction(report,dish,transport)
        self.assertEqual(result["proposal"]["languages"]["es"],dish["languages"]["es"])
        self.assertEqual(dish["languages"]["it"]["description"],"Text")
        self.assertFalse(result["publication_allowed"])

    def test_optional_history_removal_preserves_description(self):
        dish={"name":"Dish","sources":["https://example.org"],"languages":{
            l:{"description":"Ingredients","history":"Unsupported story"} for l in ("es","en","it")}}
        key=approval_key("City","Country",dish)
        checks={k:{"verdict":"pass"} for k in ("local_identity","category","description","history")}
        report={"city":"City","country":"Country","reviews":{key:{"checks":checks}}}
        self.assertIsNone(propose_history_removal(report,dish))
        checks["history"]["verdict"]="uncertain"
        result=propose_history_removal(report,dish)
        self.assertEqual(result["proposal"]["sources"],dish["sources"])
        for lang in dish["languages"]:
            self.assertEqual(result["proposal"]["languages"][lang]["history"],"")
            self.assertEqual(result["proposal"]["languages"][lang]["description"],"Ingredients")
            self.assertEqual(dish["languages"][lang]["history"],"Unsupported story")
        self.assertFalse(result["publication_allowed"])

    def test_description_correction_preserves_history(self):
        dish={"name":"Dish","category":"restaurant","sources":["https://example.org/old"],
              "languages":{l:{"description":"Old","history":"History"} for l in ("es","en","it")}}
        key=approval_key("City","Country",dish)
        checks={k:{"verdict":"pass"} for k in ("local_identity","category","description")}
        report={"city":"City","country":"Country","reviews":{key:{"checks":checks}}}
        transport=Mock()
        self.assertIsNone(propose_description_correction(report,dish,transport))
        transport.assert_not_called()
        checks["description"]["verdict"]="fail"
        url="https://example.org/new"
        raw={"descriptions":{l:"New" for l in ("es","en","it")},"sources":[url]}
        part={"type":"output_text","text":json.dumps(raw),"annotations":[]}
        transport.return_value={"status":"completed","output":[{"type":"message","content":[part]}]}
        self.assertIsNone(propose_description_correction(report,dish,transport)["proposal"])
        part["annotations"]=[{"type":"url_citation","url":url}]
        result=propose_description_correction(report,dish,transport)
        self.assertEqual(result["proposal"]["languages"]["es"]["history"],"History")
        self.assertEqual(result["proposal"]["languages"]["es"]["description"],"New")
        self.assertEqual(dish["languages"]["es"]["description"],"Old")
        self.assertFalse(result["publication_allowed"])
