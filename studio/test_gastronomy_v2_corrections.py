import unittest
import json
from unittest.mock import Mock
from gastronomy_v2 import approval_key
from gastronomy_v2_corrections import propose_translation_correction, propose_history_removal, propose_description_correction, propose_dish_replacement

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

    def test_replacement_excludes_existing_dishes(self):
        dish={"name":"Rejected"}
        report={"city":"City","country":"Country","dishes":[dish,{"name":"Existing"}],"reviews":{}}
        key=approval_key("City","Country",dish)
        report["reviews"][key]={"checks":{"local_identity":{"verdict":"pass"}}}
        transport=Mock()
        self.assertIsNone(propose_dish_replacement(report,dish,transport))
        transport.assert_not_called()
        report["reviews"][key]["checks"]["local_identity"]["verdict"]="fail"
        url="https://example.org/local"
        raw={"name":"Existing","category":"restaurant","local_identity":"Local tradition",
             "sources":[url],"local_identity_sources":[url],
             "languages":{l:{"description":"Description","history":""} for l in ("es","en","it")}}
        part={"type":"output_text","text":json.dumps(raw),"annotations":[{"type":"url_citation","url":url}]}
        transport.return_value={"status":"completed","output":[{"type":"message","content":[part]}]}
        self.assertIsNone(propose_dish_replacement(report,dish,transport)["proposal"])
        raw["name"]="Replacement"
        part["text"]=json.dumps(raw)
        result=propose_dish_replacement(report,dish,transport)
        self.assertEqual(result["proposal"]["name"],"Replacement")
        self.assertEqual(report["dishes"],[{"name":"Rejected"},{"name":"Existing"}])
        self.assertFalse(result["publication_allowed"])

    def test_proposals_persist_without_repeating(self):
        import tempfile
        from pathlib import Path
        from gastronomy_v2_corrections import process_corrections
        dish={"name":"Rejected"}
        key=approval_key("City","Country",dish)
        report={"city":"City","country":"Country","dishes":[dish],
                "reviews":{key:{"checks":{"local_identity":{"verdict":"fail"}}}}}
        transport=Mock(return_value={"status":"incomplete"})
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"research.json"
            process_corrections(report,path,transport)
            restored=json.loads(path.read_text())
            process_corrections(restored,path,transport)
            self.assertEqual(transport.call_count,1)
            self.assertEqual(restored["dishes"],[dish])

    def test_proposal_requires_approval_before_replacement(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from gastronomy_v2_corrections import audit_proposals
        old={"name":"Old"}
        new={"name":"New"}
        key=approval_key("City","Country",old)
        newkey=approval_key("City","Country",new)
        report={"city":"City","country":"Country","dishes":[old],
                "correction_proposals":{"p":{"status":"review_required","original_key":key,
                                             "result":{"proposal":new}}}}
        def review(trial,path,transport,**kwargs):
            trial["reviews"][newkey]={"approved":True}
        with tempfile.TemporaryDirectory() as folder:
            with patch("gastronomy_v2.review_pending",side_effect=review) as mock:
                path=Path(folder)/"research.json"
                audit_proposals(report,path)
                audit_proposals(report,path)
                self.assertEqual(mock.call_count,1)
                self.assertEqual(report["dishes"],[new])
                self.assertEqual(report["superseded_dishes"],[old])

    def test_interrupted_audit_reuses_checkpoint(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from gastronomy_v2_corrections import audit_proposals
        from gastronomy_v2 import save_report
        old,new={"name":"Old"},{"name":"New"}
        key=approval_key("City","Country",old)
        newkey=approval_key("City","Country",new)
        report={"city":"City","country":"Country","dishes":[old],
                "correction_proposals":{"p":{"status":"audit_started","original_key":key,
                                             "result":{"proposal":new}}}}
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"research.json"
            save_report(path.with_name("correction-audit-"+newkey+".json"),
                        {"city":"City","country":"Country","dishes":[new],
                         "reviews":{newkey:{"approved":True}},"check_reviews":{}})
            transport=Mock()
            audit_proposals(report,path,transport,retry_failed=True)
            transport.assert_not_called()
            self.assertEqual(report["dishes"],[new])
