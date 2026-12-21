import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import content_store
import set_food_photos as sfp

ENTRY = {"names": ["Milán", "Milan", "Milano"], "groups": [["Panettone"], ["Ossobuco", "Risotto alla milanese"]],
         "photos": [None, None, None], "sources": [["https://a.example/1"], [], ["https://a.example/2"]]}


def preview_with(entry):
    """A bare preview folder (no index.html, so no bundle is rebuilt) next to a content/ folder with Milan."""
    root = Path(tempfile.mkdtemp()) / "preview"
    root.mkdir()
    city = {"id": "it/milan", "country": "it", "names": {"es": "Milán", "en": "Milan", "it": "Milano"},
            "foodCatalog": entry, "monuments": [], "foodBy": "manual"}
    content_store.write_city(root, city)
    return root


class FoodPhotos(unittest.TestCase):
    def test_sets_photo_by_dish_name(self):
        root = preview_with(ENTRY)
        info = {"source": "https://commons.wikimedia.org/wiki/File:R.jpg", "artist": "A", "license": "CC BY 4.0",
                "licenseUrl": "https://creativecommons.org/licenses/by/4.0/", "image": "x"}
        with mock.patch.object(sfp, "photo_info", return_value=info), mock.patch.object(sfp, "fetch", return_value=b""), \
                mock.patch.object(sfp, "to_webp", return_value=b"RIFFdata"):
            sfp.set_photos(root, "it|Milán", [("risotto alla Milanese", "https://commons.wikimedia.org/wiki/File:R.jpg")], True)
        entry = sfp.read(root, "it|Milán")[1]
        self.assertIsNone(entry["photos"][0])
        self.assertEqual(entry["photos"][2]["src"], "./assets/images/food/milan/3.webp")
        self.assertTrue((root / "assets/images/food/milan/3.webp").exists())

    def test_only_hand_written_guides(self):
        root = preview_with(ENTRY)
        city = content_store.read_city(root, "it|Milán")
        city["foodBy"] = "city-bot"
        content_store.write_city(root, city)
        with self.assertRaises(ValueError):
            sfp.read(root, "it|Milán")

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
