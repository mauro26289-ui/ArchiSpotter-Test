import unittest
from food_editorial import assemble, LANGS

class AssemblyTests(unittest.TestCase):
    def setUp(self):
        self.facts=[{"id":"a","kind":"documented"},{"id":"b","kind":"legend"},{"id":"c","kind":"uncertain"}]
        self.result={f["id"]:{k:"Example." for k in LANGS} for f in self.facts}

    def test_all_languages_and_classifications(self):
        out=assemble(self.facts,self.result)
        self.assertEqual(set(out),set(LANGS))
        for k, marker in zip(LANGS,("Cuenta la leyenda que","Legend has it that","Secondo la leggenda")):
            self.assertIn(marker,out[k])
            self.assertTrue(out[k].startswith("Example. "))

    def test_missing_fact(self):
        del self.result["b"]
        with self.assertRaises(ValueError): assemble(self.facts,self.result)

    def test_empty_translation(self):
        self.result["a"]["it"]=" "
        with self.assertRaises(ValueError): assemble(self.facts,self.result)

    def test_no_legend_for_documented_fact(self):
        out=assemble(self.facts[:1],{"a":self.result["a"]})
        self.assertEqual(out,{k:"Example." for k in LANGS})

if __name__=="__main__":
    unittest.main()
