import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import set_food_photos as sfp

ENTRY = {"names": ["Milán", "Milan", "Milano"], "groups": [["Panettone"], ["Ossobuco", "Risotto alla milanese"]],
         "photos": [None, None, None], "sources": [["https://a.example/1"], [], ["https://a.example/2"]]}


def preview_with(entry):
    root = Path(tempfile.mkdtemp())
    (root / "assets" / "data").mkdir(parents=True)
    line = sfp.MARK + sfp.marker("it|Milán") + json.dumps(entry, ensure_ascii=False) + ";"
    (root / sfp.CATALOG).write_text("(function(){\n" + line + "\n})();\n", encoding="utf-8")
    (root / "index.html").write_text('<script src="./assets/data/food-catalog.js?v=4"></script>', encoding="utf-8")
    return root


class FoodPhotos(unittest.TestCase):
    def test_sets_photo_by_dish_name(self):
        root = preview_with(ENTRY)
        info = {"source": "https://commons.wikimedia.org/wiki/File:R.jpg", "artist": "A", "license": "CC BY 4.0",
                "licenseUrl": "https://creativecommons.org/licenses/by/4.0/", "image": "x"}
        with mock.patch.object(sfp, "photo_info", return_value=info), mock.patch.object(sfp, "fetch", return_value=b""), \
                mock.patch.object(sfp, "to_webp", return_value=b"RIFFdata"):
            sfp.set_photos(root, "it|Milán", [("risotto alla Milanese", "https://commons.wikimedia.org/wiki/File:R.jpg")], True)
        entry = sfp.read(root, "it|Milán")[3]
        self.assertIsNone(entry["photos"][0])
        self.assertEqual(entry["photos"][2]["src"], "./assets/images/food/milan/3.webp")
        self.assertTrue((root / "assets/images/food/milan/3.webp").exists())
        self.assertIn("food-catalog.js?v=5", (root / "index.html").read_text())

    def test_unknown_dish_is_refused(self):
        root = preview_with(ENTRY)
        with self.assertRaises(ValueError):
            sfp.set_photos(root, "it|Milán", [("Pizza", "https://x")], False)

    def test_broken_source_fails(self):
        root = preview_with(ENTRY)
        with mock.patch("urllib.request.urlopen", side_effect=OSError("down")):
            with self.assertRaises(ValueError):
                sfp.check_sources(root, "it|Milán")


if __name__ == "__main__":
    unittest.main()
