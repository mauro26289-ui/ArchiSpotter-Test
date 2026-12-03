import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from gastronomy_v2 import main
class ControlledRunTests(unittest.TestCase):
    def test_initial_research_only_saves_and_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"research.json"
            report={"city":"City","country":"Country","dishes":[],"validation_errors":["invalid_json"]}
            with patch("sys.argv",["bot","--city","City","--country","Country","--output",str(path),"--live","--research-only"]), \
                 patch("gastronomy_v2.research",return_value=report) as research, \
                 patch("gastronomy_v2.run_modules") as modules:
                main()
                research.assert_called_once()
                modules.assert_not_called()
                self.assertEqual(json.loads(path.read_text()),report)
