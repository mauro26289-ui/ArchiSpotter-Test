import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import gastronomy_v4 as v4
from test_v4 import FakeApi, response, selection_payload, PAGE

class NewCitySimulation(unittest.TestCase):
    def test_vienna_research_reserves_and_resume(self):
        payload=selection_payload(count=5,city="Vienna",country="Austria")
        def localize(d):
            d["origin"]="Vienna"
            d["sources"]=["https://one.example/"+d["name"].replace(" ","-"),"https://two.example/"+d["name"].replace(" ","-")]
            return d
        for d in payload["dishes"]:
            localize(d)
        initial=response(payload,sources=[u for d in payload["dishes"] for u in d["sources"]])
        api=FakeApi(selection=initial)
        extra=selection_payload(count=7,city="Vienna",country="Austria")
        extra["dishes"]=[localize(d) for d in extra["dishes"][5:]]
        reserve_calls=[]
        def transport(p):
            if p["text"]["format"]["name"]=="gastronomy_reserves":
                reserve_calls.append(p)
                return response(extra,sources=[u for d in extra["dishes"] for u in d["sources"]])
            return api(p)
        def fetch(url):
            if "one.example" in url or "two.example" in url:
                return url.rsplit("/",1)[-1].replace("-"," ")+" is a traditional dish of Vienna."
            return PAGE
        with tempfile.TemporaryDirectory() as folder, patch("gastronomy_v4_select.model",return_value="fake"), patch("gastronomy_v4.model",return_value="fake"):
            path=Path(folder)/"report.json"
            report=v4.run("Vienna","Austria",path,transport=transport,fetch=fetch,reserve_budget=1)
            self.assertEqual(len(report["dishes"]),5)
            self.assertEqual(len(report["reserves"]),2)
            self.assertTrue(report["selection_complete"])
            self.assertEqual(len(reserve_calls),1)
            self.assertEqual(len(api.calls),6)
            for d in report["dishes"]:
                self.assertEqual(set(d["languages"]),{"es","en","it"})
            resumed=v4.run("Vienna","Austria",path,transport=lambda p:self.fail("repeated paid research"),fetch=fetch,reserve_budget=1)
            self.assertEqual(resumed["dishes"],report["dishes"])
            self.assertEqual(resumed["reserves"],report["reserves"])
