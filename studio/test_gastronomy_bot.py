import unittest,tempfile,json,os
from unittest.mock import patch,MagicMock
from pathlib import Path
from gastronomy_bot import run,validate_dish,correct_and_audit,reuse_rows
from gastronomy_document import document,editorial

class GastronomyTests(unittest.TestCase):
    def test_dry_run(self):
        with tempfile.TemporaryDirectory() as folder:
            def forbidden(prompt): self.fail("Unexpected API call")
            r=run("Madrid","España",1,research=forbidden,out=Path(folder))
            self.assertEqual(r["status"],"planned")
    def test_mock_research(self):
        urls=["https://example.org/a","https://example.net/b"]
        responses=iter([({"dishes":[{"name":"Test dish","category":"restaurant"}]},urls),({"origin_kind":"uncertain","languages":{"es":{"description":"Plato","history":"Origen incierto"},"en":{"description":"Dish","history":"Unknown origin"},"it":{"description":"Piatto","history":"Origine incerta"}},"sources":urls,"facts":[{"text":"Test fact","sources":urls}]},urls)])
        with tempfile.TemporaryDirectory() as folder:
            r=run("Test","Test",1,True,lambda p:next(responses),Path(folder),audit_enabled=False,write=lambda p: {"languages":{"es":{"description":"Plato","history":"Origen incierto"},"en":{"description":"Dish","history":"Unknown origin"},"it":{"description":"Piatto","history":"Origine incerta"}}})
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
        replies=iter([(bad,urls),({"origin_kind":"uncertain","facts":[{"text":"Test fact","sources":urls}]},urls),(good,urls)])
        result=correct_and_audit("Test","Test",row,lambda p:next(replies),write=lambda p:{"languages":row["languages"]})
        self.assertEqual(result["status"],"audited_candidate")
        self.assertEqual(len(result["audit_history"]),2)
    def test_failed_correction_blocks(self):
        row={"name":"Dish","cited_urls":[]}
        result=correct_and_audit("Test","Test",row,lambda p:({},[]),write=lambda p:self.fail("No editorial call without documented facts"))
        self.assertEqual(result["status"],"needs_review")
        self.assertEqual(len(result["audit_history"]),1)
        self.assertIn("revision_rejected",result["audit_history"][0])

    def test_document_rejects_unretrieved_urls(self):
        urls=["https://example.org/a"]
        result=document("Test","Test",{"name":"Dish"},lambda p:({"facts":[{"text":"Valid","sources":urls},{"text":"Invalid","sources":["https://example.net/b"]}]},urls))
        self.assertEqual(len(result["facts"]),1)
        self.assertEqual(result["origin_kind"],"uncertain")

    def test_reuse_selection_skips_discovery(self):
        urls=["https://example.org/a","https://example.net/b"]
        calls=[]
        def research(prompt):
            calls.append(prompt)
            return {"origin_kind":"uncertain","facts":[{"text":"Test fact","sources":urls}]},urls
        languages={"es":{"description":"Plato","history":"Origen incierto"},"en":{"description":"Dish","history":"Unknown origin"},"it":{"description":"Piatto","history":"Origine incerta"}}
        with tempfile.TemporaryDirectory() as folder:
            result=run("Test","Test",1,True,research,Path(folder),audit_enabled=False,write=lambda p:{"languages":languages},selection=({"dishes":[{"name":"Dish","category":"restaurant"}]},urls))
            self.assertEqual(len(calls),1)
            self.assertEqual(result["status"],"pending_independent_review")
            self.assertFalse(result["publication_allowed"])

    def test_legacy_categories(self):
        previous={"dishes":[{"name":"Crema catalana","category":"dessert"},{"name":"Escudella","category":"sopa tradicional catalana"}]}
        self.assertEqual([r["category"] for r in reuse_rows(previous)],["restaurant","restaurant"])

    def test_invalid_selection_before_paid_calls(self):
        with tempfile.TemporaryDirectory() as folder:
            def forbidden(prompt):self.fail("Unexpected paid call")
            with self.assertRaisesRegex(ValueError,"Invalid selected category"):
                run("Test","Test",2,True,forbidden,Path(folder),selection=({"dishes":[{"name":"A","category":"restaurant"},{"name":"B","category":"invalid"}]},[]))

    def test_resume_uses_existing_documentation_without_web(self):
        urls=["https://example.org/a","https://example.net/b"]
        def forbidden(prompt): self.fail("Resume must not repeat documentary web research")
        languages={"es":{"description":"Plato","history":"Historia"},"en":{"description":"Dish","history":"History"},"it":{"description":"Piatto","history":"Storia"}}
        previous={"city":"Barcelona","country":"España","selection_sources":urls,"dishes":[
            {"name":name,"category":"restaurant","documentation":{"facts":[{"text":"A previously checked fact","sources":urls}],"origin_kind":"uncertain","cited_urls":urls}}
            for name in ("Pa amb tomàquet","Crema catalana")
        ]}
        with tempfile.TemporaryDirectory() as folder:
            result=run("Barcelona","España",2,True,forbidden,Path(folder),audit_enabled=False,
                       write=lambda p:{"languages":languages},resume=previous,only_dish="Pa amb tomàquet")
            self.assertEqual(result["requested_dishes"],2)
            self.assertEqual(result["dishes"][1],previous["dishes"][1])
            self.assertEqual(result["status"],"needs_review")
            self.assertEqual(result["dishes"][0]["documentation"],previous["dishes"][0]["documentation"])
            self.assertFalse(result["publication_allowed"])

    def test_editorial_api_strict_schema_parses_languages(self):
        languages={"es":{"description":"Plato","history":"Historia"},"en":{"description":"Dish","history":"History"},"it":{"description":"Piatto","history":"Storia"}}
        fake=MagicMock()
        fake.__enter__.return_value=fake
        fake.__exit__.return_value=False
        fake.read.return_value=json.dumps({"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":json.dumps({"languages":languages})}]}]}).encode()
        with patch.dict(os.environ,{"OPENAI_API_KEY":"test-only"}),patch("urllib.request.urlopen",return_value=fake) as request:
            self.assertEqual(editorial("test")["languages"],languages)
            payload=json.loads(request.call_args.args[0].data.decode())
            self.assertEqual(payload["text"]["format"]["type"],"json_schema")
            self.assertEqual(payload["text"]["format"]["schema"]["properties"]["languages"]["required"],["es","en","it"])

    def test_resume_audits_existing_text_without_redrafting(self):
        urls=["https://example.org/a","https://example.net/b"]
        languages={"es":{"description":"Plato","history":"Historia"},"en":{"description":"Dish","history":"History"},"it":{"description":"Piatto","history":"Storia"}}
        doc={"facts":[{"text":"Fact","sources":urls}],"origin_kind":"uncertain","cited_urls":urls}
        row={"name":"Dish","category":"restaurant","origin_kind":"uncertain","languages":languages,"sources":urls,"cited_urls":urls,"documentation":doc}
        previous={"city":"Test","country":"Test","dishes":[row]}
        def research(prompt):
            return {"checks":{k:{"verdict":"pass","explanation":"Supported","source_urls":[] if k=="translations" else urls} for k in ("local_identity","category","description","origin","translations")}},urls
        def forbidden(prompt): self.fail("Unexpected redraft")
        with tempfile.TemporaryDirectory() as folder:
            result=run("Test","Test",1,True,research,Path(folder),write=forbidden,resume=previous)
            self.assertEqual(result["dishes"][0]["status"],"audited_candidate")
            self.assertEqual(result["dishes"][0]["languages"],languages)

    def test_document_deduplicates_and_corrects_category(self):
        urls=["https://example.org/a","https://example.net/b"]
        fact={"text":"Fact","sources":urls}
        result=document("Test","Test",{"name":"Dish","category":"street_food"},lambda p:({"category":"restaurant","facts":[fact,fact],"origin_kind":"uncertain"},urls))
        self.assertEqual(len(result["facts"]),1)
        self.assertEqual(result["category"],"restaurant")

    def test_publisher_independence(self):
        from gastronomy_audit import publisher
        self.assertEqual(publisher("https://fr.example.com/a"),publisher("https://www.example.com/b"))
        self.assertIsNone(publisher("https://mirror.example/content/wikipedia_en_all/a"))
        self.assertNotEqual(publisher("https://example.org/a"),publisher("https://example.net/b"))

    def test_audit_rejects_unretrieved_sources(self):
        from gastronomy_audit import audit_dish, CHECKS
        urls=["https://example.org/a","https://example.net/b"]
        checks={k:{"verdict":"pass","explanation":"Claim","source_urls":["https://unretrieved.example/a"]} for k in CHECKS}
        result=audit_dish("Test","Test",{"origin_kind":"documented"},lambda p:({"checks":checks},urls))
        self.assertFalse(result["supported"])
        self.assertIn("local_identity",result["failed_checks"])
        self.assertIn("origin",result["failed_checks"])
        self.assertEqual(result["audit_version"],3)

    def test_invalid_json_retry_is_bounded(self):
        from gastronomy_bot import search
        err=ValueError("Research returned invalid or ambiguous JSON")
        with patch("gastronomy_bot.raw_search",side_effect=[err,({"checks":{}},["https://example.org/a"])]) as call:
            self.assertEqual(search("test")[0],{"checks":{}})
            self.assertEqual(call.call_count,2)
        with patch("gastronomy_bot.raw_search",side_effect=err) as call:
            with self.assertRaises(ValueError): search("test")
            self.assertEqual(call.call_count,2)
        with patch("gastronomy_bot.raw_search",side_effect=ValueError("API HTTP 429")) as call:
            with self.assertRaises(ValueError): search("test")
            self.assertEqual(call.call_count,1)

    def test_fresh_production_card_has_one_combined_review(self):
        urls=["https://example.org/a","https://example.net/b"]
        languages={"es":{"description":"Plato","history":"Historia"},"en":{"description":"Dish","history":"History"},"it":{"description":"Piatto","history":"Storia"}}
        row={"name":"Dish","category":"restaurant","origin_kind":"uncertain","languages":languages,"sources":urls,"cited_urls":urls}
        audit={"supported":True,"failed_checks":[],"checks":{"translations":{"verdict":"pass"}}}
        with patch("gastronomy_bot.audit_dish",return_value=audit) as combined:
            result=correct_and_audit("Test","Test",row,review=lambda r:self.fail("No separate editorial review"),write=lambda p:self.fail("No rewrite"))
        combined.assert_called_once()
        self.assertEqual(result["status"],"audited_candidate")
        self.assertEqual(result["languages"],languages)

    def test_structural_check_rejects_same_publisher(self):
        from gastronomy_bot import validate_dish
        urls=["https://fr.example.com/a","https://www.example.com/b"]
        errors,_=validate_dish({"sources":urls},urls)
        self.assertIn("independent_source_hosts",errors)

    def test_production_rejection_never_rewrites_or_reaudits(self):
        urls=["https://example.org/a","https://example.net/b"]
        languages={"es":{"description":"Plato","history":"Historia"},"en":{"description":"Dish","history":"History"},"it":{"description":"Piatto","history":"Storia"}}
        row={"name":"Dish","category":"restaurant","origin_kind":"uncertain","languages":languages,"sources":urls,"cited_urls":urls}
        with patch("gastronomy_bot.audit_dish",return_value={"supported":False,"failed_checks":["origin"]}) as audit,patch("gastronomy_bot.document") as document:
            result=correct_and_audit("Test","Test",row,write=lambda p:self.fail("Must not rewrite"))
        audit.assert_called_once()
        document.assert_not_called()
        self.assertEqual(result["status"],"needs_review")
        self.assertEqual(result["languages"],languages)
        self.assertEqual(len(result["audit_history"]),1)

    def test_correction_preserves_independent_documentation(self):
        urls=["https://example.org/a","https://example.net/b"]
        languages={"es":{"description":"Plato","history":"Historia"},"en":{"description":"Dish","history":"History"},"it":{"description":"Piatto","history":"Storia"}}
        doc={"facts":[{"text":"Original","sources":urls}],"cited_urls":urls,"origin_kind":"uncertain"}
        row={"name":"Dish","category":"restaurant","origin_kind":"uncertain","languages":languages,"sources":urls,"cited_urls":urls,"documentation":doc}
        with patch("gastronomy_bot.audit_dish",return_value={"supported":False,"failed_checks":["origin"]}),patch("gastronomy_bot.document",return_value={"facts":[{"text":"Weaker","sources":urls[:1]}],"cited_urls":urls[:1]}):
            result=correct_and_audit("Test","Test",row,write=lambda p:self.fail("Must not redraft weaker evidence"))
        self.assertEqual(result["documentation"],doc)
        self.assertEqual(result["status"],"needs_review")
        self.assertEqual(result["audit_history"][-1]["audit"]["failed_checks"],["origin"])
        self.assertEqual(result["languages"],languages)

    def test_document_filters_wikipedia_before_draft(self):
        urls=["https://en.wikipedia.org/wiki/Dish","https://example.org/a"]
        result=document("Test","Test",{"name":"Dish"},lambda p:({"facts":[{"text":"Excluded","sources":urls[:1]},{"text":"Retained","sources":urls[1:]}]},urls))
        self.assertEqual([f["text"] for f in result["facts"]],["Retained"])

    def test_replacement_requires_successful_audit(self):
        urls=["https://example.org/a","https://example.net/b"]
        doc={"facts":[{"text":"Fact","sources":urls}],"origin_kind":"uncertain","cited_urls":urls}
        languages={"es":{"description":"Plato","history":"Historia"},"en":{"description":"Dish","history":"History"},"it":{"description":"Piatto","history":"Storia"}}
        previous={"city":"Test","country":"Test","dishes":[{"name":"Old","category":"restaurant","status":"needs_review"}]}
        for approved in (True,False):
            with tempfile.TemporaryDirectory() as folder, patch("gastronomy_bot.document",return_value=doc),patch("gastronomy_bot.correct_and_audit",side_effect=lambda c,k,item,*a,**kw:dict(item,status="audited_candidate" if approved else "needs_review")):
                result=run("Test","Test",1,True,lambda p:({"dishes":[{"name":"New","category":"restaurant"}]},urls),Path(folder),write=lambda p:{"languages":languages},resume=previous,only_dish="Old",replacement_name="New")
                self.assertEqual(result["dishes"][0]["name"],"New" if approved else "Old")
                self.assertEqual(len(result["discarded_dishes"]),int(approved))
                self.assertFalse(result["publication_allowed"])

    def test_recover_verified_description_exact_scope(self):
        import copy
        from gastronomy_bot import recover_verified_description
        url="https://example.org/a"
        old={"name":"Dish","documentation":{"facts":[{"text":"Fact"}]},"languages":{l:{"description":"Original "+l,"history":""} for l in ("es","en","it")}}
        current=copy.deepcopy(old)
        current["languages"]["es"]["description"]="Changed"
        check={"verdict":"pass","accepted_source_urls":[url]}
        audit={"audit_version":3,"checks":{"description":check},"failed_checks":[],"cited_urls":[url]}
        history=[{"record":old,"audit":audit}]
        self.assertEqual(recover_verified_description(current,history),old)
        self.assertEqual(current["languages"]["es"]["description"],"Changed")
        changed=copy.deepcopy(current)
        changed["documentation"]["facts"]=[]
        self.assertEqual(recover_verified_description(changed,history),changed)
        rejected=copy.deepcopy(audit)
        rejected["checks"]["description"]["verdict"]="fail"
        self.assertEqual(recover_verified_description(current,history+[{"record":old,"audit":rejected}]),current)

    def test_pending_documentary_checks_do_not_trigger_editorial_calls(self):
        urls=["https://example.org/a","https://example.net/b"]
        row={"name":"Dish","category":"restaurant","origin_kind":"uncertain","languages":{"es":{"description":"Plato","history":""},"en":{"description":"Dish","history":""},"it":{"description":"Piatto","history":""}},"sources":urls,"cited_urls":urls}
        with patch("gastronomy_bot.validate_dish",return_value=([],urls)),patch("gastronomy_audit.targeted_audit",return_value={"audit_version":3,"checks":{},"failed_checks":["description"],"supported":False,"cited_urls":[]}),patch("gastronomy_audit.cached_editorial_review",return_value=None):
            result=correct_and_audit("Test","Test",row,research=lambda p:self.fail("No research"),write=lambda p:self.fail("No rewrite"),allow_research=False,review=lambda r:self.fail("No editorial call"))
        self.assertEqual(result["status"],"needs_review")
        self.assertEqual(result["audit_history"][-1]["audit"]["failed_checks"],["description"])

    def test_no_implicit_replacement_even_when_research_offers_candidate(self):
        previous={"city":"Test","country":"Test","dishes":[{"name":"Old","category":"restaurant","status":"needs_review"}]}
        with tempfile.TemporaryDirectory() as folder, patch("gastronomy_bot.document",return_value={"facts":[]}) as docs:
            def no_replacement_discovery(prompt):
                self.fail("Automatic replacement search must not be called")
            result=run("Test","Test",1,True,no_replacement_discovery,Path(folder),resume=previous,only_dish="Old")
            self.assertEqual(result["dishes"][0]["name"],"Old")
            self.assertEqual(result["discarded_dishes"],[])
            self.assertEqual(result["replacement_attempts"],[])
            docs.assert_called_once()

    def test_replacement_rejects_duplicate(self):
        previous={"city":"Test","country":"Test","dishes":[{"name":"Old","category":"restaurant","status":"needs_review"}]}
        with tempfile.TemporaryDirectory() as folder,patch("gastronomy_bot.document",return_value={"facts":[]}) as doc:
            result=run("Test","Test",1,True,lambda p:({"dishes":[{"name":" old ","category":"restaurant"}]},[]),Path(folder),resume=previous,only_dish="Old")
            self.assertEqual(result["dishes"][0]["name"],"Old")
            self.assertEqual(doc.call_count,1)
            self.assertEqual(result["discarded_dishes"],[])

    def test_targeted_replacement_preserves_all_other_records(self):
        urls=["https://example.org/a","https://example.net/b"]
        doc={"facts":[{"text":"Fact","sources":urls}],"cited_urls":urls,"origin_kind":"uncertain"}
        others=[{"name":"Approved","category":"restaurant","status":"audited_candidate","marker":"unchanged"},{"name":"Other pending","category":"restaurant","status":"needs_review"}]
        previous={"city":"Test","country":"Test","dishes":others+[{"name":"Old","category":"restaurant","status":"needs_review"}]}
        with tempfile.TemporaryDirectory() as folder,patch("gastronomy_bot.document",return_value=doc) as docs,patch("gastronomy_bot.draft",return_value={"name":"New","category":"restaurant"}) as drafts,patch("gastronomy_bot.correct_and_audit",return_value={"name":"New","category":"restaurant","status":"audited_candidate"}) as audits:
            result=run("Test","Test",3,True,lambda p:({"dishes":[{"name":"New","category":"restaurant"}]},urls),Path(folder),resume=previous,only_dish="Old")
            self.assertEqual(result["dishes"][:2],others)
            self.assertEqual(result["dishes"][2]["name"],"New")
            self.assertEqual(result["requested_dishes"],3)
            self.assertEqual(docs.call_count,1)
            self.assertEqual(drafts.call_count,1)
            self.assertEqual(audits.call_count,1)

    def test_accumulated_identity_requires_independent_retrieved_sources(self):
        from gastronomy_bot import accumulate_identity
        row={"name":"Dish"}
        def audit(url):
            return {"checks":{"local_identity":{"verdict":"pass","explanation":"Local dish","accepted_source_urls":[url]}},"cited_urls":[url],"failed_checks":["local_identity","origin"],"supported":False}
        first=audit("https://example.org/a")
        second=audit("https://example.net/b")
        result=accumulate_identity(row,second,[{"record":row,"audit":first}])
        self.assertEqual(result["failed_checks"],["origin"])
        self.assertFalse(result["supported"])
        self.assertEqual(accumulate_identity(row,second,[{"record":{"name":"Other"},"audit":first}]),second)
        first["cited_urls"]=[]
        self.assertEqual(accumulate_identity(row,second,[{"record":row,"audit":first}]),second)

    def test_audit_schema_required_fields_and_retry(self):
        from gastronomy_bot import search
        from gastronomy_audit import AUDIT_SCHEMA,CHECKS
        prompt="Arbitrary audit instruction"
        with patch("gastronomy_bot.raw_search",side_effect=[ValueError("invalid or ambiguous JSON"),({},[])]) as call:
            search(prompt,schema=AUDIT_SCHEMA)
            self.assertEqual(call.call_count,2)
            for args in call.call_args_list:
                schema=args.kwargs["schema"]
                self.assertEqual(schema,AUDIT_SCHEMA)
                self.assertEqual(schema["properties"]["checks"]["required"],list(CHECKS))
                for k in CHECKS:
                    self.assertIn("source_urls",schema["properties"]["checks"]["properties"][k]["required"])

    def test_audit_missing_source_array_is_not_evidence(self):
        from gastronomy_audit import audit_dish,CHECKS
        urls=["https://example.org/a","https://example.net/b"]
        checks={k:{"verdict":"pass","explanation":"Claim "+ " ".join(urls)} for k in CHECKS}
        result=audit_dish("Barcelona","España",{"origin_kind":"uncertain"},lambda p:({"checks":checks},urls))
        self.assertFalse(result["supported"])
        self.assertEqual(result["format_errors"],list(CHECKS))
        self.assertIn("local_identity",result["failed_checks"])
        self.assertEqual(result["checks"]["local_identity"]["accepted_source_urls"],[])

    def test_legacy_document_source_markdown(self):
        from gastronomy_document import normalize_document
        url="https://example.org/a"
        data={"facts":[{"text":"Fact ([site]("+url+"))","source":"([site]("+url+"))"},{"text":"Rejected","source":"https://other.org/b"}]}
        result=normalize_document(data,[url+"?utm_source=openai"],{"category":"restaurant"})
        self.assertEqual(result["facts"],[{"text":"Fact","sources":[url]}])

    def test_document_schema_live_wrapper(self):
        from gastronomy_bot import search
        from gastronomy_document import DOCUMENT_SCHEMA
        with patch("gastronomy_bot.raw_search",return_value=({},[])) as call:
            search("Arbitrary documentary instruction",schema=DOCUMENT_SCHEMA)
            self.assertEqual(call.call_args.kwargs["schema"],DOCUMENT_SCHEMA)
            search("Research facts only, test")
            self.assertNotIn("schema",call.call_args.kwargs)

    def test_recover_audit_requires_exact_scope_and_is_idempotent(self):
        from gastronomy_recover import recover_audits
        row={"name":"Dish","category":"restaurant","origin_kind":"uncertain","languages":{}}
        report={"city":"City","country":"Country"}
        urls=["https://example.org/a","https://example.net/b"]
        scope=["City","Country",dict(row)]
        raw={"prompt":'Only research these requested checks: ["local_identity"]. Data: '+json.dumps(scope),
             "text":json.dumps({"checks":{"local_identity":{"verdict":"pass","explanation":"Local dish","source_urls":urls}}}),
             "cited_urls":urls}
        recover_audits(row,{"city":"Other","country":"Country"},[raw])
        self.assertFalse(row.get("audit_history"))
        recover_audits(row,report,[dict(raw,prompt="")])
        self.assertFalse(row.get("audit_history"))
        recover_audits(row,report,[raw,raw])
        self.assertEqual(len(row["audit_history"]),1)
        self.assertEqual(row["audit_history"][0]["audit"]["failed_checks"],[])
        self.assertNotIn("translations",row["audit_history"][0]["audit"]["checks"])

    def test_recovery_matches_exact_citations(self):
        from gastronomy_recover import recover
        urls=["https://example.org/a"]
        row={"name":"Dish","category":"restaurant","pending_documentation":{"cited_urls":urls}}
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            (p/"search-response-01.json").write_text(json.dumps({"cited_urls":urls,"text":json.dumps({"facts":[{"text":"Fact","source":urls[0]}]})}))
            result=recover({"dishes":[row]},p)
            self.assertEqual(result["dishes"][0]["documentation"]["facts"][0]["text"],"Fact")

    def test_reuse_only_skips_missing_evidence(self):
        previous={"city":"Madrid","country":"España","dishes":[{"name":"Dish","category":"restaurant","status":"needs_review"}]}
        def forbidden(*args,**kwargs):self.fail("Unexpected paid call")
        with tempfile.TemporaryDirectory() as folder:
            result=run("Madrid","España",1,True,forbidden,Path(folder),write=forbidden,resume=previous,reuse_only=True)
            self.assertEqual(result["dishes"],previous["dishes"])

    def test_targeted_refresh_of_insufficient_documentation(self):
        old={"facts":[{"text":"Fact","sources":["https://example.org/a"]}],"cited_urls":["https://example.org/a"]}
        fresh={"facts":[{"text":"Fact","sources":["https://example.org/a","https://example.net/b"]}],"cited_urls":["https://example.org/a","https://example.net/b"]}
        other={"name":"Other","category":"restaurant","status":"pending_independent_review"}
        target={"name":"Dish","category":"street_food","status":"needs_review","documentation":old}
        previous={"city":"Madrid","country":"España","dishes":[other,target]}
        with tempfile.TemporaryDirectory() as folder, patch("gastronomy_bot.document",return_value=fresh) as docs, patch("gastronomy_bot.draft",return_value=dict(target,documentation=fresh)) as drafts, patch("gastronomy_bot.validate_dish",return_value=([],[])):
            result=run("Madrid","España",2,True,out=Path(folder),resume=previous,only_dish="Dish",audit_enabled=False)
            self.assertEqual(result["dishes"][0],other)
            self.assertEqual(result["dishes"][1]["documentation"],fresh)
            docs.assert_called_once()
            drafts.assert_called_once()

    def test_merge_never_replaces_closed_record(self):
        import copy
        from gastronomy_merge import merge
        row={"name":"Dish","status":"audited_candidate","errors":[],"audit_history":[{"audit":{"supported":True}}],"documentation":{"facts":[]}}
        base={"city":"Madrid","country":"España","requested_dishes":1,"dishes":[row]}
        update=copy.deepcopy(base)
        update["dishes"][0]["documentation"]["facts"]=["additional fact"]
        result=merge(base,update)
        self.assertEqual(result["dishes"],base["dishes"])
        self.assertEqual(result["status"],"needs_review")
        approved=copy.deepcopy(base)
        approved["dishes"][0]["audit_history"][-1]["audit"]["checks"]={"translations":{"verdict":"pass"}}
        result=merge(base,approved)
        self.assertEqual(result["dishes"],approved["dishes"])
        self.assertEqual(result["status"],"audited_candidates")
        self.assertEqual(merge(approved,update)["dishes"],approved["dishes"])

    def test_merge_preserves_editorial_records(self):
        from gastronomy_merge import merge
        a={"name":"A","languages":{"es":{}},"documentation":{"facts":[1,2]}}
        b={"name":"B"}
        improved={"name":"B","languages":{"es":{}},"documentation":{"facts":[1]}}
        base={"city":"Madrid","country":"España","requested_dishes":2,"dishes":[a,b]}
        update=dict(base,dishes=[{"name":"A"},improved])
        self.assertEqual(merge(base,update)["dishes"],[a,improved])
        with self.assertRaises(ValueError):
            merge(base,dict(update,city="Barcelona"))

    def test_institutional_identity_and_unknown_origin(self):
        from gastronomy_audit import audit_dish,CHECKS
        url="https://www.comunidad.madrid/patrimonio-cultural/cocido"
        checks={k:{"verdict":"pass","explanation":"Supported","source_urls":[url]} for k in CHECKS}
        row={"name":"Cocido","origin_kind":"uncertain"}
        def research(prompt):return {"checks":checks},[url]
        self.assertIn("local_identity",audit_dish("Madrid","España",row,research)["failed_checks"])
        self.assertIn("local_identity",audit_dish("Barcelona","España",row,research)["failed_checks"])
        checks["origin"]["verdict"]="uncertain"
        self.assertIn("origin",audit_dish("Madrid","España",row,research)["failed_checks"])
        checks["origin"]["verdict"]="pass"
        self.assertIn("origin",audit_dish("Madrid","España",dict(row,origin_kind="legend"),research)["failed_checks"])
        checks["translations"].pop("source_urls")
        self.assertIn("translations",audit_dish("Madrid","España",row,research)["failed_checks"])

    def test_preserve_verified_unchanged_checks(self):
        from gastronomy_audit import preserve_checks
        url="https://www.comunidad.madrid/example"
        row={"name":"Cocido","languages":{"es":{"description":"Guiso","history":"Tradición"}}}
        check={"verdict":"pass","accepted_source_urls":[url]}
        old={"audit_version":3,"checks":{"description":check},"failed_checks":[],"cited_urls":[url]}
        new={"audit_version":3,"checks":{"description":{"verdict":"pass"}},"failed_checks":["description"],"cited_urls":[]}
        history=[{"record":row,"audit":old}]
        self.assertTrue(preserve_checks(row,new,history)["supported"])
        changed=dict(row,languages={"es":{"description":"Otro","history":"Tradición"}})
        self.assertFalse(preserve_checks(changed,new,history)["supported"])
        new["checks"]["description"]["verdict"]="fail"
        self.assertFalse(preserve_checks(row,new,history)["supported"])

    def test_targeted_audit_skips_verified_documentary_checks(self):
        from gastronomy_audit import targeted_audit,CHECKS
        url="https://www.comunidad.madrid/example"
        row={"name":"Cocido","category":"restaurant","origin_kind":"uncertain","languages":{"es":{"description":"Guiso","history":"Tradición"}}}
        checks={k:{"verdict":"pass","explanation":"Supported","source_urls":[url],"accepted_source_urls":[url]} for k in CHECKS}
        old={"audit_version":3,"checks":checks,"failed_checks":[],"format_errors":[],"cited_urls":[url]}
        history=[{"record":row,"audit":old}]
        def forbidden(prompt):raise AssertionError("Unexpected web search")
        result=targeted_audit("Madrid","España",row,history,forbidden)
        self.assertEqual(result["researched_checks"],[])
        self.assertTrue(result["supported"])
        changed=dict(row,languages={"es":{"description":"Guiso","history":"Otra tradición"}})
        def research(prompt):
            self.assertIn('Only research these requested checks: ["origin"]',prompt)
            return {"checks":checks},[url]
        result=targeted_audit("Madrid","España",changed,history,research)
        self.assertEqual(result["researched_checks"],["origin"])
        self.assertTrue(result["supported"])

    def test_lock_verified_description_during_history_revision(self):
        from gastronomy_bot import lock_verified_fields
        previous={"category":"restaurant","origin_kind":"uncertain","languages":{k:{"description":"Original "+k,"history":"Old "+k} for k in ("es","en","it")}}
        revised={"category":"street_food","origin_kind":"uncertain","languages":{k:{"description":"Changed "+k,"history":"New "+k} for k in ("es","en","it")}}
        audit={"failed_checks":["origin"],"checks":{"description":{"verdict":"pass"},"category":{"verdict":"pass"}}}
        result=lock_verified_fields(previous,revised,audit)
        self.assertEqual(result["category"],"restaurant")
        for k in ("es","en","it"):
            self.assertEqual(result["languages"][k]["description"],"Original "+k)
            self.assertEqual(result["languages"][k]["history"],"New "+k)
        self.assertEqual(revised["languages"]["es"]["description"],"Changed es")
        audit["failed_checks"].append("translations")
        self.assertEqual(lock_verified_fields(previous,revised,audit),result)

    def test_offline_recovers_earlier_pass_without_search(self):
        from gastronomy_audit import targeted_audit
        url="https://www.comunidad.madrid/example"
        row={"name":"Cocido","category":"restaurant","origin_kind":"uncertain","languages":{l:{"description":"Text "+l,"history":"History "+l} for l in ("es","en","it")}}
        good={"audit_version":3,"checks":{"description":{"verdict":"pass","accepted_source_urls":[url]}},"failed_checks":[],"cited_urls":[url]}
        bad={"audit_version":3,"checks":{"description":{"verdict":"pass","accepted_source_urls":[]}},"failed_checks":["description"],"cited_urls":[]}
        def forbidden(*args,**kwargs):self.fail("Unexpected web search")
        result=targeted_audit("Madrid","España",row,[{"record":row,"audit":good},{"record":row,"audit":bad}],forbidden,offline=True)
        self.assertNotIn("description",result["failed_checks"])
        self.assertIn("origin",result["failed_checks"])
        self.assertEqual(result["researched_checks"],[])
        self.assertFalse(result["supported"])

    def test_registry_roundtrip_without_search(self):
        from gastronomy_audit import consolidate_report,import_registry,targeted_audit
        import copy
        url="https://www.comunidad.madrid/example"
        row={"name":"Cocido","category":"restaurant","origin_kind":"uncertain","languages":{l:{"description":"Text "+l,"history":"History "+l} for l in ("es","en","it")}}
        check={"verdict":"pass","accepted_source_urls":[url]}
        row["audit_history"]=[{"record":copy.deepcopy(row),"audit":{"audit_version":3,"checks":{"description":check},"failed_checks":[],"cited_urls":[url]}}]
        report={"city":"Madrid","country":"España","dishes":[row]}
        registry=consolidate_report(report)
        fresh=copy.deepcopy(report)
        fresh["dishes"][0]["audit_history"]=[]
        import_registry(fresh,registry)
        import_registry(fresh,registry)
        item=fresh["dishes"][0]
        self.assertEqual(len(item["audit_history"]),1)
        def forbidden(*args,**kwargs):self.fail("Unexpected web search")
        result=targeted_audit("Madrid","España",item,item["audit_history"],forbidden,offline=True)
        self.assertNotIn("description",result["failed_checks"])
        self.assertIn("origin",result["failed_checks"])
        self.assertEqual(result["researched_checks"],[])
        changed=copy.deepcopy(fresh)
        changed["dishes"][0]["languages"]["es"]["description"]="Changed"
        changed["dishes"][0]["audit_history"]=[]
        import_registry(changed,registry)
        self.assertEqual(changed["dishes"][0]["audit_history"],[])
        with self.assertRaises(ValueError):
            import_registry(dict(fresh,city="Barcelona"),registry)

    def test_history_revision_policy_without_api(self):
        from gastronomy_document import draft
        row={"name":"Example","category":"restaurant","revision_context":{"failed_checks":["origin"]}}
        doc={"origin_kind":"documented","facts":[{"text":"Traditional local dish","sources":["https://www.comunidad.madrid/example"]}],"cited_urls":["https://www.comunidad.madrid/example"]}
        def writer(prompt):
            self.assertIn("Omit all origin theories",prompt)
            self.assertIn("Do not change the description unless separately flagged",prompt)
            return {"languages":{l:{"description":"Example "+l,"history":""} for l in ("es","en","it")}}
        result=draft(row,doc,write=writer)
        self.assertEqual(result["origin_kind"],"uncertain")
        self.assertTrue(all(not v["history"] for v in result["languages"].values()))
        self.assertEqual(result["documentation"],doc)
        self.assertNotIn("revision_context",result)

    def test_closed_dish_never_calls_api_even_editorial_only(self):
        from gastronomy_bot import run
        from tempfile import TemporaryDirectory
        from pathlib import Path
        row={"name":"Closed","category":"restaurant","status":"audited_candidate","errors":[],"audit_history":[{"audit":{"supported":True,"audit_version":2}}]}
        previous={"city":"Madrid","country":"España","dishes":[row]}
        def forbidden(*args,**kwargs):self.fail("Closed dish called API")
        with TemporaryDirectory() as tmp:
            for audit in (True,False):
                result=run("Madrid","España",1,True,research=forbidden,write=forbidden,out=Path(tmp),resume=previous,audit_enabled=audit)
                self.assertEqual(result["dishes"],[row])

    def test_resume_batch_preserves_sixth_pending_dish(self):
        from gastronomy_bot import run
        from tempfile import TemporaryDirectory
        from pathlib import Path
        rows=[{"name":"Dish "+str(i),"category":"restaurant","status":"needs_review"} for i in range(6)]
        previous={"city":"Madrid","country":"España","dishes":rows}
        calls=[]
        def research(prompt):
            calls.append(prompt)
            raise RuntimeError("Simulated failure")
        with TemporaryDirectory() as tmp:
            result=run("Madrid","España",6,True,research=research,out=Path(tmp),resume=previous)
        self.assertEqual(len(calls),5)
        self.assertEqual(result["dishes"][5],rows[5])

    def test_editorial_cache_exact_scope(self):
        from gastronomy_audit import cached_editorial_review
        import copy
        row={"languages":{"es":{"description":"Texto","history":""}},"documentation":{"facts":[{"text":"Fact"}]}}
        check={"verdict":"pass","explanation":"OK","source_urls":[],"review_mode":"text_only"}
        history=[{"record":copy.deepcopy(row),"audit":{"checks":{"translations":check},"failed_checks":[]}}]
        self.assertTrue(cached_editorial_review(row,history)["reused_editorial_check"])
        changed=copy.deepcopy(row)
        changed["languages"]["es"]["description"]="Otro"
        self.assertIsNone(cached_editorial_review(changed,history))
        changed=copy.deepcopy(row)
        changed["documentation"]["facts"]=[]
        self.assertIsNone(cached_editorial_review(changed,history))
        history.append({"record":row,"audit":{"checks":{"translations":dict(check,verdict="fail")},"failed_checks":["translations"]}})
        self.assertIsNone(cached_editorial_review(row,history))

    def test_closed_dish_short_circuits_all_callbacks(self):
        row={"status":"audited_candidate","audit_history":[{"audit":{"supported":True,"checks":{"translations":{"verdict":"pass"}}}}]}
        def forbidden(*args,**kwargs):
            self.fail("Closed dish must not invoke any callback")
        result=correct_and_audit("Test","Test",row,research=forbidden,write=forbidden,review=forbidden)
        self.assertEqual(result,row)
        self.assertIsNot(result,row)

    def test_editorial_patch_isolated_and_unambiguous(self):
        from gastronomy_bot import apply_editorial_defects
        from copy import deepcopy
        row={"languages":{"es":{"description":"Patatas","history":""},"en":{"description":"Poor-style potatoes","history":""},"it":{"description":"Patate","history":""}},"documentation":{"facts":[{"text":"Potatoes"}]}}
        before=deepcopy(row)
        defect={"language":"en","field":"description","quote":"Poor-style potatoes","correction":"Traditional fried potatoes"}
        def apply(defects):
            return apply_editorial_defects(row,{"verdict":"fail","explanation":json.dumps(defects)})
        result=apply([defect])
        self.assertEqual(result["languages"]["en"]["description"],defect["correction"])
        self.assertEqual(result["languages"]["es"],row["languages"]["es"])
        self.assertEqual(result["languages"]["it"],row["languages"]["it"])
        self.assertEqual(result["documentation"],row["documentation"])
        self.assertEqual(row,before)
        self.assertIsNone(apply([defect,defect]))
        self.assertIsNone(apply([dict(defect,quote="Absent")]))
        self.assertIsNone(apply([dict(defect,correction=defect["quote"])]))

    def test_editorial_transaction_preserves_original_on_failed_revalidation(self):
        from copy import deepcopy
        row={"name":"Dish","category":"restaurant","origin_kind":"uncertain","cited_urls":[],"languages":{"es":{"description":"Patatas","history":""},"en":{"description":"Poor-style potatoes","history":""},"it":{"description":"Patate","history":""}}}
        before=deepcopy(row["languages"])
        defect={"language":"en","field":"description","quote":"Poor-style potatoes","correction":"Traditional fried potatoes"}
        rejected={"supported":False,"failed_checks":["translations"],"checks":{"translations":{"verdict":"fail","explanation":json.dumps([defect])}}}
        pending={"supported":False,"failed_checks":["description"],"checks":{}}
        def forbidden(*args,**kwargs):
            self.fail("Unexpected research or drafting")
        with patch("gastronomy_bot.validate_dish",return_value=([],[])), patch("gastronomy_bot.recover_verified_description",side_effect=lambda item,history:item), patch("gastronomy_audit.targeted_audit",side_effect=[{"supported":True,"failed_checks":[],"checks":{}},pending]) as audit, patch("gastronomy_audit.preserve_checks",side_effect=lambda item,result,history:result), patch("gastronomy_bot.accumulate_identity",side_effect=lambda item,result,history:result), patch("gastronomy_audit.cached_editorial_review",return_value=None), patch("gastronomy_audit.cached_documentary_checks",return_value={"origin":{}}), patch("gastronomy_audit.apply_editorial_review",return_value=rejected):
            result=correct_and_audit("Test","Test",row,research=forbidden,write=forbidden,allow_research=False,review=lambda item:{})
        self.assertEqual(result["status"],"needs_review")
        self.assertEqual(result["languages"],before)
        self.assertEqual(result["pending_editorial_languages"]["en"]["description"],defect["correction"])
        self.assertEqual(result["pending_editorial_audit"],pending)
        self.assertEqual(audit.call_count,2)
        self.assertTrue(all(call.kwargs["offline"] for call in audit.call_args_list))
