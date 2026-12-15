import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from gastronomy_v3 import ranked_names, active_names, run

class Reserves(unittest.TestCase):
    def test_selection(self):
        names=ranked_names("\n".join(str(i) for i in range(12)))
        self.assertEqual(active_names(names,["7","8"]),["0","1","2","3","4","5","6","9","10","11"])
        self.assertEqual(active_names(names),names[:10])
        with self.assertRaises(ValueError):
            active_names(names,["1","2","3"])
        with self.assertRaises(ValueError):
            active_names(names,["11"])

    def test_selective_recovery(self):
        names=[str(i) for i in range(12)]
        calls=[]
        def describe(city,country,batch,transport,raw_path):
            calls.extend(batch)
            return [{"category":"restaurant","languages":{},"sources":[]} for n in batch],{}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            p.write_text(json.dumps({"city":"Lisbon","country":"Portugal","dishes":[{"name":n,"rank":i+1,"image":{"saved":True},"marker":n} for i,n in enumerate(names[:10])]}))
            with patch("gastronomy_v3.describe_batch",side_effect=describe):
                result=run("Lisbon","Portugal",names,p,photos=lambda n:[],commons=lambda n:[],rejected=["7","8"])
                self.assertEqual(calls,["10","11"])
                self.assertEqual(len(result["dishes"]),10)
                self.assertEqual(set(result["archived_dishes"]),{"7","8"})
                self.assertEqual([d["marker"] for d in result["dishes"][:8]],["0","1","2","3","4","5","6","9"])
                run("Lisbon","Portugal",names,p,photos=lambda n:[],commons=lambda n:[],rejected=["7","8"])
                self.assertEqual(calls,["10","11"])
