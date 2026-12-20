import base64
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from pixerr.engine import ValidationError
from pixerr.lab_palette import SourcePalette
from pixerr.lab_store import LabStore
from test_workbench import CAPABILITIES, source_png


def rgba(colors):
    return bytes(channel for color in colors for channel in color)


class PaletteTests(unittest.TestCase):
    def test_sparse_alpha_and_empty(self):
        source = SourcePalette(rgba([(0, 255, 0, 0)] * 100 +
                                    [(122, 50, 90, 255), (20, 21, 22, 1)]))
        result = source.suggest(12, [])
        self.assertEqual(result["source_colors"], 2)
        self.assertEqual(result["actual"], 2)
        self.assertEqual({tuple(color) for color in result["palette"][1:]},
                         {(122, 50, 90, 255), (20, 21, 22, 255)})
        self.assertEqual(SourcePalette(rgba([(10, 20, 30, 0)])).suggest(4, [])["actual"], 0)
        monochrome = SourcePalette(rgba([(70, 70, 70, 255)] * 50))
        self.assertEqual(monochrome.suggest(16, [])["palette"], [[0,0,0,0],[70,70,70,255]])

    def test_diversity_rare_accent_skin_gradient_and_alpha_weight(self):
        colors = [(184, 202, 196, 255)] * 3000
        colors += [(v, v-40, v-70, 255) for v in range(135, 241)] * 3
        colors += [(35, 37, 45, 255)] * 60 + [(228, 27, 42, 255)] * 10
        colors += [(0, 255, 255, 0)] * 1000
        source = SourcePalette(rgba(colors))
        result = source.suggest(12, [])
        self.assertEqual(result, source.suggest(12, []))
        self.assertEqual(result["actual"], 12)
        self.assertEqual(len({tuple(color) for color in result["palette"]}), 13)
        self.assertTrue(all(tuple(color) in set(colors) for color in result["palette"][1:]))
        self.assertIn([228, 27, 42, 255], result["palette"])
        self.assertIn([35, 37, 45, 255], result["palette"])
        self.assertIn([184, 202, 196, 255], result["palette"])
        # Alpha coverage contributes to frequency, not a new blended colour.
        weight = SourcePalette(rgba([(8, 8, 8, 255)] * 10 + [(99, 99, 99, 1)] * 100))
        self.assertGreater(weight.weights[(8,8,8)], weight.weights[(99,99,99)])

    def test_many_distinct_colors_representatives_actual_samples(self):
        colors = [(r, g, b, 255) for r in range(0, 256, 5)
                  for g in range(0, 256, 9) for b in (10, 30, 50, 70, 90)]
        source = SourcePalette(rgba(colors))
        self.assertGreater(len(source.weights), 4096)
        result = source.suggest(16, [])
        self.assertEqual(result["actual"], 16)
        self.assertTrue(all(tuple(color[:3]) in source.weights for color in result["palette"][1:]))
        self.assertEqual(result, source.suggest(16, []))

    def test_preserve_locks_and_reject_duplicates(self):
        source = SourcePalette(rgba([(10, 20, 30, 255), (50, 60, 70, 255)]))
        locks = [[240, 150, 30, 255], [10, 20, 30, 255]]
        result = source.suggest(4, locks)
        self.assertEqual(result["palette"][1:3], locks)
        self.assertEqual(result["actual"], 3)
        with self.assertRaises(ValidationError):
            source.suggest(4, locks * 3)
        with self.assertRaises(ValidationError):
            source.suggest(4, locks * 2)
        with self.assertRaises(ValidationError):
            source.suggest(4, [[1,2,3,128]])


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        catalog = patch("pixerr.lab_store.catalog", return_value=CAPABILITIES)
        catalog.start()
        self.addCleanup(catalog.stop)
        self.store = LabStore(self.temp.name)
        self.addCleanup(self.store.close)

    def test_preview_matches_created_baseline_and_duplicate_does_not_mutate(self):
        raw = (Path(__file__).resolve().parents[1] / "experiments/lab-l2/reference.png").read_bytes()
        draft = self.store.setup.add(12, raw=raw)
        self.assertEqual(self.store.list(), [])
        palette = draft["palette"]
        self.assertEqual(len(palette), 13)
        self.assertEqual(draft["source"]["fit"][0], 0)
        for size in (16, 32, 64):
            preview = self.store.setup.preview(draft["id"], size, palette)
            state = self.store.create({"name":"test","size":size,"palette":palette,
                                       "framing":"match","source_id":draft["id"],
                                       "palette_locks":[True]+[False]*11})
            experiment = state["id"]
            self.assertEqual(base64.b64decode(preview["native"]), self.store.image(experiment,"baseline",1))
            self.assertEqual(base64.b64decode(preview["preview"]), self.store.image(experiment,"baseline",8))
            self.assertEqual(preview["metrics"], state["baseline_metrics"])
            before = self.store.safe_file(experiment,"state.json").read_bytes()
            duplicate = self.store.duplicate_setup(experiment)
            self.assertEqual(duplicate["palette"], palette)
            self.assertEqual(duplicate["palette_locks"], [True]+[False]*11)
            self.assertEqual(self.store.setup.image(duplicate["id"]),self.store.image(experiment,"source",1))
            self.assertEqual(self.store.safe_file(experiment,"state.json").read_bytes(),before)

    def test_eyedropper_samples_frame_not_padding_and_cache_isolated(self):
        draft = self.store.setup.add(12, raw=source_png())
        self.assertEqual(draft["source"]["fit"],[0,128,512,256])
        with self.assertRaises(ValidationError):
            self.store.setup.sample(draft["id"], 10, 10)
        with self.assertRaises(ValidationError):
            self.store.setup.sample(draft["id"], 512, 10)
        sample=self.store.setup.sample(draft["id"],200,180)
        raw=self.store.setup.get(draft["id"]).rgba
        offset=(180*512+200)*4
        self.assertEqual(sample["color"],list(raw[offset:offset+3])+[255])
        second=self.store.setup.add(12,raw=source_png())
        first = draft["id"]
        self.assertNotEqual(first, second["id"])
        self.store.setup.remove(first)
        with self.assertRaises(ValidationError):
            self.store.setup.image(first)
        self.assertEqual(self.store.list(),[])
        self.assertTrue(self.store.setup.image(second["id"]))


if __name__ == "__main__":
    unittest.main()
